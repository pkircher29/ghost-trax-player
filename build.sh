#!/bin/bash
# build.sh — Build GhostTraxPlayer single-file executable.

set -euo pipefail

cd "$(dirname "$0")"

rm -rf build dist

pyinstaller --clean --noconfirm GhostTraxPlayer.spec

echo "Built dist/GhostTraxPlayer"
ls -lh dist/GhostTraxPlayer
