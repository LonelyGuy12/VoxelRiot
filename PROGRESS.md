# VoxelRiot Progress Log

## VoxelRiot 1.0
- Completed full end-to-end V1 autonomous pipeline, offline demo, SQLite state, APScheduler daemon, FastAPI + React dashboard, and GitHub push (`fbed381`).

## VoxelRiot 2.0
### Phase 1 — Audit & Baseline Snapshot
- Verified host toolchain (`Python 3.11.13`, `Godot 4.8.stable`, `FFmpeg 8.0.1`, `Ollama 0.16.3` with `qwen2.5:7b`, offline `piper-tts`). Confirmed `blender` is not installed and `/usr/bin/security` is available for macOS Keychain secret storage.
- Confirmed V1 test suite passes (`18 passed, 0 failed`).
- Preserved V1 baseline outputs in `output/baseline/` (`baseline_classroom.mp4`, `baseline_classroom_thumb.png`, `baseline_frame.png`) and recorded concrete visual/architectural upgrade targets in `UPGRADE_PLAN.md` and `QUALITY_REPORT.md`.

### Phases 2–12 — Multi-Provider AI, Writers' Room, Lighting & Visual Upgrade
- Built unified AI abstraction (`voxelriot/ai/`) supporting Ollama, Groq, OpenRouter (`openrouter/free` + verified zero-cost model checks), and custom OpenAI-compatible providers with sliding-window rate limiting, circuit breakers, disk cache, usage tracking, and OS Keychain secrets storage.
- Implemented `WritersRoom`, `VisualInspector` (100-point rubric), `RenderBackend` quality presets (`preview`, `balanced`, `high`, `ultra`), `voxelriot benchmark` & `voxelriot ai-status`, and multi-panel AI Control / Render Studio dashboard tabs.

## VoxelRiot 3.0 — Reference-Driven Roblox Machinima Engine
- **Phase 1 (`1c63981`) — Reference Benchmark Analysis:** Profiled `references/Glow Up Dad💡.mp4` via `ffprobe`, `ffmpeg`, `volumedetect`, and sampled 0.5 FPS frames; authored `docs/REFERENCE_ANALYSIS.md` and updated `UPGRADE_PLAN.md`.
- **Phases 2 & 3 (`bcf3441`) — Procedural Asset Factory, R15 Rigs, Face Decals, Transformations & VFX:** Implemented `voxelriot/assets/` generating 283 indexed procedural assets (`assets/manifest.json`), including Pillow 2D transparent face decals (`49` eye/brow/mouth/viseme/FX sheets), `31` outfits, `6` trousers, `5` sneakers, `14` environment textures, `15` hairstyles, `20` accessories, `14` transformations (`transformation_controller.gd`), and `28` VFX (`vfx_manager.gd`).
- **Step 4 (`75fb0be`) — 29+ Environments, GPU Crowds, Vehicles, Animals & 66 Animations:** Implemented `crowd_manager.gd` (`MultiMeshInstance3D` up to 320 spectators + 12 featured NPCs across 12 crowd behaviors), `vehicle_animal_builder.gd` (6 vehicles, 3 animals), 29+ seeded environments (`config/environments.yaml`), and expanded `ANIMATION_REGISTRY.md`.
- **Step 5 (`98bd797`) — StoryBible, Schema 3.0 & Shot Compiler:** Built `StoryBible`, `MachinimaStoryEngine` (`build_human_wifi_router_screenplay`), `MachinimaShotCompiler` with `CapabilityRegistry` asset-gap resolution, speaker-only mouth gating, audio-first Piper TTS duration sync, and deterministic `shot_hash`.
- **Step 6 (`c35770a`) — Reference Captions & Shot Cache Renderer:** Added centered mid-lower `ASS` burst subtitles (`RefBadge` yellow highlight boxes) and `ShotEpisodeAssembler` caching individual `.mp4` segments with unstretched `3:4` framing, immediate AVI cleanup, and multi-track ducked audio.
- **Step 7 — Showcase Episode, Visual Repair Loop, Dashboard & Final Docs:** Wired `produce_v3_episode` (`voxelriot produce-v3`), added Reference Studio / Asset Studio / Storyboard Studio tabs to React dashboard (`npm run build` green), rendered full `133.60s` (`5` scenes / `54` shots) episode *"The Kid Who Accidentally Became a Human Wi-Fi Router"* (`output/demos/wifi_router_v3_demo.mp4`), eliminated inter-shot fade pulses and corridor camera blowouts via selective 12-shot re-rendering, achieving `QA Verdict: approve` (`98.0`, `54/54` shots passed).
