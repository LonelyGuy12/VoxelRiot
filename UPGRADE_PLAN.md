# VoxelRiot 2.0 Upgrade Plan

## Audit Findings & Baseline Analysis

Baseline episode artifacts generated from repository commit `fbed381`:
- Video: `output/baseline/baseline_classroom.mp4` (3.7 MB)
- Thumbnail: `output/baseline/baseline_classroom_thumb.png` (338 KB)
- Reference Frame: `output/baseline/baseline_frame.png` (302 KB)

Visual & Architectural Audit of V1:
1. **AI Provider Coupling**: `voxelriot/agents/llm.py` is tightly coupled to `OllamaClient` (`/api/chat`) without provider abstraction, multi-provider fallback, rate-limit handling, per-agent model routing, or OS keychain secret storage.
2. **Storytelling Pipeline**: Linear prompt flow lacking a multi-pass Writers' Room (plot beat sheet, dialogue polish, gag revision, continuity checks, shot-list storyboarding, and duration presets).
3. **Character Geometry & Expressions (`godot/scripts/character_rig.gd`)**: Limbs/torso/head use unmodified primitives with sharp edges, no clothing layering (collars, belts, shoes), static cylindrical/box accessories, and a single rectangular mouth opening without viseme/phoneme shapes, pupils, eyelids, or brow tilt.
4. **Animation & Motion**: Single-track state switching without layered breathing, blinking, squash-and-stretch, anticipation, follow-through, stride foot-grounding, or simultaneous gesture + listener reaction tracks.
5. **Environments, Lighting & Camera**: Basic room geometry with sparse furniture/props, flat ambient lighting without three-point studio rigs (`key`, `fill`, `rim`), SSAO, glow/bloom, or selective fog, and simple preset cuts lacking rule-of-thirds offsets, push-ins, whip pans, crash zooms, and collision avoidance.
6. **Audio, Post-Production, Inspection & Revision**: Single-track SFX + dialogue ducking without multi-bus ambience/foley/music/stings, no visual QA inspection or 100-point rubric, and no targeted scene/timeline revision loop.

## Non-Negotiable Constraints
- **Zero-Cost Policy**: Additional budget is ₹0. Strict `zero_cost_mode: true` and `allow_paid_models: false` enabled by default across all providers; reject models without verified `$0` pricing on OpenRouter or unverified paid configurations.
- **Host Constraints**: macOS (`Darwin`), Python `3.11.13`, Godot `4.8.stable` (`Forward+` Metal backend), FFmpeg `8.0.1`, Ollama `0.16.3` (`qwen2.5:7b` locally available), Piper TTS offline voice models (`en_US-lessac-medium`, `en_US-amy-medium`), `blender` not installed on host, ~5.3 GiB free disk space on `/System/Volumes/Data`.

## 12-Phase Upgrade Plan
1. **Phase 1 — Codebase Audit & Baseline Capture**: Capture baseline video/frames, verify tests, document defects and plan.
2. **Phase 2 — Unified AI Provider Architecture (`voxelriot/ai/`)**: Implement provider base classes, structured output adapters, SQLite/in-memory usage tracking, response caching, rate limiter, circuit breaker, fallback engine, and OS keychain secrets store.
3. **Phase 3 — Groq, OpenRouter, & Hybrid Routing**: Implement `OllamaProvider`, `GroqProvider`, `OpenRouterProvider` (supporting `openrouter/free` and `$0` model verification), `OpenAICompatibleProvider`, and `AIRouter` (`local`, `groq`, `openrouter`, `hybrid` modes + per-agent overrides).
4. **Phase 4 — Character Geometry, Rigging, Expressions & Layered Animation**: Overhaul `character_rig.gd` with beveled multi-part meshes, layered outfits/shoes/hair, expressive eye/eyelid/brow/viseme rigs, squash-and-stretch, anticipation, stride kinematics, and simultaneous speech/gesture/reaction tracks.
5. **Phase 5 — Environments, Cinematic Lighting & Shot Director**: Upgrade `environment_builder.gd`, `vfx_manager.gd`, `main.gd`, and `camera_director.gd` with rich inhabited props, three-point lighting, SSAO/ACES/glow, genre presets, and shot-list framing/camera motion.
6. **Phase 6 — Voice, Multi-Bus Sound Design & Post-Production**: Add pronunciation dictionaries, Kokoro/Piper TTS provider abstraction, procedural ambience/foley/music/stings, multi-bus mixing with stereo panning & room reverb, animated word-highlighted captions, and CRF 18 production encoding.
7. **Phase 7 — Writers' Room, Visual QA Scoring & Targeted Revision Loop**: Upgrade AI agents into a Writers' Room + Storyboarder, implement FFmpeg frame extraction + optional vision critique + 100-point scoring rubric + targeted repair loop (`voxelriot/core/revision.py`).
8. **Phase 8 — Rendering Presets, Backend Abstraction & Benchmarking**: Implement `RenderBackend` (`GodotBackend` + `BlenderBackend` adapter when `blender` is installed), quality presets (`preview`, `balanced`, `high`, `ultra`), and `voxelriot benchmark`.
9. **Phase 9 — Dashboard Extensions**: Add AI Control Center, Render Studio, upgraded Character Studio, Quality Center, and Production Monitor backed by live FastAPI + WebSocket endpoints.
10. **Phase 10 — Acceptance Demonstration Episodes**: Generate, preview-inspect, revise, and visually compare Episode A (School Comedy), Episode B (Horror Comedy), and Episode C (Outdoor Friendship Comedy) in `output/demos/`.
11. **Phase 11 — Defect Resolution & Optimization**: Fix defects discovered during visual frame inspection and verify disk cleanup / stability.
12. **Phase 12 — Documentation & Full Regression Suite**: Update all 7 project docs, run `ruff` and full `pytest` suite, and commit cleanly on `main`.
