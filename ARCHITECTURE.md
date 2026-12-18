# VoxelRiot — System Architecture

## Architectural Style

VoxelRiot uses a **modular monolithic architecture** designed for deterministic, local-first execution on a personal workstation (specifically tuned for Apple Silicon macOS with 16 GB unified memory, while remaining portable). Subsystems communicate through strict Pydantic data contracts and persisted SQLite checkpoints rather than network RPCs.

## High-Level Data Flow (VoxelRiot 3.0)

```
[Trend Research (Online/Offline)] ──► [StoryBible + Machinima Story Engine / Writers' Room]
                                                    │ (90-150s Scenes & Beats)
                                                    ▼
[ProceduralAssetFactory (PNGs & Manifest)] ──► [MachinimaShotCompiler (Audio-First Piper/Synth)]
   ├─ 2D RGBA Face Decals (49 sheets)               │ (Asset-Gap Resolution + 54-Shot DAG)
   ├─ 31 Outfits / 6 Pants / 5 Sneakers             ▼
   └─ 14 Env Skins + Manifest Registry    [EpisodeManifestV3 (Schema 3.0 + Shot Hashes)]
                                                    │
                                                    ▼
                                  [ShotEpisodeAssembler + Cache (`data/shot_cache/`)]
                                    ├─ Skips unchanged `shot_hash` MP4 segments
                                    ├─ Godot 4.8 Movie Maker (`godot/`):
                                    │    ├─ R15 Beveled Rig + Layered 2D FaceRig
                                    │    ├─ 14 Transformation States & 28 VFX
                                    │    ├─ 29+ Seeded Environments + Prop Anchors
                                    │    ├─ GPU MultiMesh Crowds + Vehicles + Animals
                                    │    └─ 3:4 / 9:16 Safe-Stage CameraDirector
                                    └─ Unstretched Crop + Multi-Track Audio + Ref Captions
                                                    │
                                                    ▼
                             [VisualInspector (Mid/End Frame QA & 100-Pt Rubric)]
                                    └─ Selective single-shot repair & re-cache loop
                                                    │
                                    ┌───────────────┴───────────────┐
                                    ▼                               ▼
                           [Local Archive]             [YouTube Publishing (Dry-Run / OAuth2)]
```

## Subsystems

1. **`voxelriot/core/`**: Configuration loading (`AppConfig`, YAML overlays), hardware/disk probing, central V1/V2 orchestrator, and `v3_pipeline.py` (`produce_v3_episode`) coordinating end-to-end shot-cached machinima runs and `StoryBible` persistence.
2. **`voxelriot/ai/` & `voxelriot/agents/`**: Multi-provider AI routing layer (`OllamaProvider`, `GroqProvider`, `OpenRouterProvider` w/ `openrouter/free` & zero-cost pricing validation, `OpenAICompatibleProvider`), sliding-window rate limiter, circuit breaker, disk response cache, OS keychain secret store, and specialized creative/critic/director agents (`RoutedLLMClient`) enforcing strict Pydantic JSON validation and zero-cost defaults (`zero_cost_mode: true`, `allow_paid_models: false`).
3. **`voxelriot/assets/`**: Procedural 2D/3D asset factory (`ProceduralTextureFactory`, `ProceduralAssetFactory`, `blender_export.py` optional adapter) generating 4x-supersampled Pillow PNG clothing, denim/sneaker textures, wallpaper/tile/chalk skins, and layered 2D comic face decal sheets into `assets/textures/` with CC0/MIT provenance indexed in `assets/manifest.json`.
4. **`voxelriot/story/`**: Persistent `StoryBible` (`data/story_bible.json` tracking cast identity, relationships, running gags, and episode history), Writers' Room (`writers_room.py`), and `MachinimaStoryEngine` producing narration + visual-action multi-location screenplays (`90–150s` default preset).
5. **`voxelriot/timeline/`**: Versioned schemas (`Schema 3.0`: `EpisodeManifestV3 -> SceneSpec -> ShotSpec -> Character/Camera/VFX/Audio Tracks`) paired with `MachinimaShotCompiler` (upfront Piper TTS / fallback duration measurement, `CapabilityRegistry` asset-gap substitution, narrator/speaker mouth-flap gating, and deterministic `shot_hash` computation).
6. **`voxelriot/audio/`**: Local TTS provider abstraction (`piper`, `macos_say`, `synth`) with pronunciation dictionaries and content-hash caching, plus procedural `SFXLibrary` (`27` generated WAV foley, stings, crowd reactions, power-up, and Wi-Fi effects) and ducked EBU R128 mixing.
7. **`voxelriot/rendering/` & `godot/`**: Godot 4.8 Movie Maker renderer (`RenderBackend`) plus `ShotEpisodeAssembler` caching individual `.mp4` shots, framing unstretched `3:4` (`720x960`) and `9:16` (`1080x1920`) crops, and deleting temporary AVI dumps immediately. Inside `godot/scripts/`, modular GDScript systems handle beveled R15 rigs (`character_rig.gd`), PNG loading (`texture_loader.gd`), `14` transformations (`transformation_controller.gd`), `28` VFX (`vfx_manager.gd`), `29+` environments (`environment_builder.gd`, `environment_extras.gd`), GPU `MultiMeshInstance3D` crowds (`crowd_manager.gd`), vehicles/animals (`vehicle_animal_builder.gd`), and `CameraDirector`.
8. **`voxelriot/production/`**: Reference-inspired burst `ASS` caption generator (`generate_reference_ass_captions` — bold white outline + optional `#FFD447` yellow highlight boxes centered in the mid-lower safe zone), comedic post-production filters, and H.264/AAC encoding (`crf=18`–`20`).
9. **`voxelriot/quality/`**: Deterministic `ffprobe` / `silencedetect` / `blackdetect` / perceptual-hash checks plus `VisualInspector` inspecting mid-shot and end-boundary PNG frames with targeted single-shot repair (`apply_targeted_shot_repair`).
10. **`voxelriot/publishing/` & `voxelriot/analytics/`**: Official YouTube Data API v3 & Analytics API client with OAuth 2.0 local token storage, resumable upload, quota accounting, duplicate hash protection, dry-run simulation, private-by-default safeguards, explicit owner audience policy, emergency kill switch, and correlation-based performance insights.
11. **`voxelriot/database/` & `voxelriot/scheduler/`**: SQLAlchemy 2.0 + SQLite WAL-mode repository paired with APScheduler (`Asia/Kolkata`, default 2x/day), crash recovery, storage pruning, and macOS `launchd` integration.
12. **`voxelriot/api/` & `dashboard/`**: FastAPI REST + WebSocket backend on `127.0.0.1:8420` (plus `/api/v3/*` & `/api/assets-media/` endpoints) serving a React + TypeScript + Vite + Tailwind CSS dark-mode UI with Overview, Pipeline, Episodes, Reference Studio, Asset Studio, Storyboard Studio, Character/Environment Studios, AI Control Center, and Settings.
13. **`voxelriot/cli/`**: Typer + Rich command-line tool (`init`, `doctor`, `status`, `generate`, `render`, `preview`, `publish`, `authenticate`, `analytics`, `start`, `stop`, `dashboard`, `benchmark`, `ai-status`, `build-assets`, `produce-v3`, `test`).

## Security & Safety Boundaries

- **No LLM Code Execution:** LLM outputs are parsed strictly as JSON and validated by Pydantic against registered asset/action enums.
- **Prompt Injection Defense:** Trend metadata from external sources is length-capped, stripped of control characters/instructions, and wrapped in untrusted-data delimiters before reaching agents.
- **Credential Isolation:** Secrets reside strictly in `.env` and `config/secrets/` (gitignored), redacted from logs, and never serialized to frontend APIs.
- **Publishing Guardrails:** Default `dry_run=true` and `publishing_enabled=false`; explicit owner configuration required for `made_for_kids` and synthetic-media disclosures; emergency kill switch halts all uploads immediately.
