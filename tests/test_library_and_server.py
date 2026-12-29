"""Comprehensive backend tests for naming, CDG LRU cache, library DB, and HTTP API."""

from __future__ import annotations

import json
import tempfile
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from cdg_player_lib import CDGPlayer, PACKET_SIZE
from library import Library, LibraryConfig, scan_directory
from naming import already_in_target_schema, parse_filename
from server import GhostTraxBackend, start_server
from trackpack import build_synced_lyrics, inspect_karaoke_zip


def _make_minimal_cdg_bytes(num_packets: int = 300) -> bytes:
    """Create a valid minimal CDG stream (memory preset + border preset + tiles)."""
    packets = bytearray()
    for i in range(num_packets):
        pkt = bytearray(PACKET_SIZE)
        if i == 0:
            pkt[0] = 0x09  # CDG command
            pkt[1] = 1     # Memory preset
            pkt[4] = 0     # color 0
        elif i == 1:
            pkt[0] = 0x09
            pkt[1] = 2     # Border preset
            pkt[4] = 0
        elif i == 2:
            pkt[0] = 0x09
            pkt[1] = 6     # Tile normal
            pkt[4] = 0     # color0
            pkt[5] = 1     # color1
            pkt[6] = 4     # row
            pkt[7] = 10    # col
            for r in range(12):
                pkt[8 + r] = 0x3F
        packets.extend(pkt)
    return bytes(packets)


def _make_fake_karaoke_zip(
    path: Path,
    base: str,
    with_vocals: bool = True,
    with_harmony: bool = False,
    with_gtx: bool = True,
    duration: float = 185.5,
) -> Path:
    cdg_bytes = _make_minimal_cdg_bytes(600)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(f"{base}.cdg", cdg_bytes)
        zf.writestr(f"{base}.mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 4096)
        if with_vocals:
            zf.writestr(f"{base}(vocals).mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x01" * 2048)
        if with_harmony:
            zf.writestr(f"{base}(harmony).mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x02" * 2048)
        if with_gtx:
            gtx = {
                "format": "ghost-trax-gtx",
                "version": "1.0",
                "prefix": "GT",
                "track_id": "001",
                "track_code": "GT-001",
                "artist": "Paul Kircher",
                "title": "Going Through The Motions",
                "duration": duration,
                "duet_mode": False,
                "words": [
                    {"text": "Hello", "start": 10.0, "end": 10.5},
                    {"text": "world", "start": 10.5, "end": 11.2},
                    {"text": "second", "start": 13.0, "end": 13.4},
                    {"text": "line", "start": 13.4, "end": 14.0},
                ],
            }
            zf.writestr(f"{base}.gtx", json.dumps(gtx))
            zf.writestr(f"{base}.txt", "Hello world\nsecond line\n")
    return path


class NamingTests(unittest.TestCase):
    def test_hyphenated_ghosttrax_code(self):
        parsed = parse_filename("GT-001 - Paul Kircher - Going Through The Motions.zip")
        self.assertEqual(parsed.manufacturer, "GT")
        self.assertEqual(parsed.raw_id, "001")
        self.assertEqual(parsed.track_code, "GT-001")
        self.assertEqual(parsed.artist, "Paul Kircher")
        self.assertEqual(parsed.title, "Going Through The Motions")
        self.assertTrue(already_in_target_schema("GT-001 - Paul Kircher - Going Through The Motions.zip"))

    def test_kv_code_and_plain_artist_title(self):
        kv = parse_filename("KV11043315 - Queen - Bohemian Rhapsody.zip")
        self.assertEqual(kv.manufacturer, "KV")
        self.assertEqual(kv.raw_id, "11043315")
        self.assertEqual(kv.artist, "Queen")
        self.assertEqual(kv.title, "Bohemian Rhapsody")

        plain = parse_filename("Fleetwood Mac - Dreams (Karaoke).zip")
        self.assertEqual(plain.artist, "Fleetwood Mac")
        self.assertEqual(plain.title, "Dreams")


class CdgLruCacheTests(unittest.TestCase):
    def test_frame_cache_is_bounded(self):
        player = CDGPlayer(_make_minimal_cdg_bytes(50), max_cache_frames=8)
        for idx in range(25):
            frame = player.render_frame(idx)
            self.assertEqual(len(frame.pixels), 300 * 216 * 3)
        self.assertLessEqual(len(player.frame_cache), 8)


class LibraryAndServerTests(unittest.TestCase):
    def test_search_duration_stems_favorites_and_http_ranges(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            lib_dir = tmp / "karaoke"
            lib_dir.mkdir()
            zip1 = _make_fake_karaoke_zip(
                lib_dir / "GT-001 - Paul Kircher - Going Through The Motions.zip",
                "GT-001 - Paul Kircher - Going Through The Motions",
                with_vocals=True,
                with_harmony=True,
                with_gtx=True,
                duration=242.17,
            )
            zip2 = _make_fake_karaoke_zip(
                lib_dir / "KV0042 - Queen - Don't Stop Me Now.zip",
                "KV0042 - Queen - Don't Stop Me Now",
                with_vocals=False,
                with_harmony=False,
                with_gtx=False,
                duration=0.0,
            )

            info1 = inspect_karaoke_zip(zip1)
            self.assertIsNotNone(info1)
            assert info1 is not None
            self.assertTrue(info1.has_vocals)
            self.assertTrue(info1.has_harmony)
            self.assertTrue(info1.has_gtx)
            self.assertAlmostEqual(info1.duration, 242.17, places=1)

            db_path = tmp / "library.db"
            cfg_path = tmp / "player.conf"
            library = Library(db_path)
            config = LibraryConfig(cfg_path)
            zips_added, _ = scan_directory(lib_dir, library, move_to_processed=False)
            self.assertEqual(zips_added, 2)

            # Verify previously broken search SQL now works across code, artist, and title
            hits_code = library.search("GT-001")
            self.assertEqual(len(hits_code), 1)
            self.assertEqual(hits_code[0].artist, "Paul Kircher")
            self.assertTrue(hits_code[0].has_vocals)
            self.assertTrue(hits_code[0].has_harmony)

            hits_queen = library.search("Queen")
            self.assertEqual(len(hits_queen), 1)
            self.assertEqual(hits_queen[0].prefix, "KV")

            # Start real local HTTP server and verify API & 206 Partial Content Range requests
            backend = GhostTraxBackend(library=library, config=config)
            httpd, port, _ = start_server(backend)
            base_url = f"http://127.0.0.1:{port}"
            try:
                with urllib.request.urlopen(f"{base_url}/api/library") as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(data["count"], 2)
                    self.assertEqual(data["stats"]["with_vocals"], 1)

                song_id = hits_code[0].id
                # Toggle favorite
                req = urllib.request.Request(
                    f"{base_url}/api/songs/{song_id}/favorite", method="POST", data=b"{}"
                )
                with urllib.request.urlopen(req) as resp:
                    fav_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(fav_res["song"]["favorite"])

                # Fetch lyrics (synced .gtx + .txt lines)
                with urllib.request.urlopen(f"{base_url}/api/tracks/{song_id}/lyrics") as resp:
                    lyrics = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(lyrics["has_gtx"])
                    self.assertEqual(len(lyrics["lines"]), 2)
                    self.assertEqual(lyrics["lines"][0]["text"], "Hello world")

                # Fetch CDG binary
                with urllib.request.urlopen(f"{base_url}/api/tracks/{song_id}/cdg") as resp:
                    cdg_raw = resp.read()
                    self.assertEqual(len(cdg_raw), 600 * PACKET_SIZE)

                # Fetch MP3 audio with HTTP Range header -> expect 206 Partial Content
                rng_req = urllib.request.Request(
                    f"{base_url}/api/tracks/{song_id}/audio/music",
                    headers={"Range": "bytes=0-127"},
                )
                with urllib.request.urlopen(rng_req) as resp:
                    self.assertEqual(resp.status, 206)
                    self.assertEqual(len(resp.read()), 128)
                    self.assertTrue(resp.headers["Content-Range"].startswith("bytes 0-127/"))

                # Drag-and-drop upload direct track (without mutating library DB)
                up_req = urllib.request.Request(
                    f"{base_url}/api/open-upload",
                    data=zip2.read_bytes(),
                    headers={"X-Filename": zip2.name},
                    method="POST",
                )
                with urllib.request.urlopen(up_req) as resp:
                    up_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(up_res["ok"])
                    self.assertTrue(up_res["track_ref"].startswith("direct:"))
            finally:
                httpd.shutdown()
                httpd.server_close()
                backend.cleanup()


class SyncedLyricsHelperTests(unittest.TestCase):
    def test_pause_grouping_without_txt(self):
        gtx = {
            "words": [
                {"text": "Line", "start": 1.0, "end": 1.3},
                {"text": "one", "start": 1.3, "end": 1.6},
                {"text": "Line", "start": 3.0, "end": 3.3},
                {"text": "two", "start": 3.3, "end": 3.7},
            ]
        }
        result = build_synced_lyrics(gtx, None)
        self.assertTrue(result["has_gtx"])
        self.assertEqual(len(result["lines"]), 2)
        self.assertEqual(result["lines"][1]["text"], "Line two")


if __name__ == "__main__":
    unittest.main()
