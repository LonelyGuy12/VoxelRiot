#!/usr/bin/env bash
set -euo pipefail

echo "=== Installing macOS Prerequisites for VoxelRiot ==="
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required: https://brew.sh"
  exit 1
fi

brew install ffmpeg ollama || true
if [ ! -d "/Applications/Godot.app" ] && ! command -v godot >/dev/null 2>&1; then
  echo "Installing Godot 4 via Homebrew..."
  brew install --cask godot || echo "Or download Godot 4 macOS universal zip from https://godotengine.org/download/macos/"
fi

echo "Pulling default local LLM (Qwen 2.5 7B)..."
ollama pull qwen2.5:7b || ollama pull qwen2.5:3b || true
echo "Done. Next run: ./scripts/setup.sh"
