"""GhostTrax Player — Modern open-source CD+G & multi-stem karaoke studio player.

Usage:
    python src/player.py                        # launch desktop studio window
    python src/player.py path/to/song.zip       # launch directly into a karaoke zip
    python src/player.py --browser              # launch in default web browser
    python src/player.py --headless --port 8765 # run local API/UI server only
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any, Dict, Optional

# Ensure src/ is importable whether invoked as `python src/player.py` or frozen.
_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

# Re-export TrackPack and pairing helpers at module level for backward compatibility
# and lightweight headless unit tests (zero GUI dependencies required at import).
from library import Library, LibraryConfig, Song, scan_directory  # noqa: E402, F401
from trackpack import (  # noqa: E402, F401
    TrackPack,
    _choose_audio_pair,
    _choose_audio_stems,
    _is_harmony_reference,
    _is_vocal_reference,
    format_time,
    get_audio_duration,
)


def _apply_windows_chrome(title_hint: str = "GhostTrax Player") -> None:
    """Apply native Windows 11 dark titlebar and custom app icon to pywebview window."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi

        # Wait briefly for the native WinForms window handle to be created
        hwnd = 0
        for _ in range(40):
            hwnd = user32.FindWindowW(None, title_hint)
            if hwnd:
                break
            time.sleep(0.05)
        if not hwnd:
            return

        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (Win10 20H1+ & Win11)
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))

        # DWMWA_CAPTION_COLOR = 35 (Win11) -> #090A0F in COLORREF (0x00BBGGRR)
        caption_color = ctypes.c_int(0x000F0A09)
        dwmapi.DwmSetWindowAttribute(
            hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color)
        )

        # Apply custom .ico to titlebar & taskbar
        ico_candidates = []
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            ico_candidates.append(
                Path(sys._MEIPASS) / "assets" / "icons" / "ghosttrax-player.ico"  # type: ignore[attr-defined]
            )
        ico_candidates.append(_SRC_DIR / "assets" / "icons" / "ghosttrax-player.ico")
        ico_path = next((p for p in ico_candidates if p.is_file()), None)
        if ico_path:
            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x0010
            WM_SETICON = 0x0080
            hicon_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            hicon_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if hicon_big:
                user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_big)
            if hicon_small:
                user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_small)
    except Exception:
        pass


class DesktopBridge:
    """JS-callable native desktop capabilities exposed via window.pywebview.api."""

    def __init__(self, backend: Any, base_url: str, webview_module: Any):
        self._backend = backend
        self._base_url = base_url
        self._webview = webview_module
        self._main_window: Any = None
        self._stage_window: Any = None

    def bind_main_window(self, window: Any) -> None:
        self._main_window = window

    def pick_folder(self) -> Dict[str, Any]:
        """Open native OS folder picker dialog."""
        if not self._main_window:
            return {"cancelled": True}
        dialog_type = getattr(
            getattr(self._webview, "FileDialog", None),
            "FOLDER",
            getattr(self._webview, "FOLDER_DIALOG", 20),
        )
        result = self._main_window.create_file_dialog(dialog_type)
        if not result:
            return {"cancelled": True}
        folder = str(result[0] if isinstance(result, (list, tuple)) else result)
        return {"cancelled": False, "path": folder}

    def pick_zip_file(self) -> Dict[str, Any]:
        """Open native OS karaoke .zip file picker and register for instant playback."""
        if not self._main_window:
            return {"cancelled": True}
        dialog_type = getattr(
            getattr(self._webview, "FileDialog", None),
            "OPEN",
            getattr(self._webview, "OPEN_DIALOG", 10),
        )
        result = self._main_window.create_file_dialog(
            dialog_type,
            allow_multiple=False,
            file_types=("Karaoke ZIP (*.zip)", "All files (*.*)"),
        )
        if not result:
            return {"cancelled": True}
        zip_path = Path(str(result[0] if isinstance(result, (list, tuple)) else result))
        try:
            track_ref, meta = self._backend.register_direct_file(zip_path)
            return {"cancelled": False, "track_ref": track_ref, "meta": meta}
        except Exception as exc:
            return {"cancelled": False, "error": str(exc)}

    def open_stage_window(self) -> Dict[str, Any]:
        """Open (or focus) a separate native Stage window for a 2nd monitor / TV."""
        if self._stage_window is not None:
            try:
                self._stage_window.show()
                return {"open": True, "already_open": True}
            except Exception:
                self._stage_window = None

        stage_url = f"{self._base_url}/stage"
        win = self._webview.create_window(
            "GhostTrax Stage",
            stage_url,
            width=1024,
            height=720,
            min_size=(480, 360),
            background_color="#090A0F",
        )
        self._stage_window = win

        def on_stage_closed() -> None:
            self._stage_window = None

        try:
            win.events.closed += on_stage_closed
        except Exception:
            pass

        threading.Thread(
            target=_apply_windows_chrome, args=("GhostTrax Stage",), daemon=True
        ).start()
        return {"open": True, "already_open": False}

    def close_stage_window(self) -> Dict[str, Any]:
        if self._stage_window is not None:
            try:
                self._stage_window.destroy()
            except Exception:
                pass
            self._stage_window = None
        return {"open": False}

    def toggle_fullscreen(self) -> Dict[str, Any]:
        if self._main_window:
            try:
                self._main_window.toggle_fullscreen()
                return {"ok": True}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
        return {"ok": False}

    def toggle_stage_fullscreen(self) -> Dict[str, Any]:
        if self._stage_window:
            try:
                self._stage_window.toggle_fullscreen()
                return {"ok": True}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
        return {"ok": False}

    def reveal_song(self, song_id: int) -> Dict[str, Any]:
        song = self._backend.library.get_song(int(song_id))
        if not song:
            return {"ok": False, "error": "Song not found"}
        p = Path(song.path)
        if not p.exists():
            return {"ok": False, "error": "File does not exist"}
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", f"/select,{p}"])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(p)])
            else:
                subprocess.Popen(["xdg-open", str(p.parent)])
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def open_external(self, url: str) -> Dict[str, Any]:
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            webbrowser.open(url)
            return {"ok": True}
        return {"ok": False}


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="GhostTraxPlayer",
        description="GhostTrax Player — Open-source CD+G & multi-stem karaoke studio player.",
    )
    parser.add_argument(
        "track",
        nargs="?",
        help="Optional path to a karaoke .zip file to play immediately.",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Open the UI in the system default web browser instead of the native window.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run only the local HTTP server without opening any window (for scripting/testing).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="TCP port on 127.0.0.1 (0 picks a free ephemeral port).",
    )
    parser.add_argument(
        "--db",
        type=str,
        default=None,
        help="Optional custom SQLite library database path.",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Optional custom player.conf path.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable WebView DevTools for UI debugging.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    from server import GhostTraxBackend, start_server

    args = _parse_args(argv)
    library = Library(Path(args.db)) if args.db else Library()
    config = LibraryConfig(Path(args.config)) if args.config else LibraryConfig()

    use_native = not args.browser and not args.headless
    webview_mod = None
    if use_native:
        try:
            import webview as _webview  # type: ignore[import-not-found]

            webview_mod = _webview
        except Exception as exc:
            print(f"[GhostTraxPlayer] Native WebView unavailable ({exc}); falling back to browser.")
            use_native = False

    backend = GhostTraxBackend(library=library, config=config, is_desktop=use_native)

    # Register direct CLI track if passed
    if args.track:
        track_path = Path(args.track)
        try:
            backend.register_direct_file(track_path, make_initial=True)
        except Exception as exc:
            print(f"[GhostTraxPlayer] Failed to open '{track_path}': {exc}", file=sys.stderr)
            return 1

    # Kick off a quick non-blocking incremental refresh of configured scan folders
    if config.scan_dirs and not args.headless:
        backend.start_scan(wait=False)

    httpd, port, _thread = start_server(backend, host="127.0.0.1", port=args.port)
    base_url = f"http://127.0.0.1:{port}"

    try:
        if args.headless:
            print(f"GHOSTTRAX_READY {base_url}", flush=True)
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                return 0

        if not use_native or webview_mod is None:
            print(f"GhostTrax Player running at {base_url}", flush=True)
            webbrowser.open(base_url)
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                return 0

        bridge = DesktopBridge(backend, base_url, webview_mod)
        window = webview_mod.create_window(
            "GhostTrax Player",
            base_url,
            js_api=bridge,
            width=1420,
            height=880,
            min_size=(980, 640),
            background_color="#090A0F",
        )
        bridge.bind_main_window(window)

        def on_shown() -> None:
            threading.Thread(
                target=_apply_windows_chrome, args=("GhostTrax Player",), daemon=True
            ).start()

        try:
            window.events.shown += on_shown
        except Exception:
            on_shown()

        # On Windows prefer Edge WebView2 (edgechromium) explicitly
        gui_backend = "edgechromium" if sys.platform == "win32" else None
        webview_mod.start(gui=gui_backend, debug=args.debug)
        return 0
    finally:
        try:
            httpd.shutdown()
            httpd.server_close()
        except Exception:
            pass
        backend.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
