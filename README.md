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
