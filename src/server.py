"""Local embedded HTTP server and REST API for GhostTrax Player.

Binds strictly to 127.0.0.1 and serves:
  - The built Svelte 5 desktop UI (SPA at ``/`` and pop-out stage at ``/stage``)
  - Library CRUD, search, favorites, scan progress, folder config, and settings
  - Zero-temp-leak in-memory streaming of CDG, multi-stem MP3 (with HTTP 206
    byte-range support), and GhostTrax .gtx/.txt synced lyrics straight from
    karaoke ZIP archives.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import zipfile
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from library import Library, LibraryConfig, is_valid_karaoke_zip, scan_directory
from trackpack import ZipTrackInfo, build_synced_lyrics, inspect_karaoke_zip

APP_VERSION = "2.0.0"
MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # 200 MB safety cap for drag-and-drop zip

# Explicit MIME map (Windows registry can misreport .js as text/plain)
MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".wasm": "application/wasm",
    ".mp3": "audio/mpeg",
    ".cdg": "application/octet-stream",
}


def resolve_web_root() -> Optional[Path]:
    """Locate built frontend static assets in PyInstaller bundle or source tree."""
    candidates: List[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "web")  # type: ignore[attr-defined]
    repo_root = Path(__file__).resolve().parent.parent
    candidates.append(repo_root / "frontend" / "dist")
    candidates.append(Path(__file__).resolve().parent / "web")
    for c in candidates:
        if (c / "index.html").is_file():
            return c
    return None


def resolve_assets_root() -> Optional[Path]:
    """Locate icon / static branding assets."""
    candidates: List[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "assets")  # type: ignore[attr-defined]
    candidates.append(Path(__file__).resolve().parent / "assets")
    for c in candidates:
        if c.is_dir():
            return c
    return None


class LoadedZipTrack:
    """In-memory cached contents of a single karaoke ZIP archive."""

    def __init__(self, zip_path: Path, info: ZipTrackInfo):
        self.zip_path = zip_path
        self.info = info
        self.mtime = zip_path.stat().st_mtime if zip_path.exists() else 0.0
        self.cdg_bytes: bytes = b""
        self.stems: Dict[str, bytes] = {}
        self.lyrics_payload: Dict[str, Any] = {
            "has_gtx": False,
            "duet_mode": False,
            "look_settings": {},
            "lines": [],
            "plain_text": "",
        }
        self._load()

    def _load(self) -> None:
        with zipfile.ZipFile(self.zip_path, "r") as zf:
            entries = self.info.entries
            if entries.get("cdg"):
                self.cdg_bytes = zf.read(entries["cdg"])  # type: ignore[arg-type]
            for stem_key in ("music", "vocals", "harmony"):
                member = entries.get(stem_key)
                if member:
                    self.stems[stem_key] = zf.read(member)

            gtx_data = None
            if entries.get("gtx"):
                try:
                    gtx_data = json.loads(
                        zf.read(entries["gtx"]).decode("utf-8", errors="replace")  # type: ignore[arg-type]
                    )
                except Exception:
                    gtx_data = None

            plain_text = None
            if entries.get("txt"):
                try:
                    plain_text = zf.read(entries["txt"]).decode("utf-8", errors="replace")  # type: ignore[arg-type]
                except Exception:
                    plain_text = None

            self.lyrics_payload = build_synced_lyrics(gtx_data, plain_text)


class TrackCache:
    """Thread-safe bounded LRU cache of decompressed karaoke ZIPs."""

    def __init__(self, max_tracks: int = 2):
        self._max = max(1, int(max_tracks))
        self._lock = threading.Lock()
        self._cache: "OrderedDict[str, LoadedZipTrack]" = OrderedDict()

    def get(self, zip_path: Path) -> LoadedZipTrack:
        resolved = zip_path.resolve()
        key = str(resolved)
        current_mtime = resolved.stat().st_mtime
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None and abs(cached.mtime - current_mtime) < 0.01:
                self._cache.move_to_end(key)
                return cached

        info = inspect_karaoke_zip(resolved, compute_duration=True)
        if info is None:
            raise ValueError("Invalid karaoke ZIP: missing .cdg or .mp3")
        loaded = LoadedZipTrack(resolved, info)

        with self._lock:
            self._cache[key] = loaded
            self._cache.move_to_end(key)
            while len(self._cache) > self._max:
                self._cache.popitem(last=False)
        return loaded

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()


class GhostTraxBackend:
    """Shared application state for the embedded HTTP server and desktop bridge."""

    def __init__(
        self,
        library: Optional[Library] = None,
        config: Optional[LibraryConfig] = None,
        web_root: Optional[Path] = None,
        is_desktop: bool = False,
    ):
        self.library = library or Library()
        self.config = config or LibraryConfig()
        self.web_root = web_root if web_root is not None else resolve_web_root()
        self.assets_root = resolve_assets_root()
        self.is_desktop = is_desktop
        self.cache = TrackCache(max_tracks=2)

        self._direct_lock = threading.Lock()
        self._direct_tracks: Dict[str, Path] = {}
        self._upload_dir: Optional[Path] = None
        self.initial_track_ref: Optional[str] = None

        self._scan_lock = threading.Lock()
        self._scan_state: Dict[str, Any] = {
            "running": False,
            "scanned": 0,
            "total": 0,
            "current_file": "",
            "zips_added": 0,
            "pairs_zipped": 0,
            "folders": [],
            "error": None,
        }

        # Lazily backfill legacy duration=0 rows without blocking startup
        self._backfill_thread = threading.Thread(
            target=self._background_backfill, name="ghosttrax-backfill", daemon=True
        )
        self._backfill_thread.start()

    def _background_backfill(self) -> None:
        try:
            self.library.backfill_metadata(limit=250)
        except Exception:
            pass

    def register_direct_file(self, zip_path: Path, make_initial: bool = False) -> Tuple[str, Dict[str, Any]]:
        """Register a local karaoke .zip for direct playback without mutating library DB."""
        resolved = Path(zip_path).resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"File not found: {resolved}")
        info = inspect_karaoke_zip(resolved, compute_duration=True)
        if info is None:
            raise ValueError("ZIP must contain a .cdg file and at least one .mp3 file")

        token = f"direct:{secrets.token_urlsafe(12)}"
        with self._direct_lock:
            self._direct_tracks[token] = resolved
            if make_initial:
                self.initial_track_ref = token

        return token, self._meta_from_info(token, info, song_id=None, favorite=False)

    def save_uploaded_zip(self, filename: str, payload: bytes) -> Tuple[str, Dict[str, Any]]:
        """Persist a drag-and-drop uploaded .zip to a session temp folder and register it."""
        if not payload or len(payload) > MAX_UPLOAD_BYTES:
            raise ValueError("Uploaded file is empty or exceeds 200 MB limit")
        safe_name = Path(filename or "dropped_track.zip").name
        safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", safe_name).strip() or "track.zip"
        if not safe_name.lower().endswith(".zip"):
            safe_name += ".zip"

        with self._direct_lock:
            if self._upload_dir is None:
                self._upload_dir = Path(tempfile.mkdtemp(prefix="ghosttrax_uploads_"))
            target = self._upload_dir / f"{secrets.token_hex(4)}_{safe_name}"

        target.write_bytes(payload)
        if not is_valid_karaoke_zip(target):
            target.unlink(missing_ok=True)
            raise ValueError("Dropped file is not a valid MP3+CDG karaoke ZIP")

        # Keep clean original filename for display parsing by writing into subfolder with exact name
        clean_dir = target.parent / secrets.token_hex(4)
        clean_dir.mkdir(parents=True, exist_ok=True)
        final_path = clean_dir / safe_name
        target.replace(final_path)
        return self.register_direct_file(final_path)

    def resolve_track_ref(self, track_ref: str) -> Tuple[Path, Optional[int], bool]:
        """Resolve a track reference ('42' or 'direct:<tok>') into (zip_path, db_song_id, favorite)."""
        if track_ref.startswith("direct:"):
            with self._direct_lock:
                path = self._direct_tracks.get(track_ref)
            if path is None or not path.is_file():
                raise FileNotFoundError("Direct track not found")
            return path, None, False

        try:
            db_id = int(track_ref)
        except ValueError as exc:
            raise FileNotFoundError("Invalid track reference") from exc

        song = self.library.get_song(db_id)
        if song is None:
            raise FileNotFoundError("Song not found in library")
        p = Path(song.path)
        if not p.is_file():
            raise FileNotFoundError(f"Karaoke file missing on disk: {p.name}")
        return p, song.id, bool(song.favorite)

    def _meta_from_info(
        self,
        track_ref: str,
        info: ZipTrackInfo,
        song_id: Optional[int],
        favorite: bool,
    ) -> Dict[str, Any]:
        return {
            "track_ref": track_ref,
            "song_id": song_id,
            "artist": info.artist,
            "title": info.title,
            "prefix": info.prefix,
            "catalog_id": info.song_id,
            "track_code": info.track_code,
            "duration": info.duration,
            "has_cdg": info.has_cdg,
            "has_music": info.has_music,
            "has_vocals": info.has_vocals,
            "has_harmony": info.has_harmony,
            "has_gtx": info.has_gtx,
            "has_lyrics": info.has_lyrics,
            "favorite": favorite,
            "filename": info.path.name,
        }

    def get_track_meta(self, track_ref: str) -> Dict[str, Any]:
        zip_path, db_id, fav = self.resolve_track_ref(track_ref)
        loaded = self.cache.get(zip_path)
        meta = self._meta_from_info(track_ref, loaded.info, song_id=db_id, favorite=fav)
        meta["cdg_size"] = len(loaded.cdg_bytes)
        meta["available_stems"] = sorted(loaded.stems.keys())
        return meta

    def start_scan(
        self,
        folders: Optional[List[Path]] = None,
        move_to_processed: Optional[bool] = None,
        wait: bool = False,
    ) -> Dict[str, Any]:
        """Scan one or more library folders (async by default, sync when wait=True)."""
        target_folders = [Path(f) for f in (folders if folders is not None else self.config.scan_dirs)]
        auto_zip = (
            bool(self.config.settings.get("auto_zip", True))
            if move_to_processed is None
            else bool(move_to_processed)
        )

        with self._scan_lock:
            if self._scan_state["running"]:
                return dict(self._scan_state)
            self._scan_state = {
                "running": True,
                "scanned": 0,
                "total": 0,
                "current_file": "",
                "zips_added": 0,
                "pairs_zipped": 0,
                "folders": [str(f) for f in target_folders],
                "error": None,
            }

        def worker() -> None:
            total_zips = 0
            total_pairs = 0
            err: Optional[str] = None
            try:
                for folder in target_folders:
                    if not folder.exists():
                        continue

                    def on_progress(idx: int, tot: int, fname: str) -> None:
                        with self._scan_lock:
                            self._scan_state["scanned"] = idx
                            self._scan_state["total"] = tot
                            self._scan_state["current_file"] = fname

                    z, p = scan_directory(
                        folder,
                        self.library,
                        move_to_processed=auto_zip,
                        progress_callback=on_progress,
                    )
                    total_zips += z
                    total_pairs += p
            except Exception as exc:
                err = str(exc)
            finally:
                with self._scan_lock:
                    self._scan_state["running"] = False
                    self._scan_state["zips_added"] = total_zips
                    self._scan_state["pairs_zipped"] = total_pairs
                    self._scan_state["error"] = err

        if wait:
            worker()
            return self.scan_status()

        threading.Thread(target=worker, name="ghosttrax-scan", daemon=True).start()
        return self.scan_status()

    def scan_status(self) -> Dict[str, Any]:
        with self._scan_lock:
            return dict(self._scan_state)

    def cleanup(self) -> None:
        if hasattr(self, "_backfill_thread") and self._backfill_thread.is_alive():
            self._backfill_thread.join(timeout=2.0)
        self.cache.clear()
        with self._direct_lock:
            if self._upload_dir and self._upload_dir.exists():
                shutil.rmtree(self._upload_dir, ignore_errors=True)
                self._upload_dir = None


def _parse_byte_range(range_header: str, total_len: int) -> Optional[Tuple[int, int]]:
    """Parse an HTTP Range header like 'bytes=0-1023', 'bytes=500-', or 'bytes=-500'."""
    if not range_header or not range_header.lower().startswith("bytes="):
        return None
    spec = range_header[6:].split(",")[0].strip()
    if "-" not in spec:
        return None
    start_s, end_s = spec.split("-", 1)
    try:
        if not start_s:
            suffix = int(end_s)
            if suffix <= 0:
                return None
            start = max(0, total_len - suffix)
            end = total_len - 1
        else:
            start = int(start_s)
            end = int(end_s) if end_s else total_len - 1
        if start < 0 or start >= total_len:
            return None
        end = min(end, total_len - 1)
        if end < start:
            return None
        return start, end
    except ValueError:
        return None


class GhostTraxHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: Tuple[str, int], backend: GhostTraxBackend):
        self.backend = backend
        super().__init__(server_address, GhostTraxRequestHandler)


class GhostTraxRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # pragma: no cover - quiet server
        if os.environ.get("GHOSTTRAX_HTTP_LOG"):
            super().log_message(format, *args)

    @property
    def backend(self) -> GhostTraxBackend:
        return self.server.backend  # type: ignore[attr-defined]

    def _is_origin_allowed(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        parsed = urlparse(origin)
        if parsed.scheme != "http":
            return False
        return parsed.hostname in ("127.0.0.1", "localhost")

    def _send_json(self, payload: Any, status: int = 200) -> None:
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def _send_bytes(
        self,
        data: bytes,
        content_type: str,
        status: int = 200,
        cache_control: str = "private, max-age=300",
        support_ranges: bool = False,
    ) -> None:
        total = len(data)
        if support_ranges and self.headers.get("Range"):
            rng = _parse_byte_range(self.headers.get("Range", ""), total)
            if rng is None:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            start, end = rng
            chunk = data[start : end + 1]
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", content_type)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
            self.send_header("Content-Length", str(len(chunk)))
            self.send_header("Cache-Control", cache_control)
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
            return

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if support_ranges:
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(total))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def _drain_request_body(self) -> None:
        """Consume any unread request body so HTTP/1.1 keep-alive stays synchronized."""
        if getattr(self, "_body_consumed", False):
            return
        self._body_consumed = True
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > 0:
            remaining = length
            while remaining > 0:
                chunk = self.rfile.read(min(remaining, 65536))
                if not chunk:
                    break
                remaining -= len(chunk)

    def _read_json_body(self) -> Dict[str, Any]:
        self._body_consumed = True
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        if length > 2 * 1024 * 1024:
            raise ValueError("JSON body too large")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object")
        return parsed

    def do_HEAD(self) -> None:
        self._body_consumed = True
        self.do_GET()

    def do_GET(self) -> None:
        self._body_consumed = True
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query)

        if path.startswith("/api/"):
            self._handle_api_get(path, qs)
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        self._body_consumed = False
        try:
            if not self._is_origin_allowed():
                self._drain_request_body()
                self._send_json({"error": "Forbidden origin"}, status=403)
                return
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            qs = parse_qs(parsed.query)
            self._handle_api_post(path, qs)
        finally:
            self._drain_request_body()

    def do_DELETE(self) -> None:
        self._body_consumed = False
        try:
            if not self._is_origin_allowed():
                self._drain_request_body()
                self._send_json({"error": "Forbidden origin"}, status=403)
                return
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            self._handle_api_delete(path)
        finally:
            self._drain_request_body()

    def _handle_api_get(self, path: str, qs: Dict[str, List[str]]) -> None:
        try:
            if path == "/api/health":
                self._send_json(
                    {
                        "ok": True,
                        "version": APP_VERSION,
                        "desktop": self.backend.is_desktop,
                        "stats": self.backend.library.stats(),
                    }
                )
                return

            if path == "/api/initial-track":
                ref = self.backend.initial_track_ref
                if not ref:
                    self._send_json({"track": None})
                    return
                meta = self.backend.get_track_meta(ref)
                self._send_json({"track": meta})
                return

            if path == "/api/library":
                query = (qs.get("q") or [""])[0]
                sort = (qs.get("sort") or ["artist"])[0]
                favorites_only = (qs.get("favorites") or ["0"])[0] in ("1", "true", "yes")
                vocals_only = (qs.get("vocals") or ["0"])[0] in ("1", "true", "yes")
                recent_only = (qs.get("recent") or ["0"])[0] in ("1", "true", "yes")
                limit = min(5000, max(1, int((qs.get("limit") or ["2000"])[0])))
                songs = self.backend.library.query_songs(
                    query=query,
                    limit=limit,
                    sort=sort,
                    favorites_only=favorites_only,
                    vocals_only=vocals_only,
                    recent_only=recent_only,
                )
                self._send_json(
                    {
                        "songs": [s.to_dict() for s in songs],
                        "count": len(songs),
                        "stats": self.backend.library.stats(),
                    }
                )
                return

            if path == "/api/library/scan/status":
                self._send_json(self.backend.scan_status())
                return

            if path == "/api/folders":
                folders = [
                    {
                        "path": str(d),
                        "exists": d.exists(),
                        "name": d.name or str(d),
                    }
                    for d in self.backend.config.scan_dirs
                ]
                self._send_json({"folders": folders})
                return

            if path == "/api/settings":
                self._send_json({"settings": dict(self.backend.config.settings)})
                return

            # /api/tracks/<track_ref>/meta | cdg | lyrics | audio/<stem>
            m = re.match(r"^/api/tracks/([^/]+)/(meta|cdg|lyrics|audio/(music|vocals|harmony))$", path)
            if m:
                track_ref = m.group(1)
                action = m.group(2)
                stem = m.group(3)

                if action == "meta":
                    self._send_json(self.backend.get_track_meta(track_ref))
                    return

                zip_path, _, _ = self.backend.resolve_track_ref(track_ref)
                loaded = self.backend.cache.get(zip_path)

                if action == "cdg":
                    self._send_bytes(
                        loaded.cdg_bytes,
                        content_type="application/octet-stream",
                        cache_control="private, max-age=300",
                    )
                    return

                if action == "lyrics":
                    self._send_json(loaded.lyrics_payload)
                    return

                if stem:
                    audio_bytes = loaded.stems.get(stem)
                    if audio_bytes is None:
                        self._send_json({"error": f"Stem '{stem}' not available"}, status=404)
                        return
                    self._send_bytes(
                        audio_bytes,
                        content_type="audio/mpeg",
                        cache_control="private, max-age=300",
                        support_ranges=True,
                    )
                    return

            self._send_json({"error": "Not found"}, status=404)
        except FileNotFoundError as exc:
            self._send_json({"error": str(exc)}, status=404)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:
            self._send_json({"error": f"Server error: {exc}"}, status=500)

    def _handle_api_post(self, path: str, qs: Dict[str, List[str]]) -> None:
        try:
            if path == "/api/library/scan":
                body = self._read_json_body()
                folder_str = body.get("folder")
                sync = bool(body.get("sync", False))
                auto_zip = body.get("move_to_processed")
                folders: Optional[List[Path]] = None
                if folder_str:
                    p = Path(str(folder_str))
                    if not p.is_dir():
                        self._send_json({"error": f"Folder not found: {p}"}, status=400)
                        return
                    self.backend.config.add_folder(p)
                    folders = [p]
                status = self.backend.start_scan(
                    folders=folders,
                    move_to_processed=auto_zip,
                    wait=sync,
                )
                self._send_json(status)
                return

            if path == "/api/library/clean":
                removed = self.backend.library.remove_missing()
                self._send_json(
                    {"removed": removed, "stats": self.backend.library.stats()}
                )
                return

            if path == "/api/library/backfill":
                updated = self.backend.library.backfill_metadata(limit=500)
                self._send_json(
                    {"updated": updated, "stats": self.backend.library.stats()}
                )
                return

            if path == "/api/folders":
                body = self._read_json_body()
                folder_str = str(body.get("path") or "").strip()
                if not folder_str:
                    self._send_json({"error": "Missing folder path"}, status=400)
                    return
                folder = Path(folder_str)
                if not folder.is_dir():
                    self._send_json({"error": f"Directory does not exist: {folder}"}, status=400)
                    return
                added = self.backend.config.add_folder(folder)
                scan_now = bool(body.get("scan", True))
                sync = bool(body.get("sync", False))
                scan_state = (
                    self.backend.start_scan(folders=[folder], wait=sync)
                    if scan_now
                    else None
                )
                self._send_json({"added": added, "path": str(folder.resolve()), "scan": scan_state})
                return

            if path == "/api/settings":
                body = self._read_json_body()
                updated = self.backend.config.update_settings(body)
                self._send_json({"settings": updated})
                return

            if path == "/api/open-upload":
                self._body_consumed = True
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length <= 0 or length > MAX_UPLOAD_BYTES:
                    self._send_json({"error": "File is empty or exceeds 200 MB limit"}, status=400)
                    return
                raw_name = self.headers.get("X-Filename") or (qs.get("filename") or ["track.zip"])[0]
                filename = unquote(raw_name)
                payload = self.rfile.read(length)
                track_ref, meta = self.backend.save_uploaded_zip(filename, payload)
                self._send_json({"ok": True, "track_ref": track_ref, "meta": meta})
                return

            m_fav = re.match(r"^/api/songs/(\d+)/favorite$", path)
            if m_fav:
                song = self.backend.library.toggle_favorite(int(m_fav.group(1)))
                if song is None:
                    self._send_json({"error": "Song not found"}, status=404)
                    return
                self._send_json({"song": song.to_dict()})
                return

            m_play = re.match(r"^/api/songs/(\d+)/played$", path)
            if m_play:
                song = self.backend.library.record_play(int(m_play.group(1)))
                if song is None:
                    self._send_json({"error": "Song not found"}, status=404)
                    return
                self._send_json({"song": song.to_dict()})
                return

            self._send_json({"error": "Not found"}, status=404)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:
            self._send_json({"error": f"Server error: {exc}"}, status=500)

    def _handle_api_delete(self, path: str) -> None:
        try:
            if path == "/api/folders":
                body = self._read_json_body()
                folder_str = str(body.get("path") or "").strip()
                if not folder_str:
                    self._send_json({"error": "Missing folder path"}, status=400)
                    return
                removed = self.backend.config.remove_folder(Path(folder_str))
                self._send_json({"removed": removed})
                return

            self._send_json({"error": "Not found"}, status=404)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:
            self._send_json({"error": f"Server error: {exc}"}, status=500)

    def _serve_static(self, path: str) -> None:
        # Also allow serving brand icon directly from src/assets/icons/
        if path.startswith("/brand/"):
            assets = self.backend.assets_root
            if assets:
                rel = path[len("/brand/"):].lstrip("/")
                target = (assets / rel).resolve()
                if target.is_file() and _is_within(target, assets.resolve()):
                    ctype = MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
                    self._send_bytes(
                        target.read_bytes(),
                        content_type=ctype,
                        cache_control="public, max-age=86400",
                    )
                    return

        web_root = self.backend.web_root
        if web_root is None:
            html = (
                "<!doctype html><html><body style='background:#090A0F;color:#E6ECF5;"
                "font-family:system-ui;padding:40px'>"
                "<h1>GhostTrax Player</h1>"
                "<p>Frontend bundle not built yet. Run <code>cd frontend && npm install && npm run build</code>.</p>"
                "</body></html>"
            ).encode("utf-8")
            self._send_bytes(html, content_type="text/html; charset=utf-8", status=503, cache_control="no-store")
            return

        root_resolved = web_root.resolve()
        rel_path = path.lstrip("/")
        if not rel_path or rel_path in ("stage", "stage/"):
            target = root_resolved / "index.html"
        else:
            candidate = (root_resolved / rel_path).resolve()
            if candidate.is_file() and _is_within(candidate, root_resolved):
                target = candidate
            elif "." not in Path(rel_path).name:
                target = root_resolved / "index.html"
            else:
                self._send_json({"error": "Asset not found"}, status=404)
                return

        ctype = MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
        cache = (
            "no-cache"
            if target.name == "index.html"
            else "public, max-age=31536000, immutable"
        )
        self._send_bytes(target.read_bytes(), content_type=ctype, cache_control=cache)


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def start_server(
    backend: GhostTraxBackend,
    host: str = "127.0.0.1",
    port: int = 0,
) -> Tuple[GhostTraxHTTPServer, int, threading.Thread]:
    """Start the local HTTP server in a daemon thread and return (server, actual_port, thread)."""
    httpd = GhostTraxHTTPServer((host, port), backend)
    actual_port = int(httpd.server_address[1])
    thread = threading.Thread(
        target=httpd.serve_forever,
        kwargs={"poll_interval": 0.25},
        name="ghosttrax-http",
        daemon=True,
    )
    thread.start()
    return httpd, actual_port, thread
