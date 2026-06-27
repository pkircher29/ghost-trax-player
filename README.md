# GhostTrax Player

A CDG + MP3 karaoke player with a searchable library.

## Features

- Scans directories (and subdirectories) for karaoke files
- Imports `.zip` files containing `.cdg` + `.mp3`
- Auto-zips loose `.cdg` + `.mp3` pairs and moves originals to a `processed/` folder
- Searchable library database
- Plays music and vocals on two independent channels with volume sliders
- Vocals channel defaults to 0% (karaoke mode)
- Full-screen CDG playback
- Seek, pause, play

## Controls

| Key | Action |
|---|---|
| Space | Play / pause |
| Left / Right | Seek ±5 seconds |
| Up / Down | Seek ±30 seconds |
| F | Toggle full screen |
| M | Cycle audio preset (music / vocals / both) |
| Mouse | Drag volume sliders at bottom |
| Esc | Exit full screen / close player |

## Usage

Linux:
```bash
./dist/GhostTraxPlayer
```

Windows:
```
GhostTraxPlayer.exe
```

On first run, click **Scan Folder…** and choose the directory where your karaoke files are stored. The player will build a database and show your songs. Double-click any song to play.

## Licensing & Authentication

GhostTrax Player requires an active paid account subscription. On startup, it performs licensing checks:
- It looks for local credentials cached at `~/.ghosttrax/license.json`.
- If missing or invalid, the app prompts you for your **Email** and **API Access Token** (copied from your Auto-KJ account dashboard).
- Credentials are validated via the cloud server's `/api/verify-license` gateway. 
- Authorized tiers include: `GHOST-TRAX` (standalone), `VIP PASS`, `VIP QUAD`, and `INFINITE PLAY` (lifetime).
- On success, the verified license state is cached locally in `~/.ghosttrax/license.json` for offline usage.
