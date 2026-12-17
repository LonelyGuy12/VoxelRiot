# VoxelRiot 2.0 Hardware & Production Benchmarks

## Host Profile
- OS: macOS (`Darwin`, Apple Silicon host)
- Python: `3.11.13` (`.venv`)
- Godot: `4.8.stable.official.6b1d9928d` (`Forward+` / Metal)
- FFmpeg: `8.0.1`
- Ollama: `0.16.3` (`qwen2.5:7b` installed locally)
- Blender: Not installed (`blender` absent from PATH)
- TTS Engines: Piper (`piper-tts` offline models `en_US-lessac-medium`, `en_US-amy-medium`), deterministic synth fallback

## Baseline Reference (`fbed381`)
- Preset: Legacy 1080x1920 @ 30 FPS (`crf=20`)
- Baseline output: `output/baseline/baseline_classroom.mp4` (3.7 MB)

## Preset Benchmarks (Pending Phase 8 Automated Benchmark Run)

| Preset | Resolution | FPS | Render Mode | Status |
| --- | --- | --- | --- | --- |
| `preview` | 540x960 | 24 | Fast Godot Movie Maker | Pending Phase 8 |
| `balanced` | 1080x1920 | 30 | Standard Godot Movie Maker | Pending Phase 8 |
| `high` | 1080x1920 | 30/60 | Godot Forward+ SSAO/3-Point Lighting | Pending Phase 8 |
| `ultra` | 1440x2560+ -> 1080x1920 | 30/60 | Supersampled Godot / Optional Blender | Pending Phase 8 |
