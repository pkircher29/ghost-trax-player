#!/usr/bin/env bash
# build.sh — Build GhostTraxPlayer frontend + single-file Linux/macOS executable.

set -euo pipefail

cd "$(dirname "$0")"

echo "[1/3] Building frontend..."
(cd frontend && npm ci --no-audit --no-fund && npm run build)

echo "[2/3] Cleaning previous build artifacts..."
rm -rf build dist

echo "[3/3] Bundling single-file executable with PyInstaller..."
pyinstaller --clean --noconfirm GhostTraxPlayer.spec

echo "Built dist/GhostTraxPlayer"
ls -lh dist/GhostTraxPlayer
