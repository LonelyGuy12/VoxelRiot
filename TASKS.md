# VoxelRiot Task Tracker

## VoxelRiot 1.0 Foundation (Completed @ `fbed381`)
- [x] Repository, SQLite DB, FastAPI API, React Dashboard, Typer CLI
- [x] Initial Ollama AI story/script/critic/director pipeline & Pydantic timeline v1
- [x] Initial Godot 4 blocky character & classroom/bedroom MVP rendering
- [x] Offline Piper TTS, procedural SFX, FFmpeg post-production & QA checks
- [x] Persistent APScheduler queue, crash recovery & safe YouTube dry-run publishing

## VoxelRiot 2.0 Upgrade Phases
- [x] **Phase 1**: Audit existing codebase, run baseline tests (18 passed), capture baseline video/frame in `output/baseline/`, initialize 2.0 docs
- [x] **Phase 2**: Implement unified AI provider abstraction (`voxelriot/ai/`), rate limiter, circuit breaker, cache, usage tracker & OS keychain store
- [x] **Phase 3**: Implement `OllamaProvider`, `GroqProvider`, `OpenRouterProvider` (`openrouter/free` & zero-cost guard), `OpenAICompatibleProvider`, and `AIRouter`
- [x] **Phase 4**: Overhaul Godot character geometry, outfits, viseme lip-sync, facial rigs & layered animation principles
- [x] **Phase 5**: Upgrade environments, prop registry, 3-point lighting, SSAO/glow/fog & cinematic shot director
- [x] **Phase 6**: Upgrade TTS (pronunciation dict, Kokoro/Piper interface), multi-bus SFX/ambience/music, animated captions & CRF 18 encoding
- [x] **Phase 7**: Implement Writers' Room + Storyboarding pipeline, Visual Quality Inspector (100-pt rubric), and targeted revision loop
- [x] **Phase 8**: Implement rendering presets (`preview`, `balanced`, `high`, `ultra`), `RenderBackend` abstraction & `voxelriot benchmark`
- [x] **Phase 9**: Extend FastAPI + React dashboard (AI Control Center, Render Studio, Character Studio, Quality Center, Production Monitor)
- [x] **Phase 10**: Generate, preview-inspect, revise, and visually compare upgraded demonstration episodes
- [x] **Phase 11**: Fix discovered visual/audio/pipeline defects and optimize runtime/disk footprint
- [x] **Phase 12**: Update project documentation, verify `ruff` + full `pytest` suite, commit final changes

## VoxelRiot 3.0 Reference-Driven Machinima Phases
- [x] **V3 Phase 1 (`1c63981`)**: Profile `references/Glow Up Dad💡.mp4` (`docs/REFERENCE_ANALYSIS.md`)
- [x] **V3 Phases 2–3 (`bcf3441`)**: Build `ProceduralAssetFactory` (`283` assets, 2D face decals, modular outfits), articulated R15 rigs, `14` transformations, and `28` VFX
- [x] **V3 Phase 4 (`75fb0be`)**: Expand 29+ seeded environments, `crowd_manager.gd` (up to `320` GPU NPCs), `6` vehicles, `3` animals, and `66` body animations
- [x] **V3 Phase 5 (`98bd797`)**: Implement `StoryBible`, `MachinimaStoryEngine`, Schema `3.0` (`EpisodeManifestV3`), and `MachinimaShotCompiler` with asset-gap resolver
- [x] **V3 Phase 6 (`c35770a`)**: Add `reference_style` ASS burst captions (`RefBadge`), multi-track SFX, and `ShotEpisodeAssembler` with `shot_hash` `.mp4` caching
- [x] **V3 Phase 7**: Wire `produce-v3`, React V3 Studios (`Reference`, `Asset`, `Storyboard`), render `wifi_router_v3_demo.mp4` (`54` shots), run visual QA + selective repair (`98.0`, `54/54`), update docs & commit
