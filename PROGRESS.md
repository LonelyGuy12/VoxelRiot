# VoxelRiot Progress Log

## VoxelRiot 1.0
- Completed full end-to-end V1 autonomous pipeline, offline demo, SQLite state, APScheduler daemon, FastAPI + React dashboard, and GitHub push (`fbed381`).

## VoxelRiot 2.0
### Phase 1 — Audit & Baseline Snapshot
- Verified host toolchain (`Python 3.11.13`, `Godot 4.8.stable`, `FFmpeg 8.0.1`, `Ollama 0.16.3` with `qwen2.5:7b`, offline `piper-tts`). Confirmed `blender` is not installed and `/usr/bin/security` is available for macOS Keychain secret storage.
- Confirmed V1 test suite passes (`18 passed, 0 failed`).
- Preserved V1 baseline outputs in `output/baseline/` (`baseline_classroom.mp4`, `baseline_classroom_thumb.png`, `baseline_frame.png`) and recorded concrete visual/architectural upgrade targets in `UPGRADE_PLAN.md` and `QUALITY_REPORT.md`.
