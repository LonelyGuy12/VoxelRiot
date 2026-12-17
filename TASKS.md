# VoxelRiot — Task Tracker

## Phase 1 — Foundation
- [x] Inspect workspace, OS, CPU/RAM/disk, Python, FFmpeg, Ollama, Node.js
- [ ] Install and verify Godot 4 macOS binary
- [ ] Initialize Python 3.11 `.venv` and install project dependencies
- [ ] Create configuration system (`config/*.yaml`, `voxelriot/core/config.py`)
- [ ] Create hardware & environment detector (`voxelriot/utils/system.py`)
- [ ] Create SQLite database schema, models, migrations, and checkpoint repository (`voxelriot/database/`)
- [ ] Implement structured logger with secret redaction (`voxelriot/utils/logging.py`)
- [ ] Implement `voxelriot doctor`, `init`, `status` CLI commands (`voxelriot/cli/`)

## Phase 2 — Animation MVP
- [ ] Initialize Godot 4 project (`godot/project.godot`) and main timeline runner scene
- [ ] Implement procedural blocky character mesh + rig + 5 character presets
- [ ] Implement facial expression & amplitude lip-sync controller
- [ ] Implement procedural classroom & bedroom environments (+ shared base builder)
- [ ] Implement 30+ procedural animations (movement, emotion, interaction, ragdoll)
- [ ] Implement cinematic camera controller with framing & collision avoidance
- [ ] Render offline predefined JSON demonstration episode (`examples/classroom_chaos.json`) and inspect frames

## Phase 3 — AI Production
- [ ] Implement versioned Pydantic schemas (`schemas/`, `voxelriot/timeline/schema.py`)
- [ ] Implement Ollama client with JSON-schema validation & bounded retries
- [ ] Implement all 8 AI agents (`voxelriot/agents/`)
- [ ] Implement TTS engine (`macos_say` + `piper-tts` adapter + caching) (`voxelriot/audio/tts.py`)
- [ ] Implement Timeline Compiler (`voxelriot/timeline/compiler.py`)
- [ ] Generate & compile an AI-directed episode

## Phase 4 — Post-Production & QA
- [ ] Implement procedural cartoon SFX synthesizer & license manifest (`voxelriot/audio/sfx.py`)
- [ ] Implement FFmpeg audio mixer (ducking + loudnorm) and ASS animated caption generator (`voxelriot/production/`)
- [ ] Implement thumbnail extractor & composer (`voxelriot/production/thumbnails.py`)
- [ ] Implement QA verification engine (`voxelriot/quality/checker.py`)

## Phase 5 — Autonomous Operation
- [ ] Implement persistent scheduler, job queue, locking, recovery & cleanup (`voxelriot/scheduler/`)
- [ ] Implement YouTube Data & Analytics integration, OAuth2, dry-run & kill switch (`voxelriot/publishing/`, `voxelriot/analytics/`)
- [ ] Implement core end-to-end orchestrator (`voxelriot/core/orchestrator.py`)
- [ ] Create macOS `launchd` installer and setup scripts (`scripts/`)

## Phase 6 — Dashboard
- [ ] Implement FastAPI server, REST routes, and WebSocket event stream (`voxelriot/api/`)
- [ ] Initialize React + TypeScript + Vite + Tailwind frontend (`dashboard/`)
- [ ] Implement all 7 dashboard views and functional controls

## Phase 7 — Expansion & Verification
- [ ] Expand remaining environments across all 15 environment presets
- [ ] Write and run comprehensive pytest test suite
- [ ] Run offline E2E pipeline and inspect final vertical MP4
- [ ] Run live Ollama E2E generation (if local model is pulled) and verify Definition of Done
