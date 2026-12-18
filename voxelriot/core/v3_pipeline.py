"""VoxelRiot 3.0 Unified Reference-Driven Machinima Episode Pipeline."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from voxelriot.agents.llm import RoutedLLMClient
from voxelriot.assets.factory import ProceduralAssetFactory
from voxelriot.audio.sfx import SFXLibrary
from voxelriot.audio.tts import TTSEngine
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.quality.visual_inspector import VisualInspector
from voxelriot.rendering.shot_renderer import ShotEpisodeAssembler
from voxelriot.story.machinima_generator import MachinimaStoryEngine
from voxelriot.story.story_bible import EpisodeHistorySummary, StoryBible
from voxelriot.timeline.shot_compiler import MachinimaShotCompiler, compute_shot_hash
from voxelriot.utils.logging import get_logger


def produce_v3_episode(
    cfg: AppConfig,
    repo: Repository | None = None,
    episode_id: str = "ep_v3_demo",
    theme_hint: str | None = "The Kid Who Accidentally Became a Human Wi-Fi Router",
    preset: str = "reference",
    fps: int | None = None,
    offline: bool = True,
    out_dir: Path | None = None,
    manifest_out_path: Path | None = None,
    mp4_out_path: Path | None = None,
) -> dict[str, Any]:
    """End-to-end V3 pipeline: Assets -> Story -> Shot Compile -> Cached Godot Render -> Shot Repair -> Ref QA."""
    logger = get_logger("voxelriot.v3_pipeline")
    assets_root = cfg.resolve_path(cfg.paths.assets_dir)
    fac = ProceduralAssetFactory(assets_root)
    if not fac.manifest_path.exists():
        fac.build_all()
    reg = fac.registry()

    sfx = SFXLibrary(cfg, repo=repo)
    sfx.ensure_all_generated()
    tts = TTSEngine(cfg, repo=repo)

    bible_path = cfg.resolve_path(cfg.paths.data_dir) / "story_bible.json"
    bible = StoryBible.load(bible_path)

    llm = None if offline else RoutedLLMClient(cfg, repo=repo)
    story_engine = MachinimaStoryEngine(cfg, story_bible=bible)
    draft = story_engine.generate_screenplay(llm=llm, theme_hint=theme_hint)

    if preset == "reference":
        width, height, target_fps, aspect_mode = 720, 960, fps or 30, "3:4"
    elif preset == "reference_60":
        width, height, target_fps, aspect_mode = 720, 960, fps or 60, "3:4"
    elif preset == "shorts_30":
        width, height, target_fps, aspect_mode = 1080, 1920, fps or 30, "9:16"
    else:
        width, height, target_fps, aspect_mode = 1080, 1920, fps or 60, "9:16"

    compiler = MachinimaShotCompiler(cfg, tts=tts, registry=reg, story_bible=bible)
    manifest = compiler.compile_episode(
        draft=draft,
        episode_id=episode_id,
        width=width,
        height=height,
        fps=target_fps,
        aspect_mode=aspect_mode,
        split_long_shots=True,
    )

    target_root = out_dir or (cfg.resolve_path(cfg.paths.output_dir) / "episodes")
    target_root.mkdir(parents=True, exist_ok=True)
    m_path = manifest_out_path or (target_root / f"{episode_id}_manifest.json")
    final_mp4 = mp4_out_path or (target_root / f"{episode_id}.mp4")
    work_dir = cfg.resolve_path(cfg.paths.output_dir) / "tmp" / f"{episode_id}_work"

    m_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    assembler = ShotEpisodeAssembler(cfg, sfx=sfx)
    asm_res = assembler.assemble_episode(manifest, final_mp4_path=final_mp4, work_dir=work_dir)

    inspector = VisualInspector(cfg, repo=repo)
    inspect_dir = work_dir / "inspect"
    qa_report = inspector.inspect_v3_shots(manifest, assembler.cache_dir, inspect_dir)

    repairs_done: list[str] = []
    if qa_report.flagged_shots:
        logger.info("Targeted shot repairs triggered for %d flagged shots", len(qa_report.flagged_shots))
        fix_map = {r.shot_id: r.recommended_fix for r in qa_report.shot_results if not r.passed and r.recommended_fix}
        repaired_ids: set[str] = set()
        for idx, sh in enumerate(manifest.shots):
            if sh.shot_id in fix_map:
                fixed = VisualInspector.apply_targeted_shot_repair(sh, fix_map[sh.shot_id])
                fixed.shot_hash = compute_shot_hash(fixed, width=manifest.width, height=manifest.height, fps=manifest.fps)
                manifest.shots[idx] = fixed
                repaired_ids.add(sh.shot_id)
                repairs_done.append(f"{sh.shot_id}:{fix_map[sh.shot_id]}")
        if repaired_ids:
            for sc in manifest.scenes:
                for s_i, s_obj in enumerate(sc.shots):
                    match = next((x for x in manifest.shots if x.shot_id == s_obj.shot_id), None)
                    if match:
                        sc.shots[s_i] = match
            m_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
            asm_res = assembler.assemble_episode(
                manifest, final_mp4_path=final_mp4, work_dir=work_dir, force_shots=repaired_ids
            )
            qa_report = inspector.inspect_v3_shots(manifest, assembler.cache_dir, inspect_dir)

    # Extract showcase frames cleanly for inspection & Reference Studio gallery
    showcase_paths: list[str] = []
    sample_times = [2.2, 10.2, 26.5, 42.0, 74.0, 104.0, 128.0]
    for idx, ts in enumerate(sample_times):
        if ts >= manifest.total_duration_sec - 0.5:
            continue
        frame_out = target_root / f"v3_{episode_id}_frame_{idx+1:02d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(final_mp4), "-frames:v", "1", str(frame_out)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if frame_out.exists() and frame_out.stat().st_size > 1000:
            showcase_paths.append(str(frame_out))

    # Persist continuity into StoryBible
    envs_used = list(dict.fromkeys(sh.environment for sh in manifest.shots))
    chars_used = list(dict.fromkeys(c.id for sh in manifest.shots for c in sh.characters))
    tf_used = list(dict.fromkeys(c.transformation for sh in manifest.shots for c in sh.characters if c.transformation != "none"))
    bible.record_episode(
        EpisodeHistorySummary(
            episode_id=episode_id,
            title=manifest.title,
            category=manifest.category,
            summary=str(manifest.metadata.get("hook", manifest.title)),
            environments=envs_used,
            characters=chars_used,
            transformations_used=tf_used,
        ),
        bible_path=bible_path,
    )

    return {
        "episode_id": episode_id,
        "title": manifest.title,
        "duration_sec": manifest.total_duration_sec,
        "scenes": len(manifest.scenes),
        "shots": len(manifest.shots),
        "resolution": f"{manifest.width}x{manifest.height}",
        "fps": manifest.fps,
        "final_mp4": str(final_mp4),
        "manifest_path": str(m_path),
        "assembly": asm_res,
        "qa_report": qa_report.model_dump(),
        "repairs_applied": repairs_done,
        "showcase_frames": showcase_paths,
        "asset_gaps_resolved": manifest.asset_gaps_resolved,
    }
