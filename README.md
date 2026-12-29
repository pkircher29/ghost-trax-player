<div align="center">
  <img src="src/assets/icons/ghosttrax-player-icon-512.png" alt="GhostTrax Player Icon" width="92" />
  <h1>GhostTrax Player</h1>
  <p><strong>Modern open-source CD+G &amp; multi-stem karaoke studio player for Windows, Linux, and macOS.</strong></p>

  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22F089?style=flat-square" alt="MIT License" /></a>
    <a href="https://github.com/pkircher29/ghost-trax-player/actions/workflows/build.yml"><img src="https://img.shields.io/github/actions/workflow/status/pkircher29/ghost-trax-player/build.yml?style=flat-square&label=Build" alt="Build Status" /></a>
    <img src="https://img.shields.io/badge/FFmpeg-Not%20Required-38E4FF?style=flat-square" alt="No FFmpeg Required" />
    <img src="https://img.shields.io/badge/Stack-Python%20%2B%20Svelte%205%20%2B%20WebAudio-1B2130?style=flat-square" alt="Stack" />
  </p>
</div>

---

<p align="center">
  <img src="docs/screenshots/stage-cdg.png" alt="GhostTrax Player — Redbook CD+G stage, waveform scrubber, and live multi-stem console mixer" width="100%" />
</p>

## Why GhostTrax Player?

Most karaoke players look and behave like 1990s utilities, choke on multi-stem packages, or require external FFmpeg binaries just to scrub a song. **GhostTrax Player** is a fast, local-first, 100% open-source karaoke deck engineered for real vocal practice, home parties, and multi-monitor KJ setups.

### Highlights

- **60fps Redbook CD+G Engine:** Pixel-exact 300×216 CD+G hardware decoder with 5-second checkpoints for instant 0ms scrubbing, **Smooth** vs. **Crisp** pixel scaling, and an optional audio-reactive ambient stage glow.
- **HD Synced Vector Lyrics (`.gtx`):** When playing GhostTrax studio packages containing word-level `.gtx` timing files, switch live between classic CD+G and razor-sharp vector HD Lyrics with word-by-word Phosphor Mint sweep, 4-beat intro countdown dots, and a clickable synced Lyrics Drawer.
- **Sample-Locked Multi-Stem Mixer:** Plays Backing Music, Guide Vocals, and optional Harmony stems through Web Audio API with zero drift, tactile `M` / `S` (Mute/Solo) switches, instant mix presets (`Karaoke`, `Guide 25%`, `Full Mix`, `Vocals`), and real 16-segment stereo LED VU meters + master FFT spectrum.
- **Real-Time Key / Pitch Shift (`-6` to `+6` semitones):** Built-in `AudioWorklet` pitch shifter transposes all stems together while keeping playback speed and CD+G lyric timing 100% locked (bit-exact zero-latency bypass at `0 st`).
- **Dual-Layer Waveform & Vocal-Activity Scrubber:** Instantly see backing energy (mint) and guide-vocal phrases (cyan) across the entire song to jump straight to any verse or chorus.
- **2nd-Monitor Pop-Out Stage:** Pop out a borderless Stage window (`/stage`) synchronized live at 60fps over `BroadcastChannel` for TVs, projectors, or singer monitors—complete with automatic *Up Next* singer banners.
- **Up-Next Singer Queue & Instant Library Search:** Fast SQLite catalog indexing with automatic MP3 duration & stem detection, favorites, sorting, singer tags, auto-advance, and drag-and-drop `.zip` playback.
- **Zero FFmpeg, Zero License Gates:** Everything runs locally out of a single ~15 MB executable with zero telemetry or DRM.

---

## Views

<p align="center">
  <img src="docs/screenshots/stage-hd-lyrics.png" alt="HD Synced Lyrics mode with clickable Lyrics Drawer, Guide 25% mix, and +2 st Key Shift" width="100%" />
  <em>HD Vector Lyrics mode with live Phosphor Mint word sweep, clickable Synced Lyrics drawer, Guide 25% mix, and +2 semitone Key Shift.</em>
</p>

<p align="center">
  <img src="docs/screenshots/welcome-studio.png" alt="GhostTrax Player idle welcome console" width="100%" />
  <em>Drag and drop any MP3+CDG or GhostTrax <code>.zip</code> anywhere in the window for immediate playback.</em>
</p>

---

## Supported Package Formats

GhostTrax Player opens standard karaoke `.zip` archives directly from disk without leaking temporary folders, and can optionally bundle loose `.cdg` + `.mp3` pairs during folder scans:

| File inside `.zip` | Role |
|---|---|
| `Song.cdg` | Required Redbook 300×216 CD+G graphics stream |
| `Song.mp3` / `Song_music.mp3` | Primary backing instrumental track |
| `Song(vocals).mp3` / `Song_vocals.mp3` | Optional sample-locked Guide Vocals stem |
| `Song(harmony).mp3` / `Song_harmony.mp3` | Optional Backing / Harmony Vocals stem |
| `Song.gtx` | Optional GhostTrax word-timed JSON for HD Lyrics & clickable sync |
| `Song.txt` | Optional plain lyrics for line-break alignment |

Catalog filename parsing supports GhostTrax (`GT-001 - Artist - Title.zip`), Karaoke-Version / Sound Choice (`KV11043315 - Artist - Title.zip`), legacy underscore downloads, and plain `Artist - Title.zip` files.

---

## Keyboard Shortcuts

| Key | Action |
|---|---|
| `Space` | Play / Pause |
| `←` / `→` | Seek −5s / +5s |
| `↑` / `↓` | Seek −30s / +30s |
| `[` / `]` | Key Shift −1 / +1 semitone |
| `0` | Reset Key Shift to `0 st` |
| `M` | Cycle Mix Preset (`Karaoke` → `Guide 25%` → `Full Mix` → `Vocals`) |
| `F` | Toggle Stage Fullscreen |
| `P` | Open / Close 2nd-Monitor Pop-Out Stage |
| `L` | Toggle Synced Lyrics Drawer |
| `B` | Toggle Library Sidebar |
| `O` | Open Karaoke `.zip` File |
| `/` | Focus Library Search |
| `,` | Open Settings |
| `Esc` | Exit Fullscreen / Close Dialog |

---

## Quick Start

### Download Prebuilt Binaries

Grab the latest Windows executable (`GhostTraxPlayer.exe`), Windows installer (`GhostTraxPlayer_Setup.exe`), or Linux binary from [GitHub Releases](https://github.com/pkircher29/ghost-trax-player/releases).

### Run From Source

Requires **Python 3.10+** and **Node.js 20+**.

```bash
git clone https://github.com/pkircher29/ghost-trax-player.git
cd ghost-trax-player

# 1. Install Python dependencies
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. Build the Svelte 5 frontend
cd frontend
npm ci
npm run build
cd ..

# 3. Launch native desktop app (or pass a .zip directly)
python src/player.py
python src/player.py "path/to/GT-001 - Artist - Song.zip"
```

### CLI Options

```text
GhostTraxPlayer [track.zip] [--browser] [--headless] [--port PORT] [--db PATH]
```

- `--browser`: Open the interface in your system default web browser instead of the native WebView window.
- `--headless --port 8765`: Run only the local HTTP API & UI server without launching a window.
- `--db PATH` / `--config PATH`: Use an isolated SQLite library database or config file.

---

## Building Standalone Executables

- **Windows:** Run `build-windows-player.bat` (builds `dist\GhostTraxPlayer.exe` and `GhostTraxPlayer_Setup.exe` if NSIS is installed).
- **Linux / macOS:** Run `./build.sh` (builds `dist/GhostTraxPlayer`).

---

## Architecture

```text
src/
  player.py           Native pywebview desktop host (Edge WebView2 / WebKitGTK + browser fallback)
  server.py           Local 127.0.0.1 HTTP server, REST API, LRU zip cache, HTTP 206 byte ranges
  library.py          SQLite library database, folder scanner, and player.conf settings
  trackpack.py        Multi-stem audio pairing, Mutagen duration detection, .gtx/.txt lyric aligner
  naming.py           Catalog & Artist - Title filename parser
  cdg_player_lib.py   Reference Python Redbook CD+G decoder (bounded LRU cache)

frontend/
  src/lib/cdg-decoder.ts    60fps TypeScript CD+G Canvas decoder with 5s seek checkpoints
  src/lib/audio-engine.ts   Sample-locked multi-stem Web Audio engine + inline pitch-shift AudioWorklet
  src/components/           Svelte 5 console, waveform scrubber, LED VU meters, HD stage, queue, lyrics
```

---

## License

Released under the [MIT License](LICENSE). Copyright © 2026 Paul Kircher.
