"""Karaoke filename parser and output schema utilities.

Supports GhostTrax catalog codes (e.g. ``GT-001 - Artist - Title``),
Karaoke-Version / Sound Choice catalog codes (``KV11043315 - Artist - Title``),
legacy underscore downloads (``Artist_Title(MP3+CDG_Karaoke)_12345-01.zip``),
and plain ``Artist - Title`` filenames.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ParsedFilename:
    artist: str
    title: str
    raw_id: str
    manufacturer: str
    cleaned_name: str
    track_code: str = ""


DEFAULT_PREFIX = "KV"
DEFAULT_SCHEMA = "{prefix}{id} - {artist} - {title}"

# Matches both compact codes ("KV0001 - Artist - Title") and hyphenated
# GhostTrax / disc codes ("GT-001 - Artist - Title", "SC8123-01 - Artist - Title").
TARGET_PATTERN = re.compile(
    r"^(?P<prefix>[A-Za-z]{2,5})(?P<sep>-?)(?P<id>\d+(?:-\d+)?)\s+-\s+(?P<artist>.+?)\s+-\s+(?P<title>.+)$"
)

# Matches plain "Artist - Title" without a catalog prefix.
ARTIST_TITLE_PATTERN = re.compile(r"^(?P<artist>.+?)\s+-\s+(?P<title>.+)$")


def format_track_code(prefix: str, song_id: str) -> str:
    """Format a displayable catalog code from prefix and song_id."""
    p = (prefix or "").strip()
    s = (song_id or "").strip()
    if p and s:
        if p.upper() == "GT" and not s.startswith("-"):
            return f"{p}-{s}"
        return f"{p}{s}"
    return p or s


def parse_filename(filename: str, prefix: str = DEFAULT_PREFIX) -> ParsedFilename:
    """Parse a karaoke filename into structured metadata."""
    name = Path(filename).stem.strip()

    # 1. Standard catalog format: PREFIX[-]ID - Artist - Title
    m = TARGET_PATTERN.match(name)
    if m:
        mfg = m.group("prefix")
        sep = m.group("sep")
        raw_id = m.group("id")
        code = f"{mfg}{sep}{raw_id}"
        return ParsedFilename(
            artist=m.group("artist").strip(),
            title=m.group("title").strip(),
            raw_id=raw_id,
            manufacturer=mfg,
            cleaned_name=name,
            track_code=code,
        )

    # 2. Plain "Artist - Title" (no catalog code)
    m_plain = ARTIST_TITLE_PATTERN.match(name)
    if m_plain and "_" not in m_plain.group("artist"):
        artist = m_plain.group("artist").strip()
        title = m_plain.group("title").strip()
        # Strip trailing "(Karaoke)" / "(MP3+G)" tags from title if present
        clean_title = re.sub(r"\s*\((?:mp3\+?c?dg|karaoke)[^)]*\)\s*$", "", title, flags=re.IGNORECASE).strip()
        return ParsedFilename(
            artist=artist or "Unknown",
            title=clean_title or title or "Unknown",
            raw_id="",
            manufacturer="",
            cleaned_name=f"{artist} - {clean_title or title}",
            track_code="",
        )

    # 3. Legacy underscore Karaoke-Version format: Artist_Title(MP3+CDG_Karaoke)_12345-01
    id_match = re.search(r"_(\d+(?:-\d+)?)$", name)
    if not id_match:
        id_match = re.search(r"(\d+(?:-\d+)?)$", name)

    raw_id = id_match.group(1) if id_match else "0000"
    name_without_id = name[: id_match.start()] if id_match else name

    # Strip karaoke suffix like (MP3+CDG_Karaoke)
    name_without_id = re.sub(r"\(.*?\)", "", name_without_id).strip("_ ")

    parts = [p for p in name_without_id.split("_") if p]

    if len(parts) >= 3:
        artist = parts[0]
        title = " ".join(parts[1:])
    elif len(parts) == 2:
        artist = parts[0]
        title = parts[1]
    elif len(parts) == 1:
        artist = "Unknown"
        title = parts[0]
    else:
        artist = "Unknown"
        title = name_without_id or "Unknown"

    artist = _pretty(artist)
    title = _pretty(title)

    return ParsedFilename(
        artist=artist,
        title=title,
        raw_id=raw_id,
        manufacturer=prefix,
        cleaned_name=f"{prefix}{raw_id} - {artist} - {title}",
        track_code=f"{prefix}{raw_id}",
    )


def _pretty(name: str) -> str:
    """Convert 'Ella_Langley' into 'Ella Langley'."""
    name = name.replace("_", " ").replace("-", " ")
    name = re.sub(r"\s+", " ", name).strip()
    return name.title()


def already_in_target_schema(filename: str) -> bool:
    """Check if filename already matches the target naming schema."""
    stem = Path(filename).stem
    return bool(TARGET_PATTERN.match(stem))


def build_output_name(
    artist: str,
    title: str,
    prefix: str,
    song_id: str,
    schema: str = DEFAULT_SCHEMA,
) -> str:
    """Apply the user-defined schema to produce a filename stem."""
    result = schema
    result = result.replace("{prefix}", prefix)
    result = result.replace("{id}", song_id)
    result = result.replace("{artist}", artist)
    result = result.replace("{title}", title)
    return result
