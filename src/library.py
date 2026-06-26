"""GhostTrax library database.

Scans directories for karaoke zip/CDG+MP3 pairs, imports them into an SQLite
database, and creates zip files for loose CDG+MP3 pairs.
"""

import os
import re
import zipfile
import shutil
import sqlite3
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional, Tuple

from naming import parse_filename


DB_DIR = Path.home() / ".ghosttrax"
DB_PATH = DB_DIR / "library.db"


@dataclass
class Song:
    id: int
    path: str
    prefix: str
    song_id: str
    artist: str
    title: str
    duration: float
    has_vocals: bool
    added_at: Optional[str] = None


class Library:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        DB_DIR.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS songs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE NOT NULL,
                    prefix TEXT,
                    song_id TEXT,
                    artist TEXT,
                    title TEXT,
                    duration REAL DEFAULT 0,
                    has_vocals INTEGER DEFAULT 0,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_search ON songs(prefix, song_id, artist, title)"
            )
            conn.commit()

    def add_song(self, zip_path: Path, duration: float = 0.0, has_vocals: bool = False):
        """Add or update a zip file in the library."""
        parsed = parse_filename(zip_path.stem)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO songs (path, prefix, song_id, artist, title, duration, has_vocals)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    prefix=excluded.prefix,
                    song_id=excluded.song_id,
                    artist=excluded.artist,
                    title=excluded.title,
                    duration=excluded.duration,
                    has_vocals=excluded.has_vocals
                """,
                (
                    str(zip_path.resolve()),
                    parsed.manufacturer,
                    parsed.raw_id,
                    parsed.artist,
                    parsed.title,
                    duration,
                    1 if has_vocals else 0,
                ),
            )
            conn.commit()

    def search(self, query: str, limit: int = 200) -> List[Song]:
        q = f"%{query}%"
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT * FROM songs
                WHERE manufacturer || raw_id LIKE ?
                   OR artist LIKE ?
                   OR title LIKE ?
                   OR manufacturer || raw_id || ' ' || artist || ' ' || title LIKE ?
                ORDER BY artist, title
                LIMIT ?
                """,
                (q, q, q, f"%{query}%", limit),
            ).fetchall()
            return [Song(**dict(row)) for row in rows]

    def all_songs(self, limit: int = 1000) -> List[Song]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM songs ORDER BY artist, title LIMIT ?", (limit,)
            ).fetchall()
            return [Song(**dict(row)) for row in rows]

    def get_song(self, song_id: int) -> Optional[Song]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
            return Song(**dict(row)) if row else None

    def remove_missing(self):
        """Remove songs whose zip files no longer exist."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT id, path FROM songs").fetchall()
            for song_id, path in rows:
                if not Path(path).exists():
                    conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
            conn.commit()


def is_valid_karaoke_zip(zip_path: Path) -> bool:
    """Check if zip contains at least .cdg and one .mp3."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            has_cdg = any(n.lower().endswith(".cdg") for n in names)
            has_mp3 = any(n.lower().endswith(".mp3") for n in names)
            return has_cdg and has_mp3
    except Exception:
        return False


def find_audios_for_cdg(cdg_path: Path) -> List[Path]:
    """Find all matching MP3s for a CDG file (e.g. music and/or vocals)."""
    base = cdg_path.stem
    parent = cdg_path.parent
    candidates = [
        parent / f"{base}.mp3",
        parent / f"{base}(vocals).mp3",
        parent / f"{base}_music.mp3",
        parent / f"{base}_vocals.mp3",
    ]
    return [c for c in candidates if c.exists()]


def zip_cdg_pair(cdg_path: Path, mp3_paths: List[Path], processed_dir: Path) -> Path:
    """Create a zip from a CDG + multiple MP3s pair and move originals to processed dir."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    base = cdg_path.stem
    zip_path = processed_dir / f"{base}.zip"

    # Avoid overwriting existing zips
    counter = 1
    while zip_path.exists():
        zip_path = processed_dir / f"{base}_{counter}.zip"
        counter += 1

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(cdg_path, cdg_path.name)
        for p in mp3_paths:
            zf.write(p, p.name)

    # Move originals into processed subfolder
    shutil.move(str(cdg_path), str(processed_dir / cdg_path.name))
    for p in mp3_paths:
        shutil.move(str(p), str(processed_dir / p.name))

    return zip_path


def _is_under_processed(path: Path) -> bool:
    """Return True if path is inside any 'processed' directory we created."""
    for part in path.parts:
        if part.lower() == "processed":
            return True
    return False


def scan_directory(root: Path, library: Library, move_to_processed: bool = True) -> Tuple[int, int]:
    """Scan root recursively. Returns (zips_added, pairs_zipped)."""
    zips_added = 0
    pairs_zipped = 0

    # First pass: existing karaoke zips (skip our own processed/ tree)
    for zip_path in root.rglob("*.zip"):
        if _is_under_processed(zip_path):
            continue
        if is_valid_karaoke_zip(zip_path):
            library.add_song(zip_path)
            zips_added += 1

    # Second pass: loose CDG + MP3 pairs (skip our own processed/ tree)
    for cdg_path in root.rglob("*.cdg"):
        if _is_under_processed(cdg_path):
            continue
        mp3_paths = find_audios_for_cdg(cdg_path)
        if not mp3_paths:
            continue

        if move_to_processed:
            processed_dir = cdg_path.parent / "processed"
            try:
                zip_path = zip_cdg_pair(cdg_path, mp3_paths, processed_dir)
                library.add_song(zip_path)
                pairs_zipped += 1
            except Exception as e:
                print(f"Failed to zip {cdg_path}: {e}")
        else:
            # Add as a virtual pair? For now, only support zipped entries.
            pass

    return zips_added, pairs_zipped
