# VoxelRiot Task Tracker

## VoxelRiot 1.0 Foundation (Completed @ `fbed381`)
- [x] Repository, SQLite DB, FastAPI API, React Dashboard, Typer CLI
- [x] Initial Ollama AI story/script/critic/director pipeline & Pydantic timeline v1
- [x] Initial Godot 4 blocky character & classroom/bedroom MVP rendering
- [x] Offline Piper TTS, procedural SFX, FFmpeg post-production & QA checks
- [x] Persistent APScheduler queue, crash recovery & safe YouTube dry-run publishing

## VoxelRiot 2.0 Upgrade Phases
- [x] **Phase 1**: Audit existing codebase, run baseline tests (18 passed), capture baseline video/frame in `output/baseline/`, initialize 2.0 docs
- [ ] **Phase 2**: Implement unified AI provider abstraction (`voxelriot/ai/`), rate limiter, circuit breaker, cache, usage tracker & OS keychain store
- [ ] **Phase 3**: Implement `OllamaProvider`, `GroqProvider`, `OpenRouterProvider` (`openrouter/free` & zero-cost guard), `OpenAICompatibleProvider`, and `AIRouter`
- [ ] **Phase 4**: Overhaul Godot character geometry, outfits, viseme lip-sync, facial rigs & layered animation principles
- [ ] **Phase 5**: Upgrade environments, prop registry, 3-point lighting, SSAO/glow/fog & cinematic shot director
- [ ] **Phase 6**: Upgrade TTS (pronunciation dict, Kokoro/Piper interface), multi-bus SFX/ambience/music, animated captions & CRF 18 encoding
- [ ] **Phase 7**: Implement Writers' Room + Storyboarding pipeline, Visual Quality Inspector (100-pt rubric), and targeted revision loop
- [ ] **Phase 8**: Implement rendering presets (`preview`, `balanced`, `high`, `ultra`), `RenderBackend` abstraction & `voxelriot benchmark`
- [ ] **Phase 9**: Extend FastAPI + React dashboard (AI Control Center, Render Studio, Character Studio, Quality Center, Production Monitor)
- [ ] **Phase 10**: Generate, preview-inspect, revise, and visually compare Demo Episodes A, B, and C
- [ ] **Phase 11**: Fix discovered visual/audio/pipeline defects and optimize runtime/disk footprint
- [ ] **Phase 12**: Update all documentation, verify `ruff` + full `pytest` suite, commit final changes
