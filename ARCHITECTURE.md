# VoxelRiot — System Architecture

## Architectural Style

VoxelRiot uses a **modular monolithic architecture** designed for deterministic, local-first execution on a personal workstation (specifically tuned for Apple Silicon macOS with 16 GB unified memory, while remaining portable). Subsystems communicate through strict Pydantic data contracts and persisted SQLite checkpoints rather than network RPCs.

## High-Level Data Flow

```
[Trend Researcher (Online/Offline)]
        │
        ▼
[Creative Writer] ──► [Idea Evaluator] ──► [Scriptwriter] ──► [Script Critic (bounded retries)]
                                                                        │
                                                                        ▼
                                                             [Animation Director]
                                                                        │ (Raw EpisodeDraft JSON)
                                                                        ▼
[Voice Synthesis (TTS WAVs)] ──► [Timeline Compiler] ◄── [Asset/Character/Env Registries]
                                        │ (Compiled Frame-Accurate ProductionManifest)
                                        ▼
                       [Godot 4 Movie Maker Renderer]
                                        │ (Raw video frames + markers)
                                        ▼
    [Procedural SFX + Audio Ducking + Animated ASS Captions + FFmpeg H.264/AAC]
                                        │
                                        ▼
                       [Thumbnail Generator & QA Engine]
                                        │
                        ┌───────────────┴───────────────┐
                        ▼                               ▼
               [Local Archive]             [YouTube Publishing (Dry-Run / OAuth2)]
                                                        │
                                                        ▼
                                           [Performance Analyst Loop]
```

## Subsystems

1. **`voxelriot/core/`**: Configuration loading (`AppConfig`, YAML overlays), hardware/disk probing, central orchestrator executing staged jobs with checkpointing and crash recovery.
2. **`voxelriot/database/`**: SQLAlchemy 2.0 + SQLite WAL-mode repository storing characters, environments, assets, ideas, scripts, episodes, production jobs, render manifests, audio caches, QA reports, publishing records, analytics snapshots, agent logs, and runtime settings.
3. **`voxelriot/agents/`**: Eight specialized agents powered by a unified `OllamaClient` enforcing JSON schemas, prompt-injection sanitization for untrusted external trend text, and bounded retries.
4. **`voxelriot/timeline/`**: Versioned timeline data models (`EpisodeTimeline`, `CompiledManifest`) and deterministic `TimelineCompiler` that generates dialogue audio upfront, computes lip-sync amplitude envelopes, inserts comedic pauses, resolves overlapping speech, validates character/environment/animation registries, and prevents conflicting states.
5. **`voxelriot/audio/`**: Local TTS provider abstraction (`piper`, `macos_say` + FFmpeg formant/pitch shaping, deterministic `synth` fallback) with content-hash caching, plus procedural WAV sound effect generator and ducked audio mixer.
6. **`voxelriot/rendering/`**: Godot 4 CLI runner supporting Movie Maker mode (`--write-movie`), resolution presets (1080×1920 final, 540×960 preview), headless/display capability detection, and frame-rate/exit-code verification.
7. **`godot/`**: Self-contained Godot 4 project generating original blocky 3D characters, 15 procedural environments, articulated facial/lip-sync rigs, 30+ procedural animations, physics ragdoll reactions, and cinematic camera choreography from JSON manifests.
8. **`voxelriot/production/`**: FFmpeg post-production pipeline (audio mixing with sidechain ducking, EBU R128 normalization, word-highlighted ASS subtitles, optional `faster-whisper` word alignment, H.264/AAC MP4 encoding) and expressive thumbnail extractor.
9. **`voxelriot/quality/`**: Automated QA checks using `ffprobe`, FFmpeg `silencedetect`/`blackdetect`, perceptual frame hashing for frozen/duplicate frames, script trigram/Jaccard similarity checks, and policy/license rules.
10. **`voxelriot/publishing/` & `voxelriot/analytics/`**: Official YouTube Data API v3 & Analytics API client with OAuth 2.0 local token storage, resumable upload, quota accounting, duplicate hash protection, dry-run simulation, private-by-default safeguards, explicit owner audience policy, emergency kill switch, and correlation-based performance insights.
11. **`voxelriot/scheduler/`**: APScheduler (`Asia/Kolkata`, default 2x/day) + SQLite persistent job queue with locking, exponential backoff, crash recovery, storage pruning, and macOS `launchd` integration.
12. **`voxelriot/api/` & `dashboard/`**: FastAPI REST + WebSocket backend on `127.0.0.1:8420` paired with a React + TypeScript + Vite + Tailwind CSS dark-mode studio UI.
13. **`voxelriot/cli/`**: Typer + Rich command-line tool (`voxelriot init|doctor|generate|render|preview|publish|authenticate|analytics|start|stop|status|dashboard|test`).

## Security & Safety Boundaries

- **No LLM Code Execution:** LLM outputs are parsed strictly as JSON and validated by Pydantic against registered asset/action enums.
- **Prompt Injection Defense:** Trend metadata from external sources is length-capped, stripped of control characters/instructions, and wrapped in untrusted-data delimiters before reaching agents.
- **Credential Isolation:** Secrets reside strictly in `.env` and `config/secrets/` (gitignored), redacted from logs, and never serialized to frontend APIs.
- **Publishing Guardrails:** Default `dry_run=true` and `publishing_enabled=false`; explicit owner configuration required for `made_for_kids` and synthetic-media disclosures; emergency kill switch halts all uploads immediately.
