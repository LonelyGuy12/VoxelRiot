# VoxelRiot

> **Artificial intelligence. Artificial worlds. Real chaos.**  
> Default Channel: **Blockheads.exe** — *Zero braincells. Unlimited chaos.*

VoxelRiot is a 100% local-first, zero-additional-budget autonomous 3D animation studio that researches trends, writes comedy scripts, directs timelines, synthesizes voices, animates original blocky characters in Godot 4, edits and captions vertical 9:16 videos with FFmpeg, validates output through automated QA, schedules continuous runs, and optionally publishes to YouTube.

## Features

- **Multi-Agent Local AI Pipeline (Ollama / Qwen 2.5 7B):** 8 specialized agents (`TrendResearcher`, `CreativeWriter`, `IdeaEvaluator`, `Scriptwriter`, `ScriptCritic`, `AnimationDirector`, `Publisher`, `PerformanceAnalyst`) using JSON-schema-constrained outputs, prompt-injection sanitization, and bounded retries.
- **Godot 4 Procedural 3D Engine:** Original blocky characters (`Benny`, `Bob`, `Mia`, `Mr. Block`, `Glitch`), 15 procedural low-poly environments, `Skeleton3D` rigs, 40 procedural animations, facial expressions, frame-accurate amplitude lip-sync, physics ragdolls, and cinematic camera framing.
- **Local Audio & FFmpeg Post-Production:** Local neural Piper TTS + macOS `say` + formant fallback with WAV caching, 14 procedural MIT-licensed cartoon SFX, sidechain audio ducking, EBU R128 normalization, word-highlighted ASS captions, and expressive thumbnail extraction.
- **Automated QA & Resilient Operations:** 17 automated quality/safety checks (including perceptual dHash duplicate/frozen frame detection and script trigram similarity), SQLite WAL state checkpoints, crash recovery, persistent APScheduler (`Asia/Kolkata`, 2x/day default), and macOS `launchd` support.
- **YouTube Integration & Safety Guardrails:** Official OAuth 2.0 resumable uploads, dry-run mode, private-by-default development policy, explicit owner audience/synthetic disclosures, quota safeguards, duplicate content-hash blocking, and an emergency kill switch.
- **Web Dashboard & CLI:** Dark-first React + TypeScript + Vite + Tailwind + Recharts studio UI backed by FastAPI + WebSockets (`127.0.0.1:8420`), plus a full `voxelriot` CLI.

## Quick Start

```bash
# 1. Automated setup (Python 3.11 venv, Piper TTS voices, React dashboard build, DB init)
./scripts/setup.sh
source .venv/bin/activate

# 2. Verify environment & dependencies
voxelriot doctor

# 3. Render offline deterministic demos (no Ollama or YouTube keys required)
voxelriot render --timeline examples/classroom_chaos.json
voxelriot render --timeline examples/bedroom_glitch.json

# 4. Generate & render an original AI-directed episode using local Ollama
voxelriot generate

# 5. Dry-run publishing & launch web dashboard
voxelriot publish demo_classroom_chaos
voxelriot dashboard
```

## CLI Commands

- `voxelriot init` — Initialize directories, SQLite DB, JSON schemas, and registries
- `voxelriot doctor` — Verify OS/CPU/RAM/disk, Godot 4, FFmpeg, Ollama, TTS, DB, and YouTube OAuth
- `voxelriot generate` — Run full AI ideation, scripting, compilation, Godot 3D render, FFmpeg post, and QA
- `voxelriot render --timeline <json>` — Compile and render a draft timeline or compiled manifest
- `voxelriot preview --timeline <json>` — Fast 540×960 preview render
- `voxelriot publish <episode_id>` — Dry-run or live YouTube upload (gated by policy & kill switch)
- `voxelriot authenticate` — Interactive Google OAuth 2.0 authorization
- `voxelriot analytics` — View performance correlations or sync YouTube Analytics
- `voxelriot start` / `voxelriot stop` / `voxelriot status` — Manage autonomous scheduler
- `voxelriot dashboard` — Launch FastAPI + React studio UI at `http://127.0.0.1:8420`
- `voxelriot test` — Run pytest test suite

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — Subsystem architecture and security boundaries
- [PROJECT_PLAN.md](PROJECT_PLAN.md) — Milestone plan and hardware baseline
- [TASKS.md](TASKS.md) — Task checklist across Phases 1–7
- [PROGRESS.md](PROGRESS.md) — Implementation progress log
- [KNOWN_ISSUES.md](KNOWN_ISSUES.md) — Hardware/platform constraints
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — YouTube OAuth, `launchd`, macOS awake setup, and kill switch

## License

MIT License — see [LICENSE](LICENSE). All procedural characters, environments, and sound effects are original assets.
