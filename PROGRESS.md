# VoxelRiot — Progress Log

## 2026-12-17
- **Environment Audit:** Verified Apple M4 (10 cores, 16 GB RAM), macOS 26.4.1 (`arm64`), 16 GB free disk space, Python 3.11.13, FFmpeg 8.0.1, Ollama 0.16.3, Node.js v22.22.0.
- **Phase 1 Started:** Initialized Git repository on `main`, created Python 3.11 virtual environment (`.venv`), wrote `pyproject.toml`, `.gitignore`, `.env.example`, `LICENSE`, `PROJECT_PLAN.md`, `TASKS.md`, `ARCHITECTURE.md`, and `KNOWN_ISSUES.md`.
- **Godot 4 Setup:** Installed Godot `4.8.stable.official.6b1d9928d` arm64 into `/Applications/Godot.app` (symlinked at `/opt/homebrew/bin/godot`).
- **Phase 1 Completed:** Built configuration loader, hardware/render probe, redacted structured logger, 14-table SQLite repository with WAL mode and crash recovery, timeline Pydantic schemas, `voxelriot` CLI (`init`, `doctor`, `status`), and verified 7/7 foundation unit tests passing.
- **Phase 2 Completed:** Built full Godot 4.8 procedural 3D studio (`character_rig.gd`, `environment_builder.gd`, `camera_director.gd`, `vfx_manager.gd`, `main.gd`), rendered `examples/classroom_chaos.json` (660 frames, 22.0s @ 1080×1920 30fps via Metal 4.0 Forward+ on Apple M4), visually inspected extracted frames, and fixed skeleton rest-pose initialization, portrait FOV framing, and foreground occlusion.
- **Phase 3 Completed:** Verified live `qwen2.5:7b` multi-agent creative pipeline (`TrendResearcher`, `CreativeWriter`, `IdeaEvaluator`, `Scriptwriter`, `ScriptCritic`, `AnimationDirector`, `Publisher`) with JSON-schema inlining, repair retries, Piper TTS synthesis, and deterministic compilation.
- **Phase 4 Completed:** Built FFmpeg sidechain-ducking audio mixer, EBU R128 loudness normalization, word-highlighted ASS subtitle renderer, expressive frame thumbnail generator, and 17-point QA checker (verified `qa_passed` on `demo_classroom_chaos`, `demo_bedroom_glitch`, and live AI episode `ep_20261217_195902_2c2763` at 1080×1920 30 FPS).
- **Phase 5 Completed:** Built persistent APScheduler (`Asia/Kolkata`, 2x/day cadence), job locking with live-PID crash recovery, storage pruning, YouTube Data/Analytics client with OAuth 2.0, dry-run, quota limits, and emergency kill switch, plus macOS `launchd` scripts.
- **Phase 6 Completed:** Built FastAPI + WebSocket backend (`127.0.0.1:8420`) and compiled React + TypeScript + Vite + Tailwind + Recharts dark-first studio dashboard across all 7 views.
- **Phase 7 Completed:** Verified offline & live Ollama E2E rendering, visual frame/thumbnail inspection, Ruff lint checks, Vite dashboard build, and automated pytest test suite.
