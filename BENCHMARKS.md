# VoxelRiot 2.0 Hardware & Production Benchmarks

## Host Profile (Verified Current Session)
- OS: macOS `Darwin 26.4.1` (`arm64`, Apple M4, 10 cores, `16.00 GB` unified RAM, Metal GPU)
- Disk Headroom at Verification: `8.98 GB` free / `460.43 GB` total
- Python: `3.11.13` (`.venv`)
- Godot: `4.8.stable.official.6b1d9928d` (`Forward+` / Metal, `/opt/homebrew/bin/godot`)
- FFmpeg: `8.0.1`
- Ollama: `0.16.3` (`qwen2.5:7b` and `gpt-oss:120b-cloud` active)
- Blender: Not installed (`blender` absent from PATH — automatic `MeshDataTool` + Pillow procedural fallback used)
- TTS Engines: Piper (`piper-tts` offline models `en_US-lessac-medium`, `en_US-amy-medium`), `macos_say`, deterministic `synth` fallback

## VoxelRiot 3.0 Production & Cache Benchmarks (Measured)

| Workload / Stage | Configuration | Result / Timing |
|---|---|---|
| `ProceduralAssetFactory.build_all()` | CPU Pillow 4x supersampled PNGs + `manifest.json` | `283` total assets (`87` textures, `49` face decals, `31` outfits, `15` hair, `18` props, `33` envs, `6` vehicles, `3` animals, `41` VFX) |
| Full V3 Episode (`wifi_router_v3`, cold cache) | `54` shots, `720×960` @ `30 FPS`, `133.60s` final MP4 (`14.3 MB`) | Renders all `54` shots + SFX mix + ASS captions cleanly (`0` leftover `.avi` files) |
| Targeted Single-Batch Shot Repair | Re-render only `12` camera-adjusted shots (`42` cached hits) | **`81.44s`** total re-assembly + `42/54` shots reused (`~78%` cache hit) |
| Warm-Cache Episode Re-Assembly (`wifi_router_v3`) | `54/54` shots cached (`0` Godot renders), full audio mix + ASS burn + MP4 encode | **`23.95s`** total end-to-end re-assembly |
| Mini 2-Shot Cache Smoke Test | 2 shots (`reference` preset) | Cold: `20.74s` (`2` rendered) → Warm: `2.16s` (`2` cached, `0` rendered) |

## Rendering Quality Presets

| Preset | Resolution | FPS | Render Mode |
|---|---|---|---|
| `preview` | 540×960 (`9:16`) | 24 | Fast Godot Movie Maker |
| `reference` | 720×960 (`3:4`) | 30 | Unstretched `3:4` crop + cached shots (default V3 showcase) |
| `reference_60` | 720×960 (`3:4`) | 60 | Reference FPS-matched smooth motion |
| `balanced` / `shorts_30` | 1080×1920 (`9:16`) | 30 | Standard vertical Shorts Godot Movie Maker |
| `high` | 1080×1920 (`9:16`) | 60 | Godot Forward+ SSAO / 3-point lighting |
| `ultra` | Supersampled → 1080×1920 | 30/60 | Supersampled Godot / optional Blender |
