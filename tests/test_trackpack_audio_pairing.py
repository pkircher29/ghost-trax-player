import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path


# The pairing helpers are pure filesystem logic, but player.py imports Tk/Pygame
# for the GUI at module import time. Keep this test lightweight on headless CI
# and minimal Linux installs that do not include python3-tk.
if "pygame" not in sys.modules:
    pygame = types.ModuleType("pygame")
    mixer = types.SimpleNamespace(Sound=type("Sound", (), {}))
    setattr(pygame, "mixer", mixer)
    sys.modules["pygame"] = pygame

if "tkinter" not in sys.modules:
    tk = types.ModuleType("tkinter")
    for attr, value in {
        "Tk": type("Tk", (), {}),
        "X": "x",
        "BOTH": "both",
        "LEFT": "left",
        "END": "end",
    }.items():
        setattr(tk, attr, value)
    sys.modules["tkinter"] = tk
    sys.modules["tkinter.ttk"] = types.ModuleType("tkinter.ttk")
    sys.modules["tkinter.filedialog"] = types.ModuleType("tkinter.filedialog")
    sys.modules["tkinter.messagebox"] = types.ModuleType("tkinter.messagebox")

from player import TrackPack, _choose_audio_pair


class TrackPackAudioPairingTests(unittest.TestCase):
    def test_new_ghosttrax_zip_pairs_base_mp3_as_music_and_parenthesized_vocals(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            zip_path = tmp / "KV11043315 - Artist - Title.zip"
            base = "KV11043315 - Artist - Title"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr(f"{base}.cdg", b"cdg")
                # Put vocals first to prove zip order cannot make it the music track.
                zf.writestr(f"{base}(vocals).mp3", b"vocals")
                zf.writestr(f"{base}.mp3", b"music")
                zf.writestr(f"{base}.txt", b"lyrics")

            pack = TrackPack.from_zip(zip_path)
            self.assertEqual(pack.music.name, f"{base}.mp3")
            self.assertEqual(pack.vocals.name, f"{base}(vocals).mp3")

    def test_old_ghosttrax_names_still_pair(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            base = "KV0001 - Artist - Title"
            cdg = tmp / f"{base}.cdg"
            music = tmp / f"{base}_music.mp3"
            vocals = tmp / f"{base}_vocals.mp3"
            for p in (cdg, music, vocals):
                p.write_bytes(b"x")

            chosen_music, chosen_vocals = _choose_audio_pair(cdg, [vocals, music])
            self.assertEqual(chosen_music, music)
            self.assertEqual(chosen_vocals, vocals)

    def test_vocal_reference_is_never_used_as_music_fallback_when_other_mp3_exists(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cdg = tmp / "Song.cdg"
            cdg.write_bytes(b"cdg")
            vocals = tmp / "Song(vocals).mp3"
            odd_music = tmp / "Song backing.mp3"
            vocals.write_bytes(b"vocals")
            odd_music.write_bytes(b"music")

            chosen_music, chosen_vocals = _choose_audio_pair(cdg, [vocals, odd_music])
            self.assertEqual(chosen_music, odd_music)
            self.assertEqual(chosen_vocals, vocals)


if __name__ == "__main__":
    unittest.main()
