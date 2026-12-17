# VoxelRiot — Known Issues & Constraints

1. **Tight Disk Headroom (16 GB free on `/System/Volumes/Data`):** Large LLM weights (`qwen2.5:7b` ~4.7 GB) and intermediate uncompressed Movie Maker video files must be managed carefully. Storage cleanup, compressed intermediate/final formats, and smaller-model fallback (`qwen2.5:3b` / `qwen2.5:1.5b`) are prioritized.
2. **Local Ollama Model Availability:** At project initialization, Ollama is installed (`0.16.3`) with no local `qwen2.5` model downloaded yet (`gpt-oss:120b-cloud` only). Phase 3 includes pulling a local `qwen2.5` model and documenting offline/fallback execution.
3. **macOS Sleep Behavior:** Scheduled autonomous production requires the Mac to remain awake (documented in setup and launchd instructions).
4. **YouTube API Restrictions on Unverified Projects:** Unverified Google Cloud OAuth apps restrict uploaded videos to `private` until app verification or audit; VoxelRiot defaults to `dry_run` and `private` status.
