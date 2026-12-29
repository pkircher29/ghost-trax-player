"""Karaoke TrackPack inspection, audio stem pairing, and metadata helpers.

Pure Python, zero GUI or FFmpeg dependencies. Supports:
  - GhostTrax packages: ``base.cdg``, ``base.mp3``, ``base(vocals).mp3``,
    optional ``base(harmony).mp3``, ``base.gtx``, ``base.txt``
  - Legacy GhostTrax packages: ``base_music.mp3``, ``base_vocals.mp3``
  - Standard MP3+CDG karaoke zips: ``song.cdg`` + ``song.mp3``
"""

from __future__ import annotations

import io
import json
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from mutagen.mp3 import MP3
except ImportError:  # pragma: no cover - optional fallback in minimal envs
    MP3 = None  # type: ignore[assignment]

from cdg_player_lib import PACKET_SIZE, PACKETS_PER_SECOND
from naming import parse_filename


def _is_vocal_reference(path: Path) -> bool:
    """Return True for MP3s meant as lead-vocal reference tracks, not backing tracks."""
    stem = path.stem.lower().replace(" ", "")
    return (
        stem.endswith("_vocals")
        or stem.endswith("(vocals)")
        or stem.endswith("-vocals")
        or stem.endswith("_vocal")
        or stem.endswith("(vocal)")
        or stem.endswith("-vocal")
        or stem.endswith("(lead)")
        or stem.endswith("_lead")
    )


def _is_harmony_reference(path: Path) -> bool:
    """Return True for MP3s meant as harmony/backing-vocal stems."""
    stem = path.stem.lower().replace(" ", "")
    return (
        stem.endswith("_harmony")
        or stem.endswith("(harmony)")
        or stem.endswith("-harmony")
        or stem.endswith("_backingvocals")
        or stem.endswith("(backingvocals)")
        or stem.endswith("_bgv")
        or stem.endswith("(bgv)")
    )


def _is_auxiliary_stem(path: Path) -> bool:
    return _is_vocal_reference(path) or _is_harmony_reference(path)


def _find_case_insensitive(paths: List[Path], name: str) -> Optional[Path]:
    wanted = name.lower()
    return next((p for p in paths if p.name.lower() == wanted), None)


def _choose_audio_stems(
    cdg: Path, mp3s: List[Path]
) -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
    """Choose (music, vocals, harmony) MP3 paths for a CDG file."""
    base = cdg.stem
    sorted_mp3s = sorted(mp3s, key=lambda p: p.name.lower())

    music = (
        _find_case_insensitive(sorted_mp3s, f"{base}.mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}_music.mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}(music).mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}(instrumental).mp3")
    )
    vocals = (
        _find_case_insensitive(sorted_mp3s, f"{base}(vocals).mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}_vocals.mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}-vocals.mp3")
    )
    harmony = (
        _find_case_insensitive(sorted_mp3s, f"{base}(harmony).mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}_harmony.mp3")
        or _find_case_insensitive(sorted_mp3s, f"{base}-harmony.mp3")
    )

    if vocals is None:
        vocals = next((p for p in sorted_mp3s if _is_vocal_reference(p)), None)
    if harmony is None:
        harmony = next((p for p in sorted_mp3s if _is_harmony_reference(p)), None)
    if music is None:
        music = next((p for p in sorted_mp3s if not _is_auxiliary_stem(p)), None)

    return music, vocals, harmony


def _choose_audio_pair(
    cdg: Path, mp3s: List[Path]
) -> Tuple[Optional[Path], Optional[Path]]:
    """Choose (music, vocals) MP3s for a CDG, supporting old and new GhostTrax naming.

    Current compatible package naming is:
      xxx.cdg
      xxx.mp3
      xxx(vocals).mp3

    Older GhostTrax packages used xxx_music.mp3 and xxx_vocals.mp3.
    The fallback deliberately excludes vocal-reference files from the music slot.
    """
    music, vocals, _ = _choose_audio_stems(cdg, mp3s)
    return music, vocals


def _choose_zip_entries(
    names: List[str],
) -> Dict[str, Optional[str]]:
    """Identify CDG, audio stems, GTX, and TXT entries inside a ZIP archive."""
    clean_names = [
        n for n in names
        if not n.endswith("/") and not Path(n).name.startswith("._") and "__MACOSX" not in n
    ]
    sorted_names = sorted(clean_names, key=lambda n: Path(n).name.lower())

    cdg_name = next((n for n in sorted_names if n.lower().endswith(".cdg")), None)
    mp3_names = [n for n in sorted_names if n.lower().endswith(".mp3")]
    gtx_name = next((n for n in sorted_names if n.lower().endswith(".gtx")), None)
    txt_name = next((n for n in sorted_names if n.lower().endswith(".txt")), None)

    music_name: Optional[str] = None
    vocals_name: Optional[str] = None
    harmony_name: Optional[str] = None

    if mp3_names:
        path_map = {Path(n): n for n in mp3_names}
        ref_cdg = Path(cdg_name) if cdg_name else Path(mp3_names[0]).with_suffix(".cdg")
        music_p, vocals_p, harmony_p = _choose_audio_stems(ref_cdg, list(path_map.keys()))
        music_name = path_map.get(music_p) if music_p else None
        vocals_name = path_map.get(vocals_p) if vocals_p else None
        harmony_name = path_map.get(harmony_p) if harmony_p else None

    return {
        "cdg": cdg_name,
        "music": music_name,
        "vocals": vocals_name,
        "harmony": harmony_name,
        "gtx": gtx_name,
        "txt": txt_name,
    }


def get_mp3_duration_from_bytes(data: bytes) -> float:
    """Measure MP3 duration in seconds using Mutagen (pure Python, no FFmpeg)."""
    if not data or MP3 is None:
        return 0.0
    try:
        audio = MP3(io.BytesIO(data))
        length = getattr(audio.info, "length", 0.0)
        return float(length) if length and length > 0 else 0.0
    except Exception:
        return 0.0


def get_audio_duration(path: Optional[Path]) -> float:
    """Measure MP3 duration in seconds from a file path."""
    if not path or not path.exists():
        return 0.0
    if MP3 is not None:
        try:
            audio = MP3(str(path))
            length = getattr(audio.info, "length", 0.0)
            if length and length > 0:
                return float(length)
        except Exception:
            pass
    return 0.0


def format_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds or 0.0))
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"


@dataclass
class ZipTrackInfo:
    path: Path
    artist: str
    title: str
    prefix: str
    song_id: str
    track_code: str
    duration: float
    has_cdg: bool
    has_music: bool
    has_vocals: bool
    has_harmony: bool
    has_gtx: bool
    has_lyrics: bool
    entries: Dict[str, Optional[str]] = field(default_factory=dict)


def inspect_karaoke_zip(zip_path: Path, compute_duration: bool = True) -> Optional[ZipTrackInfo]:
    """Inspect a karaoke ZIP without extracting files to disk."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            entries = _choose_zip_entries(zf.namelist())
            has_cdg = entries["cdg"] is not None
            has_music = entries["music"] is not None
            has_vocals = entries["vocals"] is not None
            has_harmony = entries["harmony"] is not None
            if not has_cdg or not (has_music or has_vocals):
                return None

            parsed = parse_filename(zip_path.name)
            artist = parsed.artist
            title = parsed.title
            prefix = parsed.manufacturer
            song_id = parsed.raw_id
            track_code = parsed.track_code
            duration = 0.0

            # Fast path: GhostTrax .gtx JSON carries exact metadata & duration
            if entries["gtx"]:
                try:
                    gtx_raw = json.loads(zf.read(entries["gtx"]).decode("utf-8", errors="replace"))
                    if isinstance(gtx_raw, dict):
                        if gtx_raw.get("artist"):
                            artist = str(gtx_raw["artist"]).strip()
                        if gtx_raw.get("title"):
                            title = str(gtx_raw["title"]).strip()
                        if gtx_raw.get("prefix"):
                            prefix = str(gtx_raw["prefix"]).strip()
                        if gtx_raw.get("track_id"):
                            song_id = str(gtx_raw["track_id"]).strip()
                        if gtx_raw.get("track_code"):
                            track_code = str(gtx_raw["track_code"]).strip()
                        if gtx_raw.get("duration"):
                            duration = float(gtx_raw["duration"])
                except Exception:
                    pass

            if compute_duration and duration <= 0.0:
                audio_entry = entries["music"] or entries["vocals"]
                if audio_entry:
                    try:
                        # Reading the MP3 bytes in memory is fast (~1-2ms) and handles VBR/Xing tags
                        duration = get_mp3_duration_from_bytes(zf.read(audio_entry))
                    except Exception:
                        duration = 0.0
                if duration <= 0.0 and entries["cdg"]:
                    try:
                        cdg_info = zf.getinfo(entries["cdg"])
                        duration = (cdg_info.file_size // PACKET_SIZE) / PACKETS_PER_SECOND
                    except Exception:
                        duration = 0.0

            return ZipTrackInfo(
                path=zip_path.resolve(),
                artist=artist,
                title=title,
                prefix=prefix,
                song_id=song_id,
                track_code=track_code,
                duration=round(duration, 3),
                has_cdg=has_cdg,
                has_music=has_music,
                has_vocals=has_vocals,
                has_harmony=has_harmony,
                has_gtx=entries["gtx"] is not None,
                has_lyrics=entries["txt"] is not None or entries["gtx"] is not None,
                entries=entries,
            )
    except Exception:
        return None


def _normalize_word(word: str) -> str:
    return re.sub(r"[^a-z0-9']+", "", word.lower())


def build_synced_lyrics(gtx_data: Optional[Dict[str, Any]], plain_text: Optional[str]) -> Dict[str, Any]:
    """Assemble structured synced lyric lines from .gtx word timings + .txt line breaks."""
    clean_plain = (plain_text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    words: List[Dict[str, Any]] = []
    look_settings: Dict[str, Any] = {}
    duet_mode = False

    if isinstance(gtx_data, dict):
        duet_mode = bool(gtx_data.get("duet_mode", False))
        if isinstance(gtx_data.get("look_settings"), dict):
            look_settings = gtx_data["look_settings"]
        raw_words = gtx_data.get("words") or []
        for w in raw_words:
            if not isinstance(w, dict) or not str(w.get("text", "")).strip():
                continue
            words.append(
                {
                    "text": str(w["text"]).strip(),
                    "start": round(float(w.get("start", 0.0)), 3),
                    "end": round(float(w.get("end", w.get("start", 0.0))), 3),
                    "singer": w.get("singer"),
                }
            )

    lines: List[Dict[str, Any]] = []
    if words:
        if clean_plain:
            # Align .gtx timed words onto the exact line structure from .txt
            raw_lines = [ln.strip() for ln in clean_plain.split("\n") if ln.strip()]
            word_idx = 0
            total_words = len(words)
            for ln in raw_lines:
                tokens = [t for t in ln.split() if t]
                if not tokens:
                    continue
                line_words: List[Dict[str, Any]] = []
                for tok in tokens:
                    if word_idx >= total_words:
                        break
                    # Try matching within a small lookahead window in case of punctuation/splits
                    target_norm = _normalize_word(tok)
                    matched_at = None
                    for offset in range(min(4, total_words - word_idx)):
                        cand_norm = _normalize_word(words[word_idx + offset]["text"])
                        if cand_norm == target_norm or not target_norm:
                            matched_at = word_idx + offset
                            break
                    if matched_at is not None:
                        while word_idx <= matched_at:
                            line_words.append(words[word_idx])
                            word_idx += 1
                    else:
                        line_words.append(words[word_idx])
                        word_idx += 1
                if line_words:
                    lines.append(
                        {
                            "text": " ".join(w["text"] for w in line_words),
                            "start": line_words[0]["start"],
                            "end": line_words[-1]["end"],
                            "words": line_words,
                        }
                    )
            # Append any remaining trailing words as final line(s)
            if word_idx < total_words:
                rem = words[word_idx:]
                lines.append(
                    {
                        "text": " ".join(w["text"] for w in rem),
                        "start": rem[0]["start"],
                        "end": rem[-1]["end"],
                        "words": rem,
                    }
                )
        else:
            # No .txt file: group words into natural lyric phrases by pause gap or word count
            buf: List[Dict[str, Any]] = []
            for w in words:
                if buf:
                    gap = w["start"] - buf[-1]["end"]
                    if gap >= 0.65 or len(buf) >= 8:
                        lines.append(
                            {
                                "text": " ".join(x["text"] for x in buf),
                                "start": buf[0]["start"],
                                "end": buf[-1]["end"],
                                "words": buf,
                            }
                        )
                        buf = []
                buf.append(w)
            if buf:
                lines.append(
                    {
                        "text": " ".join(x["text"] for x in buf),
                        "start": buf[0]["start"],
                        "end": buf[-1]["end"],
                        "words": buf,
                    }
                )
    elif clean_plain:
        for ln in clean_plain.split("\n"):
            stripped = ln.strip()
            if stripped:
                lines.append({"text": stripped, "start": None, "end": None, "words": []})

    return {
        "has_gtx": bool(words),
        "duet_mode": duet_mode,
        "look_settings": look_settings,
        "lines": lines,
        "plain_text": clean_plain,
    }


class TrackPack:
    """Container for extracted GhostTrax zip or explicit CDG+MP3 pair."""

    def __init__(
        self,
        cdg: Path,
        music: Optional[Path],
        vocals: Optional[Path],
        temp_dir: Optional[Path] = None,
        harmony: Optional[Path] = None,
        gtx: Optional[Path] = None,
        lyrics_txt: Optional[Path] = None,
    ):
        self.cdg = cdg
        self.music = music
        self.vocals = vocals
        self.harmony = harmony
        self.gtx = gtx
        self.lyrics_txt = lyrics_txt
        self.temp_dir = temp_dir
        self.current_audio = "music"  # legacy attribute kept for compatibility

    @classmethod
    def from_zip(cls, zip_path: Path) -> "TrackPack":
        temp = Path(tempfile.mkdtemp(prefix="ghosttrax_player_"))
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(temp)

            cdg = next(
                (f for f in sorted(temp.rglob("*.cdg"), key=lambda p: p.name.lower())),
                None,
            )
            if not cdg:
                raise ValueError("No .cdg file found in zip")

            mp3s = list(temp.rglob("*.mp3"))
            music, vocals, harmony = _choose_audio_stems(cdg, mp3s)
            if not music and not vocals:
                raise ValueError("No .mp3 audio file found in zip")

            gtx = next(
                (f for f in sorted(temp.rglob("*.gtx"), key=lambda p: p.name.lower())),
                None,
            )
            lyrics_txt = next(
                (f for f in sorted(temp.rglob("*.txt"), key=lambda p: p.name.lower())),
                None,
            )
            return cls(cdg, music, vocals, temp, harmony=harmony, gtx=gtx, lyrics_txt=lyrics_txt)
        except Exception:
            shutil.rmtree(temp, ignore_errors=True)
            raise

    def active_audio_path(self) -> Optional[Path]:
        """Return the dominant audio path for duration detection."""
        return self.music or self.vocals

    def toggle_audio(self) -> str:
        """Legacy no-op; mixer faders control channels independently."""
        return "music"

    def cleanup(self) -> None:
        """Delete temporary extracted directory if this pack owns one."""
        if self.temp_dir and Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            self.temp_dir = None

    def __enter__(self) -> "TrackPack":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.cleanup()

    def __del__(self) -> None:
        try:
            self.cleanup()
        except Exception:
            pass
