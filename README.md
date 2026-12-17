# VoxelRiot

> **Artificial intelligence. Artificial worlds. Real chaos.**  
> Default Channel: **Blockheads.exe** — *Zero braincells. Unlimited chaos.*

VoxelRiot is a 100% local-first, zero-additional-budget autonomous 3D animation studio that writes, directs, voices, animates in Godot 4, edits in FFmpeg, validates via automated QA, schedules, and optionally publishes Roblox-inspired original blocky comedy shorts to YouTube.

## Features

- **Multi-Agent Local AI Pipeline (Ollama):** 8 specialized agents (Trend Researcher, Creative Writer, Idea Evaluator, Scriptwriter, Script Critic, Animation Director, Publisher, Performance Analyst) using schema-constrained JSON output.
- **Godot 4 Procedural 3D Engine:** Original blocky characters (`Benny`, `Bob`, `Mia`, `Mr. Block`, `Glitch`), 15 procedural low-poly environments, 30+ blended animations, facial expressions & amplitude lip-sync, physics ragdolls, and cinematic camera choreography.
- **Local Audio & FFmpeg Post-Production:** Per-character voice synthesis (`piper-tts` / macOS `say` + FFmpeg voice shaping), procedural cartoon SFX library, sidechain audio ducking, loudnorm, and word-highlighted animated captions.
- **Automated Quality Assurance & Recovery:** Resolution/duration/audio/black-frame/frozen-frame/duplicate-script checks, SQLite WAL state checkpoints, crash recovery, and persistent APScheduler (`Asia/Kolkata`).
- **YouTube Integration & Safety:** Official OAuth 2.0 resumable uploads, dry-run mode, private-by-default development guardrails, explicit audience & synthetic disclosure policy, and emergency publishing kill switch.
- **Web Dashboard & CLI:** Dark-first React + TypeScript + Tailwind studio UI backed by FastAPI + WebSockets, plus a full `voxelriot` CLI.

## Quick Start

```bash
# 1. Activate environment
source .venv/bin/activate

# 2. Check environment & dependencies
voxelriot doctor

# 3. Initialize database and directories
voxelriot init

# 4. Run offline deterministic demo render (no LLM or YouTube keys required)
voxelriot render --timeline examples/classroom_chaos.json --preview

# 5. Launch studio dashboard + API
voxelriot dashboard
```

See [ARCHITECTURE.md](ARCHITECTURE.md), [PROJECT_PLAN.md](PROJECT_PLAN.md), and [TASKS.md](TASKS.md) for details.

## License

MIT License — see [LICENSE](LICENSE). All generated characters, worlds, and sound assets are original procedural creations with no copyrighted third-party branding.
