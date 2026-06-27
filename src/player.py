"""GhostTrax Player — CDG + MP3 karaoke player with library browser.

Usage:
    python3 src/player.py                          # open library browser
    python3 src/player.py /path/to/song.zip        # play directly

Controls (during playback):
    Space       play / pause
    Left/Right  seek -/+ 5 seconds
    Up/Down     seek -/+ 30 seconds
    F           toggle full screen
    M           cycle audio preset (music / vocals / both)
    Mouse       drag volume sliders at the bottom
    Esc         quit full screen / close player window
"""

import os
import sys
import io
import zipfile
import tempfile
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from typing import Optional

import pygame
import license_check

from library import Library, scan_directory, Song
from cdg_player_lib import CDGPlayer, SCREEN_WIDTH, SCREEN_HEIGHT, PACKETS_PER_SECOND


def _is_vocal_reference(path: Path) -> bool:
    """Return True for MP3s that are meant as vocal reference tracks, not playback backing tracks."""
    stem = path.stem.lower().replace(" ", "")
    return stem.endswith("_vocals") or stem.endswith("(vocals)") or stem.endswith("-vocals")


def _find_case_insensitive(paths: list[Path], name: str) -> Optional[Path]:
    wanted = name.lower()
    return next((p for p in paths if p.name.lower() == wanted), None)


def _choose_audio_pair(cdg: Path, mp3s: list[Path]) -> tuple[Optional[Path], Optional[Path]]:
    """Choose music/vocal MP3s for a CDG, supporting old and new GhostTrax naming.

    Current compatible package naming is:
      xxx.cdg
      xxx.mp3
      xxx(vocals).mp3

    Older GhostTrax packages used xxx_music.mp3 and xxx_vocals.mp3.
    The fallback deliberately excludes vocal-reference files from the music slot.
    """
    base = cdg.stem
    sorted_mp3s = sorted(mp3s, key=lambda p: p.name.lower())

    music = (
        _find_case_insensitive(sorted_mp3s, f"{base}.mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}_music.mp3")
    )
    vocals = (
        _find_case_insensitive(sorted_mp3s, f"{base}(vocals).mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}_vocals.mp3")
    )

    if vocals is None:
        vocals = next((p for p in sorted_mp3s if _is_vocal_reference(p)), None)
    if music is None:
        music = next((p for p in sorted_mp3s if not _is_vocal_reference(p)), None)

    return music, vocals


class TrackPack:
    """Container for extracted GhostTrax zip or explicit CDG+MP3 pair."""

    def __init__(self, cdg: Path, music: Optional[Path], vocals: Optional[Path], temp_dir=None):
        self.cdg = cdg
        self.music = music
        self.vocals = vocals
        self.temp_dir = temp_dir
        self.current_audio = "music"  # music | vocals | both

    @classmethod
    def from_zip(cls, zip_path: Path):
        temp = Path(tempfile.mkdtemp(prefix="ghosttrax_player_"))
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(temp)

        cdg = next((f for f in sorted(temp.rglob("*.cdg"), key=lambda p: p.name.lower())), None)

        if not cdg:
            raise ValueError("No .cdg file found in zip")

        mp3s = list(temp.rglob("*.mp3"))
        music, vocals = _choose_audio_pair(cdg, mp3s)

        if not music and not vocals:
            raise ValueError("No .mp3 audio file found in zip")

        return cls(cdg, music, vocals, temp)

    def active_audio_path(self) -> Optional[Path]:
        """Return the dominant audio path for duration detection."""
        return self.music or self.vocals

    def toggle_audio(self):
        """Legacy no-op; volume sliders now control channels independently."""
        return "music"


def get_audio_duration(path: Optional[Path]) -> float:
    if not path or not path.exists():
        return 0.0
    for cmd_name in ("ffprobe", "ffmpeg"):
        cmd = [cmd_name, "-v", "error"]
        if cmd_name == "ffprobe":
            cmd += ["-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1"]
        else:
            cmd += ["-i"]
        cmd += [str(path)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            try:
                return float(result.stdout.strip().splitlines()[0])
            except ValueError:
                pass
        elif cmd_name == "ffmpeg" and "Duration:" in result.stderr:
            import re
            m = re.search(r"Duration:\s+(\d+):(\d+):([\d.]+)", result.stderr)
            if m:
                h, m_, s = m.groups()
                return int(h) * 3600 + int(m_) * 60 + float(s)
    return 0.0


def format_time(seconds: float) -> str:
    seconds = max(0, seconds)
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"


class PlaybackWindow:
    """Pygame window for CDG + audio playback."""

    def __init__(self, pack: TrackPack, parent_close_callback=None):
        self.pack = pack
        self.parent_close_callback = parent_close_callback
        self.cdg = CDGPlayer(Path(pack.cdg).read_bytes())
        self.duration = get_audio_duration(pack.active_audio_path())

        pygame.init()
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
        pygame.display.set_caption("GhostTrax Player")

        self.screen = pygame.display.set_mode((SCREEN_WIDTH * 3, SCREEN_HEIGHT * 3), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("sans", 24)
        self.fullscreen = False
        self.paused = True
        self.position = 0.0
        self.audio_offset = 0.0
        self.start_tick = 0

        self.music_channel = None
        self.vocals_channel = None
        self.music_volume = 0.9
        # Start in karaoke mode: vocals are loaded/synced but silent until the
        # host deliberately raises the slider or presses M.
        self.vocals_volume = 0.0
        self._load_audio()

    def _get_sound_at_pos(self, path: Path, pos: float) -> Optional[pygame.mixer.Sound]:
        """Load the audio file, slicing it from pos using ffmpeg if pos > 0."""
        if not path or not path.exists():
            return None
        if pos <= 0.001:
            try:
                return pygame.mixer.Sound(str(path))
            except Exception as e:
                print(f"Error loading full audio {path}: {e}")
                return None

        cmd = [
            "ffmpeg",
            "-y",
            "-ss", f"{pos:.3f}",
            "-i", str(path),
            "-c:a", "copy",
            "-f", "mp3",
            "pipe:1"
        ]
        try:
            result = subprocess.run(cmd, capture_output=True)
            if result.returncode == 0:
                return pygame.mixer.Sound(io.BytesIO(result.stdout))
            else:
                print(f"FFmpeg slice error: {result.stderr.decode()}")
        except Exception as e:
            print(f"FFmpeg execution error: {e}")
        return None

    def _load_audio(self):
        pygame.mixer.stop()
        self.music_channel = None
        self.vocals_channel = None

        # Determine duration from whichever file we have
        for p in (self.pack.music, self.pack.vocals):
            duration = get_audio_duration(p)
            if duration > 0:
                self.duration = duration
                break

        if self.pack.music:
            self.music_channel = pygame.mixer.Channel(0)
            self.music_channel.set_volume(self.music_volume)

        if self.pack.vocals:
            self.vocals_channel = pygame.mixer.Channel(1)
            self.vocals_channel.set_volume(self.vocals_volume)

        self._set_channels_pos(0.0)

    def set_music_volume(self, volume: float):
        self.music_volume = max(0.0, min(1.0, volume))
        if self.music_channel:
            self.music_channel.set_volume(self.music_volume)

    def set_vocals_volume(self, volume: float):
        self.vocals_volume = max(0.0, min(1.0, volume))
        if self.vocals_channel:
            self.vocals_channel.set_volume(self.vocals_volume)

    def _set_channels_pos(self, pos: float):
        if self.pack.music:
            sound = self._get_sound_at_pos(self.pack.music, pos)
            if sound and self.music_channel:
                self.music_channel.play(sound, loops=0)
                if self.paused:
                    self.music_channel.pause()
        if self.pack.vocals:
            sound = self._get_sound_at_pos(self.pack.vocals, pos)
            if sound and self.vocals_channel:
                self.vocals_channel.play(sound, loops=0)
                if self.paused:
                    self.vocals_channel.pause()

    def _pause_channels(self):
        for ch in (self.music_channel, self.vocals_channel):
            if ch:
                ch.pause()

    def _resume_channels(self):
        for ch in (self.music_channel, self.vocals_channel):
            if ch:
                ch.unpause()

    def _stop_channels(self):
        for ch in (self.music_channel, self.vocals_channel):
            if ch:
                ch.stop()

    def _get_playback_pos(self) -> float:
        if self.paused:
            return self.position
        elapsed = (pygame.time.get_ticks() - self.start_tick) / 1000.0
        return self.position + elapsed

    def seek(self, delta: float):
        was_paused = self.paused
        if not was_paused:
            self.position = self._get_playback_pos()
        self.position = max(0.0, min(self.duration, self.position + delta))
        self._set_channels_pos(self.position)
        self.start_tick = pygame.time.get_ticks()

    def toggle_play(self):
        if self.paused:
            self.start_tick = pygame.time.get_ticks()
            self.paused = False
            self._resume_channels()
        else:
            self.position = self._get_playback_pos()
            self.start_tick = pygame.time.get_ticks()
            self.paused = True
            self._pause_channels()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN | pygame.RESIZABLE)
        else:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH * 3, SCREEN_HEIGHT * 3), pygame.RESIZABLE)

    def cycle_audio(self):
        """Cycle which channel(s) are audible via keyboard shortcut."""
        if self.music_volume > 0 and self.vocals_volume == 0:
            # currently music only → vocals only
            self.set_music_volume(0.0)
            self.set_vocals_volume(1.0)
            return "vocals"
        elif self.vocals_volume > 0 and self.music_volume == 0:
            # currently vocals only → both
            self.set_music_volume(1.0)
            self.set_vocals_volume(1.0)
            return "both"
        else:
            # both or other → music only
            self.set_music_volume(1.0)
            self.set_vocals_volume(0.0)
            return "music"

    def run(self):
        cdg_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        slider_font = pygame.font.SysFont("sans", 20)
        dragging = None

        # Auto-start playback
        self.toggle_play()

        def slider_rects():
            w = self.screen.get_width()
            h = self.screen.get_height()
            bar_w = 200
            bar_h = 12
            music_x = (w // 2) - bar_w - 20
            vocals_x = (w // 2) + 20
            y = h - 50
            return {
                "music": pygame.Rect(music_x, y, bar_w, bar_h),
                "vocals": pygame.Rect(vocals_x, y, bar_w, bar_h),
            }

        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.fullscreen:
                            self.toggle_fullscreen()
                        else:
                            running = False
                    elif event.key == pygame.K_SPACE:
                        if self.position >= self.duration:
                            self.position = 0.0
                            self._set_channels_pos(0.0)
                        self.toggle_play()
                    elif event.key == pygame.K_f:
                        self.toggle_fullscreen()
                    elif event.key == pygame.K_LEFT:
                        self.seek(-5)
                    elif event.key == pygame.K_RIGHT:
                        self.seek(5)
                    elif event.key == pygame.K_UP:
                        self.seek(30)
                    elif event.key == pygame.K_DOWN:
                        self.seek(-30)
                    elif event.key == pygame.K_m:
                        mode = self.cycle_audio()
                        print(f"Audio mode: {mode}")
                    elif event.key == pygame.K_HOME:
                        self.position = 0.0
                        self._set_channels_pos(0.0)
                        self.start_tick = pygame.time.get_ticks()

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    rects = slider_rects()
                    for name, rect in rects.items():
                        if rect.collidepoint(event.pos):
                            dragging = name
                            # set volume based on click position
                            volume = (event.pos[0] - rect.x) / rect.width
                            volume = max(0.0, min(1.0, volume))
                            if name == "music":
                                self.set_music_volume(volume)
                            else:
                                self.set_vocals_volume(volume)

                if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    dragging = None

                if event.type == pygame.MOUSEMOTION and dragging:
                    rects = slider_rects()
                    rect = rects[dragging]
                    volume = (event.pos[0] - rect.x) / rect.width
                    volume = max(0.0, min(1.0, volume))
                    if dragging == "music":
                        self.set_music_volume(volume)
                    else:
                        self.set_vocals_volume(volume)

            if not self.paused:
                current_pos = self._get_playback_pos()
                if current_pos >= self.duration:
                    self.position = self.duration
                    self.paused = True
                    self._stop_channels()
                    # Pause at end; press Space to restart
            else:
                current_pos = self.position

            packet_idx = int((current_pos + self.audio_offset) * PACKETS_PER_SECOND)
            packet_idx = max(0, min(packet_idx, self.cdg.num_packets - 1))
            frame = self.cdg.render_frame(packet_idx)

            cdg_surface = pygame.image.frombuffer(frame.pixels, (SCREEN_WIDTH, SCREEN_HEIGHT), "RGB")

            win_rect = self.screen.get_rect()
            scale = min(win_rect.width / SCREEN_WIDTH, win_rect.height / SCREEN_HEIGHT)
            new_w = int(SCREEN_WIDTH * scale)
            new_h = int(SCREEN_HEIGHT * scale)
            scaled = pygame.transform.smoothscale(cdg_surface, (new_w, new_h))

            self.screen.fill((0, 0, 0))
            self.screen.blit(scaled, ((win_rect.width - new_w) // 2, (win_rect.height - new_h) // 2))

            # Overlay info
            overlay = self.font.render(
                f"{format_time(self.position)} / {format_time(self.duration)} | {'PAUSED' if self.paused else 'PLAYING'}",
                True, (255, 255, 255)
            )
            self.screen.blit(overlay, (10, 10))

            # Volume sliders
            rects = slider_rects()
            for name, rect in rects.items():
                vol = self.music_volume if name == "music" else self.vocals_volume
                label = f"Music" if name == "music" else "Vocals"
                color = (0, 200, 0) if name == "music" else (0, 150, 255)
                pygame.draw.rect(self.screen, (80, 80, 80), rect)
                fill_rect = rect.copy()
                fill_rect.width = int(rect.width * vol)
                pygame.draw.rect(self.screen, color, fill_rect)
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 2)
                txt = slider_font.render(f"{label}: {int(vol * 100)}%", True, (255, 255, 255))
                self.screen.blit(txt, (rect.x, rect.y - 22))

            pygame.display.flip()
            self.clock.tick(30)

        self._stop_channels()
        pygame.quit()
        if self.parent_close_callback:
            self.parent_close_callback()


class LibraryBrowser:
    """Tkinter library browser window."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("GhostTrax Player — Library")
        self.root.geometry("900x600")
        self.library = Library()
        self.scan_dirs: list[Path] = []

        self._build_ui()
        self._load_config()
        self._refresh_list()

    def _build_ui(self):
        toolbar = ttk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=10, pady=5)

        ttk.Button(toolbar, text="Scan Folder…", command=self._scan_folder).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Refresh", command=self._refresh_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Clean Missing", command=self._clean_missing).pack(side=tk.LEFT, padx=2)

        ttk.Label(toolbar, text="Search:").pack(side=tk.LEFT, padx=(20, 5))
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *_: self._refresh_list())
        ttk.Entry(toolbar, textvariable=self.search_var, width=30).pack(side=tk.LEFT)

        columns = ("id", "prefix_id", "artist", "title", "duration")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("prefix_id", text="Prefix/ID")
        self.tree.heading("artist", text="Artist")
        self.tree.heading("title", text="Title")
        self.tree.heading("duration", text="Duration")
        self.tree.column("id", width=40, anchor="center")
        self.tree.column("prefix_id", width=120, anchor="center")
        self.tree.column("artist", width=250)
        self.tree.column("title", width=300)
        self.tree.column("duration", width=80, anchor="center")
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.tree.bind("<Double-1>", self._on_play)

        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill=tk.X, padx=10, pady=5)
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(status_frame, textvariable=self.status_var).pack(side=tk.LEFT)

    def _load_config(self):
        config_file = Path.home() / ".ghosttrax" / "player.conf"
        if config_file.exists():
            for line in config_file.read_text().splitlines():
                line = line.strip()
                if line.startswith("scan_dir="):
                    d = Path(line.split("=", 1)[1])
                    if d.exists():
                        self.scan_dirs.append(d)
            if self.scan_dirs:
                self._scan_all_dirs()

    def _save_config(self):
        config_file = Path.home() / ".ghosttrax" / "player.conf"
        lines = [f"scan_dir={d}" for d in self.scan_dirs]
        config_file.write_text("\n".join(lines) + "\n")

    def _scan_folder(self):
        folder = filedialog.askdirectory()
        if not folder:
            return
        path = Path(folder)
        if path not in self.scan_dirs:
            self.scan_dirs.append(path)
            self._save_config()
        self._scan_dir(path)

    def _scan_all_dirs(self):
        for d in self.scan_dirs:
            self._scan_dir(d)

    def _scan_dir(self, path: Path):
        self.status_var.set(f"Scanning {path}...")
        self.root.update()
        try:
            zips, pairs = scan_directory(path, self.library, move_to_processed=True)
            self.status_var.set(f"Added {zips} zips, zipped {pairs} pairs from {path}")
        except Exception as e:
            messagebox.showerror("Scan error", str(e))
            self.status_var.set(f"Scan failed: {e}")
        self._refresh_list()

    def _clean_missing(self):
        self.library.remove_missing()
        self._refresh_list()
        self.status_var.set("Removed missing entries")

    def _refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        query = self.search_var.get().strip()
        if query:
            songs = self.library.search(query)
        else:
            songs = self.library.all_songs()

        for song in songs:
            prefix_id = f"{song.prefix or ''}{song.song_id or ''}".strip()
            self.tree.insert(
                "",
                tk.END,
                iid=str(song.id),
                values=(song.id, prefix_id, song.artist, song.title, format_time(song.duration)),
            )

        self.status_var.set(f"Showing {len(songs)} songs")

    def _on_play(self, event=None):
        selected = self.tree.selection()
        if not selected:
            return
        song_id = int(selected[0])
        song = self.library.get_song(song_id)
        if not song:
            return

        zip_path = Path(song.path)
        if not zip_path.exists():
            messagebox.showerror("Missing file", f"Zip not found:\n{zip_path}")
            return

        try:
            pack = TrackPack.from_zip(zip_path)
        except Exception as e:
            messagebox.showerror("Open error", str(e))
            return

        self.status_var.set(f"Playing: {song.artist} - {song.title}")
        self.root.withdraw()  # hide library window while playing

        def on_close():
            self.root.deiconify()
            self.status_var.set("Ready")

        # Run pygame in a separate thread so tk stays responsive
        def play_thread():
            player = PlaybackWindow(pack, parent_close_callback=on_close)
            player.run()

        threading.Thread(target=play_thread, daemon=True).start()


def main():
    license_check.verify_license()
    if len(sys.argv) > 1:
        # Direct playback mode
        path = Path(sys.argv[1])
        if path.suffix.lower() == ".zip":
            pack = TrackPack.from_zip(path)
        else:
            print("Usage: player.py [zip]")
            sys.exit(1)
        player = PlaybackWindow(pack)
        player.run()
        return

    root = tk.Tk()
    app = LibraryBrowser(root)
    root.mainloop()


if __name__ == "__main__":
    main()
