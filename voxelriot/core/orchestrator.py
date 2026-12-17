"""End-to-end production pipeline orchestrator with checkpoints and crash recovery."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from voxelriot.agents.models import PublishingMetadata
from voxelriot.agents.pipeline import run_creative_pipeline
from voxelriot.ai.router import AIRouter, build_ai_router
from voxelriot.analytics.tracker import AnalyticsEngine
from voxelriot.core.config import AppConfig
from voxelriot.core.revision import TargetedRevisionEngine
from voxelriot.database.repository import Repository
from voxelriot.production.post_producer import PostProducer
from voxelriot.production.thumbnails import ThumbnailGenerator
from voxelriot.quality.checker import QualityChecker
from voxelriot.quality.visual_inspector import VisualInspectionResult, VisualInspector
from voxelriot.rendering.backend import RENDER_PRESETS
from voxelriot.rendering.godot_runner import GodotRenderer
from voxelriot.timeline.compiler import TimelineCompiler
from voxelriot.timeline.schema import CompiledManifest, EpisodeDraftTimeline
from voxelriot.utils.logging import get_logger


class ProductionOrchestrator:
    """Executes staged episode production with persistent checkpoints, visual QA, and targeted revision."""

    def __init__(
        self,
        cfg: AppConfig,
        repo: Repository,
        event_callback: Callable[[dict[str, Any]], None] | None = None,
        router: AIRouter | None = None,
    ) -> None:
        self.cfg = cfg
        self.repo = repo
        self.event_callback = event_callback
        self.logger = get_logger("voxelriot.orchestrator")
        self.router = router or build_ai_router(cfg, repo=repo)
        self.compiler = TimelineCompiler(cfg, repo=repo)
        self.renderer = GodotRenderer(cfg)
        self.post_producer = PostProducer(cfg)
        self.thumb_gen = ThumbnailGenerator()
        self.qa = QualityChecker(cfg, repo=repo)
        self.visual_inspector = VisualInspector(cfg, repo=repo, router=self.router)
        self.revision_engine = TargetedRevisionEngine()
        self.analytics = AnalyticsEngine(cfg, repo=repo)

    def _emit(self, job_id: str, stage: str, progress: float, detail: str = "", active_agent: str | None = None, episode_id: str | None = None) -> None:
        self.repo.update_job_checkpoint(
            job_id=job_id,
            stage=stage,
            progress_pct=progress,
            active_agent=active_agent,
            episode_id=episode_id,
        )
        if self.event_callback:
            try:
                self.event_callback(
                    {
                        "type": "pipeline_progress",
                        "job_id": job_id,
                        "episode_id": episode_id,
                        "stage": stage,
                        "progress_pct": progress,
                        "active_agent": active_agent,
                        "detail": detail,
                    }
                )
            except Exception:
                pass

    def run_full_episode(
        self,
        theme_hint: str | None = None,
        preview: bool = False,
        offline: bool = False,
        job_id: str | None = None,
        seed: int | None = None,
        preset_override: str | None = None,
        duration_preset: str | None = None,
        category_hint: str | None = None,
        environment_hint: str | None = None,
        preview_revision_gate: bool = False,
        output_subdir: str | None = None,
    ) -> dict[str, Any]:
        """Run full AI Writers' Room -> Compile -> (Optional Preview + Revision) -> Render -> Post -> QA -> Visual Inspection."""
        t0 = time.monotonic()
        jid = job_id or f"job_{uuid.uuid4().hex[:10]}"
        if self.repo.get_job(jid) is None:
            self.repo.create_job(jid, job_type="full_episode", max_retries=self.cfg.scheduler.max_retries)
        self.repo.acquire_job_lock(jid, owner=f"pid:{os.getpid()}")

        job_rec = self.repo.get_job(jid)
        checkpoint = dict(job_rec.checkpoint_json or {}) if job_rec else {}
        max_regen = self.cfg.quality.max_regeneration_attempts

        try:
            # Stage 1: Story & Animation Direction (resume if draft checkpoint already saved)
            if checkpoint.get("draft_path") and Path(checkpoint["draft_path"]).exists():
                draft = EpisodeDraftTimeline.model_validate_json(
                    Path(checkpoint["draft_path"]).read_text(encoding="utf-8")
                )
                pub_meta = PublishingMetadata.model_validate(checkpoint.get("pub_meta", {
                    "title": draft.title,
                    "description": draft.title,
                }))
                script_id = checkpoint.get("script_id")
            else:
                self._emit(jid, "ai_creation", 12.0, "Running multi-agent story & timeline generation", active_agent="CreativeWriter")
                guidance = self.analytics.build_creative_guidance()
                script, draft, pub_meta, script_id = run_creative_pipeline(
                    self.cfg,
                    self.repo,
                    theme_hint=theme_hint,
                    analytics_guidance=guidance,
                    offline=offline,
                    seed=seed,
                    duration_preset=duration_preset,
                    category_hint=category_hint,
                    environment_hint=environment_hint,
                    router=self.router,
                )
                ep_dir = self._episode_work_dir(draft.episode_id)
                draft_path = ep_dir / "draft_timeline.json"
                draft_path.write_text(draft.model_dump_json(indent=2), encoding="utf-8")
                self.repo.upsert_episode(
                    draft.episode_id,
                    script_id=script_id,
                    title=draft.title,
                    category=draft.category,
                    environment_id=draft.environment,
                    characters_json=draft.characters,
                    hook_text=script.hook,
                    random_seed=draft.random_seed,
                    status="draft",
                    raw_timeline_path=str(draft_path),
                    metadata_json={
                        "publish_title": pub_meta.title,
                        "publish_description": pub_meta.description,
                        "hashtags": pub_meta.hashtags,
                        "thumbnail_overlay_text": pub_meta.thumbnail_overlay_text,
                    },
                )
                self.repo.update_job_checkpoint(
                    jid,
                    stage="ai_creation_done",
                    progress_pct=25.0,
                    episode_id=draft.episode_id,
                    checkpoint={
                        "draft_path": str(draft_path),
                        "pub_meta": pub_meta.model_dump(),
                        "script_id": script_id,
                    },
                )

            result = self._execute_from_draft(
                draft=draft,
                pub_meta=pub_meta,
                job_id=jid,
                preview=preview,
                checkpoint=checkpoint,
                started_t0=t0,
                preset_override=preset_override,
                preview_revision_gate=preview_revision_gate,
                output_subdir=output_subdir,
            )

            # Bounded QA regeneration loop if QA failed
            attempt = 1
            while not result["qa_passed"] and attempt < max_regen and not offline:
                attempt += 1
                self.logger.warning("qa_retry_regeneration", attempt=attempt, previous_failures=result.get("qa_failures"))
                self.repo.upsert_episode(draft.episode_id, status="qa_failed")
                guidance = self.analytics.build_creative_guidance()
                script, draft, pub_meta, script_id = run_creative_pipeline(
                    self.cfg,
                    self.repo,
                    theme_hint=theme_hint,
                    analytics_guidance=guidance,
                    offline=offline,
                    seed=(seed + attempt * 97) if seed is not None else None,
                    duration_preset=duration_preset,
                    category_hint=category_hint,
                    environment_hint=environment_hint,
                    router=self.router,
                )
                ep_dir = self._episode_work_dir(draft.episode_id)
                draft_path = ep_dir / "draft_timeline.json"
                draft_path.write_text(draft.model_dump_json(indent=2), encoding="utf-8")
                self.repo.upsert_episode(
                    draft.episode_id,
                    script_id=script_id,
                    title=draft.title,
                    category=draft.category,
                    environment_id=draft.environment,
                    characters_json=draft.characters,
                    hook_text=script.hook,
                    random_seed=draft.random_seed,
                    status="draft",
                    raw_timeline_path=str(draft_path),
                    metadata_json={
                        "publish_title": pub_meta.title,
                        "publish_description": pub_meta.description,
                        "hashtags": pub_meta.hashtags,
                        "thumbnail_overlay_text": pub_meta.thumbnail_overlay_text,
                    },
                )
                result = self._execute_from_draft(
                    draft=draft,
                    pub_meta=pub_meta,
                    job_id=jid,
                    preview=preview,
                    checkpoint={},
                    started_t0=t0,
                    preset_override=preset_override,
                    preview_revision_gate=preview_revision_gate,
                    output_subdir=output_subdir,
                )

            if not result["qa_passed"]:
                self.repo.upsert_episode(draft.episode_id, status="discarded")
                self.repo.fail_job(jid, f"QA failed: {result.get('qa_failures')}", base_backoff_seconds=self.cfg.scheduler.base_backoff_seconds)
            else:
                self.repo.complete_job(jid, episode_id=draft.episode_id)

            return result
        except Exception as exc:
            self.logger.error("orchestrator_error", job_id=jid, error=str(exc))
            self.repo.fail_job(jid, str(exc), base_backoff_seconds=self.cfg.scheduler.base_backoff_seconds)
            raise

    def render_from_timeline_file(
        self,
        timeline_path: Path,
        preview: bool = False,
        skip_post: bool = False,
    ) -> dict[str, Any]:
        """Compile and render an explicit draft JSON or CompiledManifest JSON file."""
        t0 = time.monotonic()
        resolved = timeline_path if timeline_path.is_absolute() else (self.cfg.root_dir / timeline_path).resolve()
        raw_data = json.loads(resolved.read_text(encoding="utf-8"))
        jid = f"render_{uuid.uuid4().hex[:8]}"
        self.repo.create_job(jid, job_type="manual_render")
        self.repo.acquire_job_lock(jid, owner="manual_cli")

        try:
            if "animation_tracks" in raw_data:
                manifest = CompiledManifest.model_validate(raw_data)
                ep_id = manifest.episode_id
                ep_dir = self._episode_work_dir(ep_id)
                manifest_path = ep_dir / "manifest.json"
                manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
                self.repo.upsert_episode(
                    ep_id,
                    title=manifest.title,
                    category=manifest.category,
                    environment_id=manifest.environment,
                    characters_json=[c.id for c in manifest.characters],
                    random_seed=manifest.random_seed,
                    duration_sec=manifest.total_duration_sec,
                    status="compiled",
                    manifest_path=str(manifest_path),
                )
                result = self._render_and_finalize(
                    manifest=manifest,
                    manifest_path=manifest_path,
                    pub_meta=PublishingMetadata(
                        title=manifest.title,
                        description=manifest.title,
                        thumbnail_overlay_text=manifest.title[:28].upper(),
                    ),
                    job_id=jid,
                    preview=preview,
                    skip_post=skip_post,
                    checkpoint={},
                    started_t0=t0,
                )
            else:
                draft = EpisodeDraftTimeline.model_validate(raw_data)
                ep_dir = self._episode_work_dir(draft.episode_id)
                draft_copy = ep_dir / "draft_timeline.json"
                draft_copy.write_text(draft.model_dump_json(indent=2), encoding="utf-8")
                self.repo.upsert_episode(
                    draft.episode_id,
                    title=draft.title,
                    category=draft.category,
                    environment_id=draft.environment,
                    characters_json=draft.characters,
                    hook_text=str(draft.metadata.get("hook", "")),
                    random_seed=draft.random_seed,
                    status="draft",
                    raw_timeline_path=str(draft_copy),
                    metadata_json=draft.metadata,
                )
                result = self._execute_from_draft(
                    draft=draft,
                    pub_meta=PublishingMetadata(
                        title=f"{draft.title} | Blockheads.exe #Shorts",
                        description=str(draft.metadata.get("hook", draft.title)),
                        thumbnail_overlay_text=draft.title[:28].upper(),
                    ),
                    job_id=jid,
                    preview=preview,
                    skip_post=skip_post,
                    checkpoint={},
                    started_t0=t0,
                )
            self.repo.complete_job(jid, episode_id=result["episode_id"])
            return result
        except Exception as exc:
            self.repo.fail_job(jid, str(exc))
            raise

    def _execute_from_draft(
        self,
        draft: EpisodeDraftTimeline,
        pub_meta: PublishingMetadata,
        job_id: str,
        preview: bool,
        checkpoint: dict[str, Any],
        started_t0: float,
        skip_post: bool = False,
        preset_override: str | None = None,
        preview_revision_gate: bool = False,
        output_subdir: str | None = None,
    ) -> dict[str, Any]:
        ep_dir = self._episode_work_dir(draft.episode_id)
        manifest_path = ep_dir / "manifest.json"

        if checkpoint.get("manifest_path") and Path(checkpoint["manifest_path"]).exists():
            manifest = CompiledManifest.model_validate_json(
                Path(checkpoint["manifest_path"]).read_text(encoding="utf-8")
            )
        else:
            self._emit(job_id, "compiling", 38.0, "Synthesizing voices & compiling timeline", active_agent="TimelineCompiler", episode_id=draft.episode_id)
            manifest = self.compiler.compile(
                draft,
                preview=preview,
                output_manifest_path=manifest_path,
                preset_override=preset_override,
            )
            self.repo.upsert_episode(
                draft.episode_id,
                duration_sec=manifest.total_duration_sec,
                status="compiled",
                manifest_path=str(manifest_path),
            )
            self.repo.update_job_checkpoint(
                job_id,
                stage="compiled",
                progress_pct=45.0,
                checkpoint={"manifest_path": str(manifest_path)},
                episode_id=draft.episode_id,
            )

        # Optional Preview Inspection & Targeted Revision Loop before final render
        revisions_applied: list[str] = []
        if preview_revision_gate and not preview and not skip_post and not checkpoint.get("raw_video_path"):
            out_root = self.cfg.resolve_path(self.cfg.paths.output_dir)
            prev_tmp = out_root / "tmp" / f"{draft.episode_id}_prevgate"
            prev_tmp.mkdir(parents=True, exist_ok=True)
            prev_manifest_path = prev_tmp / "preview_manifest.json"
            prev_spec = RENDER_PRESETS["preview"]
            prev_manifest = manifest.model_copy(
                update={
                    "width": prev_spec.width,
                    "height": prev_spec.height,
                    "fps": prev_spec.fps,
                    "total_frames": max(1, int(round(manifest.total_duration_sec * prev_spec.fps))),
                    "render_settings": {
                        "preset": "preview",
                        "backend": self.cfg.render.backend,
                        "ssao_enabled": False,
                        "glow_enabled": False,
                        "volumetric_fog_enabled": False,
                        "shadow_quality": "low",
                        "msaa": 0,
                    },
                }
            )
            prev_manifest_path.write_text(prev_manifest.model_dump_json(indent=2), encoding="utf-8")
            prev_avi = prev_tmp / "preview_raw.avi"
            prev_mp4 = prev_tmp / "preview_out.mp4"
            self._emit(job_id, "preview_render", 50.0, "Rendering preview for visual QA inspection", active_agent="GodotRenderer", episode_id=draft.episode_id)
            pr_res = self.renderer.render(prev_manifest_path, prev_avi, preview=True)
            if pr_res.success and pr_res.raw_video_path:
                pp_res = self.post_producer.produce(prev_manifest, pr_res.raw_video_path, prev_mp4, work_dir=prev_tmp, preview=True)
                if pp_res.success and pp_res.final_video_path:
                    prev_qa = self.qa.evaluate(pp_res.final_video_path, prev_manifest, prev_tmp, expected_preview=True)
                    prev_insp = self.visual_inspector.inspect(
                        pp_res.final_video_path,
                        prev_manifest,
                        prev_qa,
                        work_dir=prev_tmp,
                        revision_attempt=0,
                        story_title=manifest.title,
                    )
                    if prev_insp.verdict != "approve" or prev_insp.repair_actions:
                        self._emit(job_id, "targeted_revision", 54.0, "Applying targeted scene & camera repairs", active_agent="ContinuitySupervisor", episode_id=draft.episode_id)
                        manifest, revisions_applied = self.revision_engine.apply_repairs(manifest, prev_insp, draft=draft)
                        if revisions_applied:
                            manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
            shutil.rmtree(prev_tmp, ignore_errors=True)

        return self._render_and_finalize(
            manifest=manifest,
            manifest_path=manifest_path,
            pub_meta=pub_meta,
            job_id=job_id,
            preview=preview,
            skip_post=skip_post,
            checkpoint=checkpoint,
            started_t0=started_t0,
            revisions_applied=revisions_applied,
            output_subdir=output_subdir,
        )

    def _render_and_finalize(
        self,
        manifest: CompiledManifest,
        manifest_path: Path,
        pub_meta: PublishingMetadata,
        job_id: str,
        preview: bool,
        skip_post: bool,
        checkpoint: dict[str, Any],
        started_t0: float,
        revisions_applied: list[str] | None = None,
        output_subdir: str | None = None,
    ) -> dict[str, Any]:
        ep_id = manifest.episode_id
        tmp_dir = self.cfg.resolve_path(self.cfg.paths.output_dir) / "tmp" / ep_id
        tmp_dir.mkdir(parents=True, exist_ok=True)
        raw_avi = tmp_dir / f"{ep_id}_raw.avi"

        if checkpoint.get("raw_video_path") and Path(checkpoint["raw_video_path"]).exists():
            raw_avi = Path(checkpoint["raw_video_path"])
        else:
            self._emit(job_id, "rendering", 62.0, "Rendering 3D animation in Godot 4 Movie Maker", active_agent="GodotRenderer", episode_id=ep_id)
            render_res = self.renderer.render(
                manifest_path=manifest_path,
                output_movie=raw_avi,
                preview=preview,
            )
            if not render_res.success or not render_res.raw_video_path:
                raise RuntimeError(render_res.error or "Godot Movie Maker rendering failed")
            raw_avi = render_res.raw_video_path
            self.repo.upsert_episode(ep_id, status="rendered", raw_video_path=str(raw_avi))
            self.repo.update_job_checkpoint(
                job_id,
                stage="rendered",
                progress_pct=74.0,
                checkpoint={"raw_video_path": str(raw_avi)},
                episode_id=ep_id,
            )

        if skip_post:
            return {
                "episode_id": ep_id,
                "status": "rendered",
                "raw_video_path": str(raw_avi),
                "manifest_path": str(manifest_path),
                "qa_passed": True,
            }

        out_root = self.cfg.resolve_path(self.cfg.paths.output_dir)
        target_folder = out_root / (output_subdir if output_subdir else ("previews" if preview else "episodes"))
        final_mp4 = target_folder / f"{ep_id}.mp4"
        self._emit(job_id, "post_production", 82.0, "Mixing audio, ducking, and burning animated captions", active_agent="PostProducer", episode_id=ep_id)
        post_res = self.post_producer.produce(
            manifest=manifest,
            raw_video_path=raw_avi,
            final_mp4_path=final_mp4,
            work_dir=tmp_dir,
            preview=preview,
        )
        if not post_res.success or not post_res.final_video_path:
            raise RuntimeError(post_res.error or "Post-production failed")

        thumb_dir = target_folder / "thumbnails" / ep_id if output_subdir else out_root / "thumbnails" / ep_id
        thumb_path, _cands = self.thumb_gen.generate(
            video_path=raw_avi if raw_avi.exists() else final_mp4,
            manifest=manifest,
            out_dir=thumb_dir,
            overlay_text=pub_meta.thumbnail_overlay_text,
        )

        self._emit(job_id, "quality_assurance", 91.0, "Running automated QA checks & Visual Inspection", active_agent="VisualQualityInspector", episode_id=ep_id)
        qa_res = self.qa.evaluate(
            video_path=final_mp4,
            manifest=manifest,
            work_dir=tmp_dir,
            expected_preview=preview,
            metadata_title=pub_meta.title,
            metadata_description=pub_meta.description,
        )

        frames_out_dir = (target_folder / "frames" / ep_id) if output_subdir else (out_root / "thumbnails" / ep_id / "inspect")
        visual_insp: VisualInspectionResult = self.visual_inspector.inspect(
            video_path=final_mp4,
            manifest=manifest,
            qa_report=qa_res,
            work_dir=frames_out_dir,
            revision_attempt=1 if revisions_applied else 0,
            story_title=manifest.title,
        )

        content_hash = hashlib.sha256(final_mp4.read_bytes()).hexdigest()
        elapsed_total = round(time.monotonic() - started_t0, 2)
        final_status = "qa_passed" if qa_res.passed else "qa_failed"
        self.repo.upsert_episode(
            ep_id,
            status=final_status,
            final_video_path=str(final_mp4),
            thumbnail_path=str(thumb_path) if thumb_path else None,
            subtitle_path=str(post_res.subtitle_path) if post_res.subtitle_path else None,
            content_hash=content_hash,
            compute_cost_sec=elapsed_total,
            duration_sec=manifest.total_duration_sec,
        )

        # Clean up large temporary AVI once final MP4 passed QA
        if qa_res.passed and raw_avi.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

        self._emit(job_id, final_status, 100.0, f"Completed ({final_status}, score={visual_insp.total_score})", episode_id=ep_id)
        return {
            "episode_id": ep_id,
            "title": manifest.title,
            "status": final_status,
            "qa_passed": qa_res.passed,
            "qa_failures": qa_res.failures,
            "qa_warnings": qa_res.warnings,
            "qa_checks": qa_res.checks,
            "visual_score": visual_insp.total_score,
            "visual_verdict": visual_insp.verdict,
            "visual_categories": visual_insp.category_scores,
            "extracted_frames": visual_insp.extracted_frames,
            "revisions_applied": revisions_applied or [],
            "final_video_path": str(final_mp4),
            "thumbnail_path": str(thumb_path) if thumb_path else None,
            "manifest_path": str(manifest_path),
            "duration_sec": manifest.total_duration_sec,
            "elapsed_sec": elapsed_total,
        }

    def _episode_work_dir(self, episode_id: str) -> Path:
        ep_dir = self.cfg.resolve_path(self.cfg.paths.data_dir) / "episodes" / episode_id
        ep_dir.mkdir(parents=True, exist_ok=True)
        return ep_dir
