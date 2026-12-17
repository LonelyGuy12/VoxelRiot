# VoxelRiot Operations & Deployment Guide

## 1. Prerequisites (macOS Apple Silicon / Intel)

1. **Godot 4.8+** installed at `/Applications/Godot.app` (or on `PATH`).
2. **FFmpeg 7+** (`brew install ffmpeg`) with `libx264`, `aac`, `libass`, and `ffprobe`.
3. **Ollama** (`ollama pull qwen2.5:7b`, or `qwen2.5:3b` on <10 GB RAM systems).
4. **Python 3.11+** and **Node.js 20+** (for building the React dashboard).

## 2. YouTube OAuth 2.0 Setup (Optional for Live Publishing)

1. Create a project in Google Cloud Console and enable **YouTube Data API v3** and **YouTube Analytics API**.
2. Create an **OAuth 2.0 Client ID** (Desktop App) and download the JSON to `config/secrets/client_secrets.json`.
3. Run:
   ```bash
   voxelriot authenticate
   ```
4. Configure `config/policies.yaml` before enabling live uploads:
   - Set `made_for_kids` and `contains_synthetic_media` explicitly as the channel owner.
   - Set `policy_acknowledged_by_owner: true`.
   - Keep `default_privacy_status: private` during validation before enabling public publishing.

## 3. Autonomous Mode & macOS `launchd`

- Scheduled rendering executes locally on `Asia/Kolkata` cadence (`11:00` and `19:30` by default).
- **Important:** Your Mac must remain **awake** and unlocked/active for GPU/Metal Movie Maker rendering and scheduled local jobs (`caffeinate` or Energy Saver sleep disabled while plugged in).
- Install the background LaunchAgent with:
  ```bash
  ./scripts/install_launchd.sh
  ```

## 4. Emergency Publishing Kill Switch

- Immediately halt all publishing via Dashboard sidebar (**Emergency Stop Publishing**), API (`POST /api/scheduler/kill-switch`), or `.env` (`VOXELRIOT_EMERGENCY_KILL_SWITCH=true`).
