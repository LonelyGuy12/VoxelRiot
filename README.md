# VoxelRiot — Autonomous AI Machinima & Animation Studio

> **Artificial intelligence. Artificial worlds. Real chaos.**  
> **Default Channel:** `Blockheads.exe` — *Zero braincells. Unlimited chaos.*

VoxelRiot is a local-first autonomous 3D animated storytelling studio built with Python 3.11, Godot 4.8 (GDScript + Metal/Forward+), FFmpeg 8, local Ollama / zero-cost multi-provider AI routing, Piper TTS, SQLite, FastAPI, and React + TypeScript. It plans multi-location blocky machinima episodes (`90–150s`), synthesizes procedural 2D clothing/face/environment assets (`₹0` budget), compiles audio-synced shot manifests (`Schema 3.0`), caches and renders individual shots via Godot Movie Maker, inspects frames with targeted single-shot repairs, burns reference-style word-level captions, and manages safe dry-run/OAuth2 YouTube publishing.

---

## Key Documentation

- **System & Architecture:** [`ARCHITECTURE.md`](ARCHITECTURE.md) · [`UPGRADE_PLAN.md`](UPGRADE_PLAN.md) · [`docs/OPERATIONS.md`](docs/OPERATIONS.md)
- **Reference Benchmark Analysis:** [`docs/REFERENCE_ANALYSIS.md`](docs/REFERENCE_ANALYSIS.md)
- **Procedural Assets & Animation Catalog:** [`ASSET_LIBRARY.md`](ASSET_LIBRARY.md) · [`ANIMATION_REGISTRY.md`](ANIMATION_REGISTRY.md)
- **Verification & Benchmarks:** [`QUALITY_REPORT.md`](QUALITY_REPORT.md) · [`BENCHMARKS.md`](BENCHMARKS.md) · [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md)
- **History & Progress:** [`PROGRESS.md`](PROGRESS.md) · [`TASKS.md`](TASKS.md) · [`PROJECT_PLAN.md`](PROJECT_PLAN.md)

---

## Highlights (VoxelRiot 3.0)

- **Zero Additional Cost (`₹0`):** Strict `zero_cost_mode: true` and `allow_paid_models: false` across local Ollama (`qwen2.5:7b`), optional Groq, and OpenRouter (`openrouter/free` / verified `$0` models only), plus 100% offline deterministic story & Piper TTS fallbacks.
- **Procedural Asset Factory (`283` indexed assets):** Generates 4x supersampled PNG textures (`assets/textures/`) for 31 outfits, 6 trousers, 5 sneakers, 14 environment sets, and 49 transparent 2D comic face decal sheets (eyes, brows, mouths, visemes, and face FX) indexed in [`assets/manifest.json`](assets/manifest.json).
- **Articulated Blocky Rigs & VFX:** 11-bone R15 blocky rigs (`godot/scripts/character_rig.gd`), 14 transformations (`shadow_silhouette`, `glowing_body`, `electrified`, `ghost`, `robot`, etc.), `28` VFX (`energy_beam`, `radial_spikes`, `lightning`, `wifi_waves`, `ground_cracks`), GPU `MultiMeshInstance3D` crowds up to 320 spectators, 6 vehicles, 3 animals, and 29+ seeded environments.
- **Shot-Level Compiling, Caching & QA:** Hierarchical `Episode -> Scene -> Shot` compiler with `StoryBible` continuity, audio-first timing, `shot_hash` `.mp4` caching in `data/shot_cache/`, unstretched `3:4` (`720×960`) and `9:16` (`1080×1920`) framing, `VisualInspector` 100-point rubric + single-shot targeted repair, and reference-style centered mid-lower ASS burst captions with yellow `#FFD447` highlight badges.
- **Studio Dashboard:** FastAPI + React/Vite dark interface featuring Overview, Pipeline, Episodes, **Reference Studio**, **Asset Studio**, **Storyboard Studio**, Character/Environment Studios, AI Control Center, and Settings.

---

## Quick Start

```bash
# 1. Verify toolchain (Godot 4, FFmpeg, Python, Ollama, Piper, disk, SQLite)
.venv/bin/voxelriot doctor

# 2. Generate/refresh procedural 2D face decals, outfits, env textures & assets/manifest.json
.venv/bin/voxelriot build-assets

# 3. Produce a 90-150s VoxelRiot 3.0 machinima episode with shot caching & visual QA
.venv/bin/voxelriot produce-v3 --theme "The Kid Who Accidentally Became a Human Wi-Fi Router" --preset reference --offline

# 4. Launch FastAPI backend & React dashboard on http://127.0.0.1:8420
.venv/bin/voxelriot dashboard

# 5. Inspect CLI options, AI providers, or run tests
.venv/bin/voxelriot --help
.venv/bin/voxelriot ai-status
.venv/bin/voxelriot test
```

## License

MIT License — see [`LICENSE`](LICENSE). All procedural characters, textures, environments, and sound effects are original assets.
