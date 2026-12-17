# VoxelRiot — Project Plan

**Tagline:** Artificial intelligence. Artificial worlds. Real chaos.  
**Default Channel:** Blockheads.exe — *Zero braincells. Unlimited chaos.*

## Objectives

Build a 100% local-first, zero-additional-budget (₹0) autonomous 3D animation studio targeting short-form vertical comedy (9:16, 1080×1920, 30 FPS, 20–45 seconds) rendered in Godot 4 with procedural blocky characters, local LLM storytelling via Ollama, local voice synthesis, FFmpeg post-production, automated QA, resilient SQLite-backed scheduling, official YouTube Data/Analytics integration, and a FastAPI + React dashboard.

## Verified Host Environment

- **OS:** macOS 26.4.1 (`arm64`, Apple Silicon)
- **Hardware:** Apple M4, 10 CPU cores, 16 GB unified memory
- **Python:** 3.11.13 (project `.venv`), SQLite 3.50.2
- **Video/Audio Processing:** FFmpeg 8.0.1 (`libx264`, `libass`, `libfreetype`, `videotoolbox`, `audiotoolbox`)
- **Local AI Runtime:** Ollama 0.16.3 (localhost `127.0.0.1:11434`)
- **3D Engine:** Godot 4.8-stable (macOS universal/arm64)
- **Frontend Toolchain:** Node.js v22.22.0, npm 10.9.4

## Milestones

### Phase 1 — Foundation
- Inspect host hardware and software environment.
- Initialize repository, Python 3.11 virtual environment, and directory structure.
- Implement YAML + Pydantic configuration loader (`default.yaml`, `characters.yaml`, `environments.yaml`, `policies.yaml`).
- Implement SQLite persistence layer with SQLAlchemy models, transactional state checkpoints, and migrations.
- Implement structured logging with secret redaction.
- Implement `voxelriot` CLI (`init`, `doctor`, `status`, etc.).
- Create architectural and planning documentation.

### Phase 2 — Animation MVP
- Create Godot 4 project (`godot/project.godot`) configured for deterministic Movie Maker rendering (`1080×1920` default and lower-res preview mode).
- Implement procedural blocky character rig (`Skeleton3D`-style hierarchical pivots, articulated head, torso, arms, legs, face rig with eyes/eyelids/brows/mouth, clothing/accessory variants, and physics knockback/ragdoll support).
- Implement initial characters (`benny`, `bob`, `mr_block`, plus `mia` and `glitch`).
- Implement procedural classroom and bedroom environments with furniture, props, lighting, spawn points, navigation waypoints, and reproducible random seeds.
- Implement movement, emotional, and interaction animations with smooth blending and eye contact.
- Implement cinematic camera controller (wide, medium, close-up, extreme close-up, OTS, tracking, dolly, pan/tilt, zoom, snap zoom, shake, dutch angle, reaction shot, wall/prop avoidance).
- Execute a predefined JSON timeline (`examples/classroom_chaos.json`) via Godot CLI Movie Maker and verify real rendered 3D video output.

### Phase 3 — AI Production
- Integrate Ollama HTTP client with JSON-schema-constrained generation, bounded retries, and low-RAM model fallback.
- Implement 8 specialized AI agents: Trend Researcher (with offline fallback), Creative Writer, Idea Evaluator, Scriptwriter, Script Critic, Animation Director, Publisher, and Performance Analyst.
- Implement versioned Pydantic schemas for stories, scripts, and multi-track animation timelines.
- Implement deterministic Timeline Compiler resolving characters/environments/props, synthesizing dialogue WAVs upfront, measuring exact audio durations, inserting comedic pauses, resolving overlaps, syncing lip-sync envelopes, and writing frame-accurate production manifests.
- Integrate local TTS (`macos_say` + FFmpeg voice shaping + optional `piper-tts`) with per-character voice profiles and WAV caching.

### Phase 4 — Post-Production & QA
- Implement procedural cartoon SFX synthesizer (impacts, stings, footsteps, doors, falls, whooshes, pops, explosions, room ambience) with WAV license manifest.
- Implement FFmpeg post-production pipeline: dialogue/SFX mixing with audio ducking, loudnorm normalization, word-highlighted animated ASS captions with character colors & safe margins, zoom/freeze accents, H.264/AAC MP4 export.
- Implement automated Thumbnail Generator selecting expressive frames and optional bold overlays.
- Implement automated Quality Assurance engine (resolution, aspect ratio, duration, audio stream, clipping, silence, black/frozen frames via perceptual hashing, metadata/script similarity, policy checks).

### Phase 5 — Autonomous Operation
- Implement persistent APScheduler + SQLite job queue with job locking, concurrency guards, crash/restart recovery, exponential retry backoff, storage pruning, and resource monitoring.
- Implement YouTube Data API v3 & Analytics API client: OAuth 2.0 flow, token persistence, resumable upload, quota tracking, duplicate prevention, dry-run mode, private-by-default uploads, explicit audience & synthetic disclosure enforcement, and emergency kill switch.
- Implement Performance Analyst feedback loop and exploration budget.
- Add macOS `launchd` service template and setup scripts.

### Phase 6 — Web Dashboard
- Implement FastAPI backend bound to `127.0.0.1:8420` with REST endpoints and WebSocket live logs/events (redacted, zero secrets exposed).
- Build React + TypeScript + Vite + Tailwind CSS dark-first UI (Overview, Pipeline Visualizer, Episode Library with video player, Character Studio, Environment Studio, Analytics charts, Settings & Controls).

### Phase 7 — Expansion, Testing & Verification
- Expand environments (all 15 registered environment generators) and procedural animations.
- Build comprehensive pytest unit & integration tests (mocked network + offline deterministic E2E render + optional live Ollama E2E episode generation).
- Verify all 16 Definition of Done criteria on actual rendered output.
