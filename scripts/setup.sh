#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=== VoxelRiot Setup ==="
PYTHON_BIN="${PYTHON_BIN:-/opt/homebrew/anaconda3/envs/oobabooga-new/bin/python3.11}"
if [ ! -x "$PYTHON_BIN" ]; then
  PYTHON_BIN="$(command -v python3)"
fi

if [ ! -d ".venv" ]; then
  "$PYTHON_BIN" -m venv .venv
fi

.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e ".[dev,tts]"

if [ ! -f "assets/voices/en_US-lessac-medium.onnx" ]; then
  mkdir -p assets/voices
  .venv/bin/python -m piper_tts.download_voices --download-dir assets/voices en_US-lessac-medium en_US-amy-medium || true
fi

if [ -d "dashboard" ] && [ -f "dashboard/package.json" ]; then
  (cd dashboard && npm install && npm run build)
fi

.venv/bin/voxelriot init
.venv/bin/voxelriot doctor
echo "Setup complete!"
