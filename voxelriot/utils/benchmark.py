"""Hardware & preset production benchmark runner for VoxelRiot 2.0."""

from __future__ import annotations

import resource
import time
from pathlib import Path
from typing import Any

from voxelriot.agents.writers_room import CinematographerDirectorAgent
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.production.post_producer import PostProducer
from voxelriot.rendering.backend import RENDER_PRESETS, GodotRenderBackend
from voxelriot.story.generator import OfflineStoryGenerator
from voxelriot.timeline.compiler import TimelineCompiler
from voxelriot.utils.logging import get_logger
from voxelriot.utils.system import detect_hardware


def run_benchmark(
    cfg: AppConfig,
    repo: Repository,
    presets: list[str] | None = None,
    trim_duration_sec: float = 4.0,
) -> list[dict[str, Any]]:
    """Benchmark TTS, compile, Godot render FPS, FFmpeg encode time, RAM & free disk across presets."""
    logger = get_logger("voxelriot.benchmark")
    target_presets = presets or ["preview", "balanced", "high"]
    work_root = cfg.resolve_path(cfg.paths.output_dir) / "tmp" / "benchmark"
    work_root.mkdir(parents=True, exist_ok=True)

    hw = detect_hardware(workspace=cfg.root_dir, ollama_host=cfg.ollama.host)
    backend = GodotRenderBackend(cfg)
    avail, _ = backend.is_available()

    script = OfflineStoryGenerator(cfg).generate_script(seed=77)
    director = CinematographerDirectorAgent(cfg, repo, llm=None)
    draft = director.build_storyboard_and_timeline(script, episode_id="bench_demo", seed=77)
    # Trim draft events for brisk multi-preset benchmark without wasting minutes/disk
    draft.events = draft.events[:3]

    results: list[dict[str, Any]] = []
    compiler = TimelineCompiler(cfg, repo=repo)
    post = PostProducer(cfg)

    for p_name in target_presets:
        if p_name not in RENDER_PRESETS:
            continue
        spec = RENDER_PRESETS[p_name]
        p_dir = work_root / p_name
        p_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = p_dir / "manifest.json"
        raw_avi = p_dir / "raw.avi"
        final_mp4 = p_dir / "final.mp4"

        t0_all = time.monotonic()
        t_comp0 = time.monotonic()
        manifest = compiler.compile(
            draft.model_copy(update={"episode_id": f"bench_{p_name}"}),
            preview=(p_name == "preview"),
            output_manifest_path=manifest_path,
            preset_override=p_name,
        )
        # Override total_duration smoothly for rapid deterministic benchmark
        manifest = manifest.model_copy(
            update={
                "total_duration_sec": min(manifest.total_duration_sec, trim_duration_sec),
                "total_frames": int(round(min(manifest.total_duration_sec, trim_duration_sec) * spec.fps)),
            }
        )
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        tts_compile_ms = int((time.monotonic() - t_comp0) * 1000)

        render_ms = 0
        render_fps = 0.0
        encode_ms = 0
        if avail:
            r_res = backend.render_manifest(
                manifest_path, raw_avi, preset=p_name, preview=(p_name == "preview"), timeout_sec=180
            )
            render_ms = int(r_res.elapsed_sec * 1000)
            if r_res.success and render_ms > 0:
                render_fps = round(manifest.total_frames / (render_ms / 1000.0), 2)
                e_res = post.produce(manifest, raw_avi, final_mp4, work_dir=p_dir, preview=(p_name == "preview"))
                encode_ms = int(e_res.elapsed_sec * 1000)
                if raw_avi.exists():
                    raw_avi.unlink(missing_ok=True)
                if final_mp4.exists():
                    final_mp4.unlink(missing_ok=True)

        total_ms = int((time.monotonic() - t0_all) * 1000)
        usage_ram_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1)
        row = {
            "preset": p_name,
            "backend": "godot",
            "resolution": f"{spec.width}x{spec.height}",
            "fps": spec.fps,
            "ai_latency_ms": 0,
            "tts_ms": tts_compile_ms,
            "render_ms": render_ms,
            "render_fps": render_fps,
            "encode_ms": encode_ms,
            "total_ms": total_ms,
            "peak_ram_mb": usage_ram_mb,
            "free_disk_gb": round(hw.disk_free_gb, 2),
        }
        repo.save_benchmark_run(
            preset=p_name,
            backend="godot",
            resolution=row["resolution"],
            fps=spec.fps,
            ai_latency_ms=0,
            tts_ms=tts_compile_ms,
            render_ms=render_ms,
            render_fps=render_fps,
            encode_ms=encode_ms,
            total_ms=total_ms,
            peak_ram_mb=usage_ram_mb,
            free_disk_gb=row["free_disk_gb"],
            metrics=row,
        )
        results.append(row)
        logger.info("benchmark_preset_complete", **row)

    return results
