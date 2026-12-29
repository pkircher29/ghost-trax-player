# Contributing to GhostTrax Player

Thanks for your interest in contributing to **GhostTrax Player**! Bug reports, pull requests, audio/CD+G edge-case fixtures, and UX improvements are all welcome.

## Development Setup

### Prerequisites

- **Python 3.10+** (tested on Python 3.12)
- **Node.js 20+** and `npm`

### 1. Install Backend Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt pytest
```

### 2. Install Frontend Dependencies

```bash
cd frontend
npm install
```

### 3. Run in Live Dev Mode

Run the local Python API server in headless mode in one terminal:

```bash
python src/player.py --headless --port 8765
```

Start the Vite dev server (proxies `/api` to `127.0.0.1:8765`) in a second terminal:

```bash
cd frontend
npm run dev
```

Or build the frontend once (`npm run build`) and launch the full native desktop window:

```bash
python src/player.py
```

## Running Tests & Checks

Before opening a pull request, make sure every check passes cleanly:

```bash
# Python backend tests
PYTHONPATH=src python -m unittest discover -s tests -v

# Frontend tests, typecheck, and production build
cd frontend
npm test
npm run check
npm run build
```

## Pull Request Guidelines

- Keep PRs focused and well-scoped.
- Add or update unit tests when changing audio pairing, CD+G decoding, naming parsers, or API routes.
- Never commit copyrighted karaoke audio/CDG files or personal library databases (`~/.ghosttrax/library.db`).
- Keep GhostTrax Player 100% free, local-first, and open source—no telemetry, no network license checks, and no FFmpeg requirement.
