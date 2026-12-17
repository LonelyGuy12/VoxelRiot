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

---

# VoxelRiot 3.0 Upgrade Plan — Reference-Driven Machinima Engine

> **Objective:** Elevate VoxelRiot from short procedural cube dialogues (`15–45s`) into an autonomous multi-location, narration + dialogue Roblox-style machinima studio capable of `90–150s` visually expressive stories benchmarked against `docs/REFERENCE_ANALYSIS.md` at `₹0` additional cost.

## Target Production Constraints & Environment
- **Host Constraints:** macOS Apple M4 (`16 GB` RAM), Godot `4.8.stable` (`Forward+` Metal), FFmpeg `8.0.1`, Ollama `0.16.3` (`qwen2.5:7b`), Piper TTS (`en_US-lessac-medium`, `en_US-amy-medium`), **no `blender` binary installed**, **~3.5–4.7 GiB free disk**.
- **Asset Strategy:** Use deterministic Python (`Pillow` + `NumPy`) procedural clothing/wallpaper/face-decal PNG texture factories + beveled Godot R15 rigs + `MultiMeshInstance3D` crowd NPCs + procedural glTF/ArrayMesh builders (plus optional headless Blender adapter script when `blender` exists). Never stall waiting for external downloads or paid packs.
- **Cost Policy:** `zero_cost_mode: true`, `allow_paid_models: false` untouched.

## VoxelRiot 3.0 Implementation Phases
1. **Phase 1 — Reference Benchmark Analysis (`docs/REFERENCE_ANALYSIS.md`)**: Measure cuts, aspect (`720x960` 3:4 @ 60 FPS), saturation/luma, subtitle box coordinates, avatar cloth/face treatments, transformations, crowds, and VFX.
2. **Phase 2 — Procedural Asset Factory & Modular R15 Avatar Overhaul (`voxelriot/assets/`, `godot/scripts/character_rig.gd`)**:
   - Generate crisp Pillow PNG clothing textures (seams, hoodie folds, collars, jackets, pockets, ties, badges, striped shoes), 15 transparent 2D cartoon face decal sheets (`neutral` → `exaggerated_comedy`), and room material textures into `assets/textures/` with `assets/manifest.json`.
   - Rebuild `character_rig.gd` with articulated multi-joint proportions, modular outfit/hair/accessory swapping, persistent appearance specs, eye tracking, blinking, and speech-only visemes (zero mouth flap during external narration).
3. **Phase 3 — Character Transformation Engine & 20+ VFX Registry (`character_rig.gd`, `vfx_manager.gd`)**:
   - Implement `14` transformation states (`shadow_silhouette` w/ glowing grin/eyes, `glowing_body`, `electrified`, `giant`, `miniature`, `ghost`, `robot`, `fire_powered`, `ice_powered`, `energy_powered`, `costume`, `dirt_damage`, `invisible`, `magic`).
   - Expand `vfx_manager.gd` with light pillars, spiky radial comic bursts, lightning bolts, ground cracks, flying debris chunks, 4-pt star sparkles, shockwave rings, particles, speed lines, and safe lighting flashes.
4. **Phase 4 — Environment Library, Prop Anchors, Crowd Simulator, Vehicles, Animals & 50+ Animations**:
   - Expand `environment_builder.gd` across all 29 named residential/school/commercial/outdoor/special sets with persistent room seeds and semantic prop anchors (`17` interactions).
   - Add `crowd_manager.gd` (`MultiMeshInstance3D` + simplified foreground seats for 10–300 NPCs), `vehicle_animal_builder.gd` (`car`, `van`, `truck`, `bus`, `police_car`, `cat`, `dog`, `bird`), and expand `ANIMATION_REGISTRY.md` (`50+` clips).
5. **Phase 5 — Narrative Engine, Story Bible & Hierarchical Shot Compiler (`voxelriot/story/`, `voxelriot/timeline/`)**:
   - Add `StoryBible` persistence (`story_bible.py`), 90–150s narration-driven Writers' Room prompts enforcing visual action on every narrated beat, Schema `3.0` (`Episode -> Scene -> Shot -> Tracks`), and automatic `CapabilityRegistry` asset-gap checking/resolution.
6. **Phase 6 — Reference Subtitles, Multi-Track Audio & Shot-Level Caching (`captions.py`, `sfx.py`, `shot_renderer.py`)**:
   - Implement `reference_style` ASS captions (centered mid-lower safe zone, bold white + thick stroke, 1–3 word chunks, optional yellow highlight badges).
   - Add segmented narration sync, crowd/transform/foley SFX, and **per-shot seed caching + isolated single-shot re-rendering + 3:4 / 9:16 framing adapters**.
7. **Phase 7–10 — Visual Supervisor, Dashboard Studios, Stress-Test Episode & Documentation**:
   - Extend `visual_inspector.py` & React UI (`Reference Studio`, `Asset Studio`, `Storyboard Studio`, `Render Studio`), render *"The Kid Who Accidentally Became a Human Wi-Fi Router"* (90–150s), inspect frames honestly vs reference, document in all 9 markdown files, run `ruff` + `pytest`, and commit cleanly on `main`.
