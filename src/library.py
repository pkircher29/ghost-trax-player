"""GhostTrax library database and configuration manager.

Scans directories for karaoke zip/CDG+MP3 pairs, indexes metadata (including
duration, stems, and GhostTrax .gtx data) into an SQLite database, and creates
zip files for loose CDG+MP3 pairs.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from naming import format_track_code, parse_filename
from trackpack import inspect_karaoke_zip


DB_DIR = Path.home() / ".ghosttrax"
DB_PATH = DB_DIR / "library.db"
CONFIG_PATH = DB_DIR / "player.conf"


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
    has_harmony: bool = False
    has_gtx: bool = False
    has_lyrics: bool = False
    favorite: bool = False
    play_count: int = 0
    last_played: Optional[str] = None
    zip_mtime: float = 0.0

    @property
    def track_code(self) -> str:
        return format_track_code(self.prefix, self.song_id)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["has_vocals"] = bool(self.has_vocals)
        d["has_harmony"] = bool(self.has_harmony)
        d["has_gtx"] = bool(self.has_gtx)
        d["has_lyrics"] = bool(self.has_lyrics)
        d["favorite"] = bool(self.favorite)
        d["track_code"] = self.track_code
        return d


def _row_to_song(row: sqlite3.Row) -> Song:
    keys = row.keys()
    return Song(
        id=int(row["id"]),
        path=str(row["path"]),
        prefix=str(row["prefix"] or ""),
        song_id=str(row["song_id"] or ""),
        artist=str(row["artist"] or "Unknown"),
        title=str(row["title"] or "Unknown"),
        duration=float(row["duration"] or 0.0),
        has_vocals=bool(row["has_vocals"]),
        added_at=row["added_at"],
        has_harmony=bool(row["has_harmony"]) if "has_harmony" in keys else False,
        has_gtx=bool(row["has_gtx"]) if "has_gtx" in keys else False,
        has_lyrics=bool(row["has_lyrics"]) if "has_lyrics" in keys else False,
        favorite=bool(row["favorite"]) if "favorite" in keys else False,
        play_count=int(row["play_count"] or 0) if "play_count" in keys else 0,
        last_played=row["last_played"] if "last_played" in keys else None,
        zip_mtime=float(row["zip_mtime"] or 0.0) if "zip_mtime" in keys else 0.0,
    )


class Library:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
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
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    has_harmony INTEGER DEFAULT 0,
                    has_gtx INTEGER DEFAULT 0,
                    has_lyrics INTEGER DEFAULT 0,
                    favorite INTEGER DEFAULT 0,
                    play_count INTEGER DEFAULT 0,
                    last_played TIMESTAMP,
                    zip_mtime REAL DEFAULT 0
                )
                """
            )
            # Migrate legacy databases created by older GhostTraxPlayer builds
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(songs)").fetchall()
            }
            migrations = [
                ("has_harmony", "INTEGER DEFAULT 0"),
                ("has_gtx", "INTEGER DEFAULT 0"),
                ("has_lyrics", "INTEGER DEFAULT 0"),
                ("favorite", "INTEGER DEFAULT 0"),
                ("play_count", "INTEGER DEFAULT 0"),
                ("last_played", "TIMESTAMP"),
                ("zip_mtime", "REAL DEFAULT 0"),
            ]
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE songs ADD COLUMN {col_name} {col_def}")

            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_search ON songs(prefix, song_id, artist, title)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_favorite ON songs(favorite)"
            )
            conn.commit()

    def add_song(
        self,
        zip_path: Path,
        duration: Optional[float] = None,
        has_vocals: Optional[bool] = None,
        has_harmony: Optional[bool] = None,
        has_gtx: Optional[bool] = None,
        has_lyrics: Optional[bool] = None,
    ) -> Optional[Song]:
        """Add or update a karaoke zip file in the library."""
        resolved = Path(zip_path).resolve()
        try:
            zip_mtime = resolved.stat().st_mtime
        except OSError:
            zip_mtime = 0.0

        info = None
        if duration is None or has_vocals is None or has_harmony is None or has_gtx is None:
            info = inspect_karaoke_zip(resolved, compute_duration=(duration is None))

        parsed = parse_filename(resolved.name)
        prefix = info.prefix if info else parsed.manufacturer
        song_id = info.song_id if info else parsed.raw_id
        artist = info.artist if info else parsed.artist
        title = info.title if info else parsed.title
        final_duration = float(duration) if duration is not None else (info.duration if info else 0.0)
        final_vocals = bool(has_vocals) if has_vocals is not None else (info.has_vocals if info else False)
        final_harmony = bool(has_harmony) if has_harmony is not None else (info.has_harmony if info else False)
        final_gtx = bool(has_gtx) if has_gtx is not None else (info.has_gtx if info else False)
        final_lyrics = bool(has_lyrics) if has_lyrics is not None else (info.has_lyrics if info else False)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO songs (
                    path, prefix, song_id, artist, title,
                    duration, has_vocals, has_harmony, has_gtx, has_lyrics, zip_mtime
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    prefix=excluded.prefix,
                    song_id=excluded.song_id,
                    artist=excluded.artist,
                    title=excluded.title,
                    duration=CASE WHEN excluded.duration > 0 THEN excluded.duration ELSE songs.duration END,
                    has_vocals=excluded.has_vocals,
                    has_harmony=excluded.has_harmony,
                    has_gtx=excluded.has_gtx,
                    has_lyrics=excluded.has_lyrics,
                    zip_mtime=excluded.zip_mtime
                """,
                (
                    str(resolved),
                    prefix,
                    song_id,
                    artist,
                    title,
                    final_duration,
                    1 if final_vocals else 0,
                    1 if final_harmony else 0,
                    1 if final_gtx else 0,
                    1 if final_lyrics else 0,
                    zip_mtime,
                ),
            )
            row = conn.execute(
                "SELECT * FROM songs WHERE path = ?", (str(resolved),)
            ).fetchone()
            conn.commit()
            return _row_to_song(row) if row else None

    def _order_clause(self, sort: str) -> str:
        mapping = {
            "artist": "LOWER(COALESCE(artist, '')), LOWER(COALESCE(title, ''))",
            "title": "LOWER(COALESCE(title, '')), LOWER(COALESCE(artist, ''))",
            "code": "LOWER(COALESCE(prefix, '')), COALESCE(song_id, ''), LOWER(COALESCE(title, ''))",
            "recent": "COALESCE(last_played, '') DESC, id DESC",
            "added": "added_at DESC, id DESC",
            "plays": "play_count DESC, LOWER(COALESCE(title, ''))",
            "duration": "duration DESC, LOWER(COALESCE(title, ''))",
        }
        return mapping.get(sort, mapping["artist"])

    def query_songs(
        self,
        query: str = "",
        limit: int = 2000,
        sort: str = "artist",
        favorites_only: bool = False,
        vocals_only: bool = False,
        recent_only: bool = False,
    ) -> List[Song]:
        clauses: List[str] = []
        params: List[Any] = []

        q_clean = (query or "").strip()
        if q_clean:
            like = f"%{q_clean}%"
            clauses.append(
                """(
                    COALESCE(prefix, '') || COALESCE(song_id, '') LIKE ?
                    OR COALESCE(prefix, '') || '-' || COALESCE(song_id, '') LIKE ?
                    OR COALESCE(artist, '') LIKE ?
                    OR COALESCE(title, '') LIKE ?
                    OR COALESCE(prefix, '') || COALESCE(song_id, '') || ' ' || COALESCE(artist, '') || ' ' || COALESCE(title, '') LIKE ?
                    OR COALESCE(prefix, '') || '-' || COALESCE(song_id, '') || ' ' || COALESCE(artist, '') || ' ' || COALESCE(title, '') LIKE ?
                )"""
            )
            params.extend([like, like, like, like, like, like])

        if favorites_only:
            clauses.append("favorite = 1")
        if vocals_only:
            clauses.append("has_vocals = 1")
        if recent_only:
            clauses.append("last_played IS NOT NULL")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order_sql = self._order_clause("recent" if recent_only else sort)
        params.append(int(limit))

        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM songs {where_sql} ORDER BY {order_sql} LIMIT ?",
                params,
            ).fetchall()
            return [_row_to_song(r) for r in rows]

    def search(self, query: str, limit: int = 200) -> List[Song]:
        """Search songs by catalog code, artist, or title."""
        return self.query_songs(query=query, limit=limit)

    def all_songs(self, limit: int = 2000) -> List[Song]:
        return self.query_songs(limit=limit)

    def get_song(self, song_id: int) -> Optional[Song]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (int(song_id),)).fetchone()
            return _row_to_song(row) if row else None

    def get_existing_mtimes(self) -> Dict[str, Tuple[float, float]]:
        """Return map of path -> (zip_mtime, duration) for incremental scanning."""
        with self._connect() as conn:
            rows = conn.execute("SELECT path, zip_mtime, duration FROM songs").fetchall()
            return {
                str(r["path"]): (float(r["zip_mtime"] or 0.0), float(r["duration"] or 0.0))
                for r in rows
            }

    def toggle_favorite(self, song_id: int) -> Optional[Song]:
        with self._connect() as conn:
            conn.execute(
                "UPDATE songs SET favorite = CASE WHEN favorite = 1 THEN 0 ELSE 1 END WHERE id = ?",
                (int(song_id),),
            )
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (int(song_id),)).fetchone()
            conn.commit()
            return _row_to_song(row) if row else None

    def record_play(self, song_id: int) -> Optional[Song]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE songs SET play_count = COALESCE(play_count, 0) + 1, last_played = ? WHERE id = ?",
                (now, int(song_id)),
            )
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (int(song_id),)).fetchone()
            conn.commit()
            return _row_to_song(row) if row else None

    def remove_missing(self) -> int:
        """Remove songs whose zip files no longer exist. Returns count removed."""
        removed = 0
        with self._connect() as conn:
            rows = conn.execute("SELECT id, path FROM songs").fetchall()
            for row in rows:
                if not Path(row["path"]).exists():
                    conn.execute("DELETE FROM songs WHERE id = ?", (row["id"],))
                    removed += 1
            conn.commit()
        return removed

    def backfill_metadata(self, limit: int = 200) -> int:
        """Populate duration & stem flags for legacy rows with duration=0 or missing mtime."""
        updated = 0
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, path FROM songs
                WHERE duration <= 0 OR zip_mtime = 0 OR zip_mtime IS NULL
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        for row in rows:
            p = Path(row["path"])
            if p.exists():
                if self.add_song(p) is not None:
                    updated += 1
        return updated

    def stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN has_vocals = 1 THEN 1 ELSE 0 END) AS with_vocals,
                    SUM(CASE WHEN has_harmony = 1 THEN 1 ELSE 0 END) AS with_harmony,
                    SUM(CASE WHEN has_gtx = 1 THEN 1 ELSE 0 END) AS with_gtx,
                    SUM(CASE WHEN favorite = 1 THEN 1 ELSE 0 END) AS favorites,
                    COALESCE(SUM(duration), 0) AS total_duration
                FROM songs
                """
            ).fetchone()
            return {
                "total": int(row["total"] or 0),
                "with_vocals": int(row["with_vocals"] or 0),
                "with_harmony": int(row["with_harmony"] or 0),
                "with_gtx": int(row["with_gtx"] or 0),
                "favorites": int(row["favorites"] or 0),
                "total_duration": round(float(row["total_duration"] or 0.0), 1),
            }


class LibraryConfig:
    """Reads and writes ~/.ghosttrax/player.conf while preserving legacy scan_dir= lines."""

    DEFAULT_SETTINGS: Dict[str, Any] = {
        "auto_zip": True,
        "stage_filter": "smooth",        # smooth | crisp
        "stage_mode": "cdg",             # cdg | hd
        "ambient_glow": True,
        "default_preset": "karaoke",     # karaoke | guide | full | vocals
        "sync_offset_ms": 0,
        "autoplay_queue": True,
    }

    def __init__(self, config_path: Path = CONFIG_PATH):
        self.config_path = Path(config_path)
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.scan_dirs: List[Path] = []
        self.settings: Dict[str, Any] = dict(self.DEFAULT_SETTINGS)
        self.load()

    def load(self) -> None:
        self.scan_dirs = []
        self.settings = dict(self.DEFAULT_SETTINGS)
        if not self.config_path.exists():
            return
        seen: set[str] = set()
        for raw in self.config_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if key == "scan_dir" and val:
                norm = str(Path(val))
                if norm.lower() not in seen:
                    seen.add(norm.lower())
                    self.scan_dirs.append(Path(val))
            elif key == "settings_json" and val:
                try:
                    loaded = json.loads(val)
                    if isinstance(loaded, dict):
                        for k, v in loaded.items():
                            if k in self.DEFAULT_SETTINGS:
                                self.settings[k] = v
                except Exception:
                    pass

    def save(self) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"scan_dir={d}" for d in self.scan_dirs]
        lines.append(f"settings_json={json.dumps(self.settings, separators=(',', ':'))}")
        self.config_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def add_folder(self, folder: Path) -> bool:
        resolved = Path(folder).resolve()
        for existing in self.scan_dirs:
            try:
                if existing.resolve() == resolved:
                    return False
            except OSError:
                if str(existing).lower() == str(resolved).lower():
                    return False
        self.scan_dirs.append(resolved)
        self.save()
        return True

    def remove_folder(self, folder: Path) -> bool:
        target = str(Path(folder)).lower()
        try:
            target_resolved = str(Path(folder).resolve()).lower()
        except OSError:
            target_resolved = target
        before = len(self.scan_dirs)
        kept = []
        for d in self.scan_dirs:
            try:
                d_res = str(d.resolve()).lower()
            except OSError:
                d_res = str(d).lower()
            if str(d).lower() != target and d_res != target_resolved:
                kept.append(d)
        self.scan_dirs = kept
        if len(kept) != before:
            self.save()
            return True
        return False

    def update_settings(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        for k, v in patch.items():
            if k in self.DEFAULT_SETTINGS:
                self.settings[k] = v
        self.save()
        return dict(self.settings)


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
    """Find all matching MP3s (and optional .gtx/.txt) for a loose CDG file."""
    base = cdg_path.stem
    parent = cdg_path.parent
    candidates = [
        parent / f"{base}.mp3",
        parent / f"{base}(vocals).mp3",
        parent / f"{base}(harmony).mp3",
        parent / f"{base}_music.mp3",
        parent / f"{base}_vocals.mp3",
        parent / f"{base}_harmony.mp3",
        parent / f"{base}.gtx",
        parent / f"{base}.txt",
    ]
    return [c for c in candidates if c.exists()]


def zip_cdg_pair(cdg_path: Path, mp3_paths: List[Path], processed_dir: Path) -> Path:
    """Create a zip from a CDG + audio files and move originals to processed dir."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    base = cdg_path.stem
    zip_path = processed_dir / f"{base}.zip"

    counter = 1
    while zip_path.exists():
        zip_path = processed_dir / f"{base}_{counter}.zip"
        counter += 1

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(cdg_path, cdg_path.name)
        for p in mp3_paths:
            zf.write(p, p.name)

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


def scan_directory(
    root: Path,
    library: Library,
    move_to_processed: bool = True,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Tuple[int, int]:
    """Scan root recursively. Returns (zips_added, pairs_zipped)."""
    root = Path(root)
    if not root.exists():
        return 0, 0

    existing = library.get_existing_mtimes()
    zips_added = 0
    pairs_zipped = 0

    zip_files = [p for p in root.rglob("*.zip") if not _is_under_processed(p)]
    cdg_files = [p for p in root.rglob("*.cdg") if not _is_under_processed(p)]
    total = len(zip_files) + len(cdg_files)
    processed_count = 0

    for zip_path in zip_files:
        processed_count += 1
        if progress_callback:
            progress_callback(processed_count, total, zip_path.name)
        resolved_str = str(zip_path.resolve())
        try:
            mtime = zip_path.stat().st_mtime
        except OSError:
            continue

        prev = existing.get(resolved_str)
        if prev is not None and abs(prev[0] - mtime) < 0.01 and prev[1] > 0:
            zips_added += 1
            continue

        if is_valid_karaoke_zip(zip_path):
            library.add_song(zip_path)
            zips_added += 1

    for cdg_path in cdg_files:
        processed_count += 1
        if progress_callback:
            progress_callback(processed_count, total, cdg_path.name)
        companion_paths = find_audios_for_cdg(cdg_path)
        has_mp3 = any(p.suffix.lower() == ".mp3" for p in companion_paths)
        if not has_mp3:
            continue

        if move_to_processed:
            processed_dir = cdg_path.parent / "processed"
            try:
                zip_path = zip_cdg_pair(cdg_path, companion_paths, processed_dir)
                library.add_song(zip_path)
                pairs_zipped += 1
            except Exception as e:
                print(f"Failed to zip {cdg_path}: {e}")

    return zips_added, pairs_zipped
