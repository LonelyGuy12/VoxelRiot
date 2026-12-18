"""FFmpeg keyframe extraction, consecutive-frame motion verification, optional AI vision critique, and 100-point rubric."""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from pydantic import BaseModel, Field

from voxelriot.agents.models import VisualCritiqueResult
from voxelriot.ai.router import AIRouter
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.quality.checker import QualityCheckReport
from voxelriot.timeline.schema import CompiledManifest, EpisodeManifestV3, ShotSpec
from voxelriot.utils.logging import get_logger


class ShotInspectionItem(BaseModel):
    shot_id: str
    passed: bool
    luma_mean: float
    luma_std: float
    dark_ratio: float
    whiteout_ratio: float
    frame_path: str = ""
    issues: list[str] = Field(default_factory=list)
    recommended_fix: str = ""


class V3EpisodeInspectionReport(BaseModel):
    episode_id: str
    shots_inspected: int
    shots_passed: int
    flagged_shots: list[str] = Field(default_factory=list)
    mean_luma: float
    mean_contrast_std: float
    rubric_score: float
    verdict: str
    shot_results: list[ShotInspectionItem] = Field(default_factory=list)


class VisualInspectionResult(BaseModel):
    total_score: float
    verdict: str  # approve | revise | reject
    category_scores: dict[str, float] = Field(default_factory=dict)
    defects: list[dict[str, Any]] = Field(default_factory=list)
    repair_actions: list[dict[str, Any]] = Field(default_factory=list)
    extracted_frames: list[str] = Field(default_factory=list)
    motion_score: float = 0.0
    brightness_mean: float = 0.0
    contrast_std: float = 0.0
    vision_used: bool = False
    vision_provider: str | None = None
    vision_model: str | None = None
    vision_notes: str = ""


class VisualInspector:
    """Evaluates episode quality on a 100-point rubric combining CV heuristics, QA telemetry, and optional Vision LLM."""

    def __init__(
        self,
        cfg: AppConfig,
        repo: Repository | None = None,
        router: AIRouter | None = None,
    ) -> None:
        self.cfg = cfg
        self.repo = repo
        self.router = router
        self.logger = get_logger("voxelriot.quality.visual_inspector")

    def extract_key_frames(
        self,
        video_path: Path,
        manifest: CompiledManifest,
        out_dir: Path,
    ) -> tuple[list[Path], list[tuple[Path, Path]]]:
        """Extract opening, mid-dialogue, camera-transition, climax, and consecutive motion pairs."""
        out_dir.mkdir(parents=True, exist_ok=True)
        dur = max(2.0, manifest.total_duration_sec)
        sample_times: list[tuple[str, float]] = [("opening", min(1.0, dur * 0.1))]

        if manifest.dialogue_tracks:
            mid_line = manifest.dialogue_tracks[len(manifest.dialogue_tracks) // 2]
            sample_times.append(("mid_dialogue", round((mid_line.start_sec + mid_line.end_sec) * 0.5, 2)))
        else:
            sample_times.append(("mid_story", round(dur * 0.45, 2)))

        if manifest.camera_tracks:
            cam_mid = manifest.camera_tracks[min(len(manifest.camera_tracks) - 1, max(0, len(manifest.camera_tracks) // 2))]
            sample_times.append(("camera_beat", round((cam_mid.start_sec + cam_mid.end_sec) * 0.5, 2)))

        climax_t = round(max(1.5, dur - 2.2), 2)
        sample_times.append(("climax", climax_t))

        frames: list[Path] = []
        for label, ts in sample_times:
            fp = out_dir / f"inspect_{label}.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    f"{ts:.2f}",
                    "-i",
                    str(video_path),
                    "-vframes",
                    "1",
                    str(fp),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if fp.exists() and fp.stat().st_size > 1000:
                frames.append(fp)

        # Consecutive frames pair (0.2s apart during mid-action) to verify smooth animation motion
        pair_a = out_dir / "motion_pair_a.png"
        pair_b = out_dir / "motion_pair_b.png"
        mid_t = round(dur * 0.4, 2)
        pairs: list[tuple[Path, Path]] = []
        for fp, ts in ((pair_a, mid_t), (pair_b, min(dur - 0.2, mid_t + 0.25))):
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    f"{ts:.2f}",
                    "-i",
                    str(video_path),
                    "-vframes",
                    "1",
                    str(fp),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        if pair_a.exists() and pair_b.exists():
            pairs.append((pair_a, pair_b))

        return frames, pairs

    def _analyze_frame_metrics(self, frames: list[Path], pairs: list[tuple[Path, Path]]) -> dict[str, float]:
        if not frames:
            return {"luma_mean": 0.0, "luma_std": 0.0, "dark_ratio": 1.0, "motion_diff": 0.0, "color_spread": 0.0}
        lumas: list[float] = []
        stds: list[float] = []
        darks: list[float] = []
        color_spreads: list[float] = []
        for fp in frames:
            with Image.open(fp) as im:
                rgb = np.asarray(im.convert("RGB").resize((270, 480)), dtype=np.float32)
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            lumas.append(float(np.mean(luma)))
            stds.append(float(np.std(luma)))
            darks.append(float(np.mean(luma < 22.0)))
            color_spreads.append(float(np.mean(np.std(rgb, axis=2))))

        motion_diff = 0.0
        for pa, pb in pairs:
            with Image.open(pa) as ia, Image.open(pb) as ib:
                aa = np.asarray(ia.convert("L").resize((270, 480)), dtype=np.float32)
                bb = np.asarray(ib.convert("L").resize((270, 480)), dtype=np.float32)
                motion_diff = max(motion_diff, float(np.mean(np.abs(aa - bb))))

        return {
            "luma_mean": round(float(np.mean(lumas)), 2),
            "luma_std": round(float(np.mean(stds)), 2),
            "dark_ratio": round(float(np.mean(darks)), 3),
            "motion_diff": round(motion_diff, 2),
            "color_spread": round(float(np.mean(color_spreads)), 2),
        }

    def inspect(
        self,
        video_path: Path,
        manifest: CompiledManifest,
        qa_report: QualityCheckReport,
        work_dir: Path,
        revision_attempt: int = 0,
        story_title: str = "",
        script_beats_count: int = 6,
    ) -> VisualInspectionResult:
        frames, pairs = self.extract_key_frames(video_path, manifest, work_dir / f"inspect_{revision_attempt}")
        metrics = self._analyze_frame_metrics(frames, pairs)

        defects: list[dict[str, Any]] = []
        repair_actions: list[dict[str, Any]] = []

        # Deterministic rubric breakdown (total 100 pts)
        # 1. Story Quality (20 pts)
        story_pts = 18.0 if len(manifest.dialogue_tracks) >= 5 else (15.0 if len(manifest.dialogue_tracks) >= 3 else 10.0)
        if not manifest.metadata.get("hook"):
            story_pts -= 2.0

        # 2. Comedy & Dialogue (15 pts)
        distinct_speakers = len({d.character for d in manifest.dialogue_tracks})
        dialogue_pts = 13.5 if distinct_speakers >= 2 and script_beats_count >= 5 else 10.0
        if len(manifest.reaction_tracks) >= 3:
            dialogue_pts = min(15.0, dialogue_pts + 1.5)

        # 3. Character Animation (15 pts)
        distinct_anims = len({a.animation for a in manifest.animation_tracks})
        anim_pts = 11.0 + min(3.0, distinct_anims * 0.6)
        if metrics["motion_diff"] < 1.2:
            anim_pts -= 4.0
            defects.append({"category": "animation", "severity": "high", "message": "Low inter-frame character motion variance"})
            repair_actions.append({"action": "boost_animation_variety", "reason": "Inter-frame motion too static"})
        elif metrics["motion_diff"] > 2.2:
            anim_pts = min(15.0, anim_pts + 1.0)

        # 4. Facial Expressions & Lip-Sync (10 pts)
        has_visemes = any(len(d.viseme_frames) > 0 for d in manifest.dialogue_tracks)
        expr_variety = len({e.expression for e in manifest.expression_tracks})
        face_pts = 7.0 + (2.0 if has_visemes else 0.0) + min(1.0, expr_variety * 0.35)
        if expr_variety < 2:
            defects.append({"category": "facial", "severity": "medium", "message": "Limited expression changes"})
            repair_actions.append({"action": "fix_reaction_pacing", "reason": "Expand expression variety"})

        # 5. Environment Quality (10 pts)
        env_pts = 8.5 if manifest.render_settings.get("preset", "high") != "preview" else 7.5
        if metrics["luma_std"] > 28.0:
            env_pts = min(10.0, env_pts + 1.5)

        # 6. Lighting & Rendering (10 pts)
        light_pts = 8.5 if manifest.render_settings.get("ssao_enabled") else 7.5
        if metrics["luma_mean"] < 42.0 and manifest.environment != "haunted_house":
            light_pts -= 3.0
            defects.append({"category": "lighting", "severity": "high", "message": f"Scene too dark (mean luma={metrics['luma_mean']})"})
            repair_actions.append({"action": "upgrade_lighting", "reason": "Underexposed lighting frames"})
        elif metrics["dark_ratio"] > 0.65 and manifest.environment != "haunted_house":
            light_pts -= 2.0
            defects.append({"category": "lighting", "severity": "medium", "message": "Large dark void regions detected"})
            repair_actions.append({"action": "upgrade_lighting", "reason": "Reduce unlit shadows"})
        elif metrics["luma_std"] >= 30.0:
            light_pts = min(10.0, light_pts + 1.5)

        # 7. Camera Direction (10 pts)
        distinct_shots = len({c.shot_type for c in manifest.camera_tracks})
        cam_pts = 6.5 + min(3.5, distinct_shots * 0.85)
        if distinct_shots < 3:
            defects.append({"category": "camera", "severity": "medium", "message": "Insufficient shot variety across episode"})
            repair_actions.append({"action": "adjust_camera", "reason": "Insert close-up and reaction cuts"})

        # 8. Audio & Editing (10 pts)
        audio_pts = 8.5 if len(manifest.audio_tracks) >= 2 else 7.0
        if not qa_report.passed:
            audio_pts = max(3.0, audio_pts - 4.0)
            for f in qa_report.failures:
                defects.append({"category": "technical_qa", "severity": "critical", "message": f})
        elif qa_report.checks.get("max_peak_db", -5.0) <= -0.1:
            audio_pts = min(10.0, audio_pts + 1.5)

        # Optional AI Vision Model Critique (strictly advisory, zero-cost checked)
        vision_used = False
        vision_provider: str | None = None
        vision_model: str | None = None
        vision_notes = "Deterministic CV & telemetry evaluation only (no zero-cost vision provider configured)."

        if self.router is not None and frames and self.router.has_vision_provider():
            try:
                encoded = [base64.b64encode(fp.read_bytes()).decode("ascii") for fp in frames[:3]]
                critique, resp = self.router.generate_structured(
                    agent_name="visual_inspector",
                    system_prompt=(
                        "You are Visual Quality Inspector for a blocky 3D animated comedy show. "
                        "Inspect these key frames for lighting clarity, character visibility, shot framing, "
                        "environment richness, and subtitle readability. Output concise scores and defect notes."
                    ),
                    user_prompt=(
                        f"Episode '{story_title or manifest.title}' ({manifest.environment}, {manifest.category}). "
                        "Evaluate framing, expression clarity, lighting, and overall visual appeal."
                    ),
                    schema_cls=VisualCritiqueResult,
                    images_base64=encoded,
                    episode_id=manifest.episode_id,
                )
                vision_used = True
                vision_provider = resp.provider
                vision_model = resp.model
                vision_notes = critique.summary or f"Vision scores: visual={critique.visual_polish_score}, framing={critique.framing_score}"
                for d_txt in critique.defects[:3]:
                    defects.append({"category": "vision_advisory", "severity": "medium", "message": d_txt})
                # Advisory blend (capped +-5 pts so deterministic telemetry remains primary)
                vis_avg = (critique.visual_polish_score + critique.framing_score + critique.lighting_score) / 3.0
                if vis_avg < 6.0:
                    light_pts = max(4.0, light_pts - 1.5)
                    cam_pts = max(4.0, cam_pts - 1.5)
            except Exception as exc:
                self.logger.debug("vision_inspection_skipped", error=str(exc))

        cat_scores = {
            "story_quality": round(story_pts, 1),
            "comedy_dialogue": round(dialogue_pts, 1),
            "character_animation": round(anim_pts, 1),
            "facial_lipsync": round(face_pts, 1),
            "environment_quality": round(env_pts, 1),
            "lighting_rendering": round(light_pts, 1),
            "camera_direction": round(cam_pts, 1),
            "audio_editing": round(audio_pts, 1),
        }
        total = round(sum(cat_scores.values()), 1)

        if not qa_report.passed or total < 70.0:
            verdict = "reject" if (total < 70.0 and not repair_actions) else "revise"
        elif total < 85.0:
            verdict = "revise" if repair_actions else "approve"
        else:
            verdict = "approve"

        if not qa_report.passed:
            verdict = "reject" if any("resolution" in f.lower() or "missing" in f.lower() for f in qa_report.failures) else "revise"

        result = VisualInspectionResult(
            total_score=total,
            verdict=verdict,
            category_scores=cat_scores,
            defects=defects,
            repair_actions=repair_actions,
            extracted_frames=[str(p) for p in frames],
            motion_score=metrics["motion_diff"],
            brightness_mean=metrics["luma_mean"],
            contrast_std=metrics["luma_std"],
            vision_used=vision_used,
            vision_provider=vision_provider,
            vision_model=vision_model,
            vision_notes=vision_notes,
        )

        if self.repo is not None:
            self.repo.save_visual_inspection(
                episode_id=manifest.episode_id,
                revision_attempt=revision_attempt,
                total_score=result.total_score,
                verdict=result.verdict,
                category_scores=result.category_scores,
                defects=result.defects,
                repair_actions=result.repair_actions,
                frame_paths=result.extracted_frames,
                vision_provider=result.vision_provider,
                vision_model=result.vision_model,
                vision_notes=result.vision_notes,
            )

        return result

    def inspect_v3_shots(
        self,
        manifest: EpisodeManifestV3,
        shot_cache_dir: Path,
        out_dir: Path,
    ) -> V3EpisodeInspectionReport:
        """Reference-aware shot-by-shot deterministic QA supervisor for V3 episodes."""
        out_dir.mkdir(parents=True, exist_ok=True)
        items: list[ShotInspectionItem] = []
        flagged: list[str] = []

        for sh in manifest.shots:
            mp4 = shot_cache_dir / f"{sh.shot_id}_{sh.shot_hash}.mp4"
            if not mp4.exists():
                flagged.append(sh.shot_id)
                items.append(
                    ShotInspectionItem(
                        shot_id=sh.shot_id,
                        passed=False,
                        luma_mean=0.0,
                        luma_std=0.0,
                        dark_ratio=1.0,
                        whiteout_ratio=0.0,
                        issues=["Missing cached shot video segment"],
                        recommended_fix="render_shot",
                    )
                )
                continue

            fp = out_dir / f"{sh.shot_id}_mid.png"
            mid_t = min(max(0.2, sh.duration_sec * 0.48), max(0.2, sh.duration_sec - 0.15))
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    f"{mid_t:.2f}",
                    "-i",
                    str(mp4),
                    "-frames:v",
                    "1",
                    str(fp),
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if not fp.exists() or fp.stat().st_size < 1000:
                flagged.append(sh.shot_id)
                items.append(
                    ShotInspectionItem(
                        shot_id=sh.shot_id,
                        passed=False,
                        luma_mean=0.0,
                        luma_std=0.0,
                        dark_ratio=1.0,
                        whiteout_ratio=0.0,
                        issues=["Failed frame extraction"],
                        recommended_fix="render_shot",
                    )
                )
                continue

            with Image.open(fp) as im:
                rgb = np.asarray(im.convert("RGB").resize((240, 320)), dtype=np.float32)
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            l_mean = float(np.mean(luma))
            l_std = float(np.std(luma))
            dark_r = float(np.mean(luma < 18.0))
            white_r = float(np.mean(luma > 246.0))

            # Also check end-of-shot boundary frame to ensure no accidental inter-shot fade-to-black
            fp_end = out_dir / f"{sh.shot_id}_end.png"
            end_t = max(0.2, sh.duration_sec - 0.12)
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{end_t:.2f}", "-i", str(mp4), "-frames:v", "1", str(fp_end)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            end_dark = False
            if fp_end.exists() and fp_end.stat().st_size > 500:
                with Image.open(fp_end) as im_e:
                    rgb_e = np.asarray(im_e.convert("RGB").resize((120, 160)), dtype=np.float32)
                luma_e = 0.2126 * rgb_e[:, :, 0] + 0.7152 * rgb_e[:, :, 1] + 0.0722 * rgb_e[:, :, 2]
                if float(np.mean(luma_e)) < 22.0 and sh.transition == "cut":
                    end_dark = True
                if float(np.std(luma_e)) < 16.0:
                    end_dark = True

            issues: list[str] = []
            fix = ""
            is_dark_ok = sh.lighting in ("blackout", "horror_comedy")
            if not is_dark_ok and (l_mean < 45.0 or dark_r > 0.68):
                issues.append(f"Underexposed shot (luma={l_mean:.1f}, dark={dark_r:.2f})")
                fix = "brighten_lighting"
            if end_dark:
                issues.append("Unexpected dark fade at cut shot boundary")
                fix = fix or "brighten_lighting"
            if white_r > 0.55:
                issues.append(f"Overexposed blowout ({white_r:.2f})")
                fix = "pull_camera_wide"
            if l_std < 18.0:
                issues.append(f"Flat contrast (std={l_std:.1f})")
                fix = fix or "pull_camera_wide"

            ok = len(issues) == 0
            if not ok:
                flagged.append(sh.shot_id)

            items.append(
                ShotInspectionItem(
                    shot_id=sh.shot_id,
                    passed=ok,
                    luma_mean=round(l_mean, 2),
                    luma_std=round(l_std, 2),
                    dark_ratio=round(dark_r, 3),
                    whiteout_ratio=round(white_r, 3),
                    frame_path=str(fp),
                    issues=issues,
                    recommended_fix=fix,
                )
            )

        passed_cnt = sum(1 for it in items if it.passed)
        total = max(1, len(items))
        mean_l = round(float(np.mean([it.luma_mean for it in items])) if items else 0.0, 2)
        mean_s = round(float(np.mean([it.luma_std for it in items])) if items else 0.0, 2)
        pass_ratio = passed_cnt / float(total)
        # Heuristic 100-pt reference rubric calibrated against docs/REFERENCE_ANALYSIS.md
        rubric = round(min(98.0, 62.0 + pass_ratio * 28.0 + (8.0 if mean_s >= 38.0 else 4.0)), 1)
        verdict = "approve" if pass_ratio >= 0.88 and rubric >= 85.0 else ("revise" if pass_ratio >= 0.6 else "reject")
        return V3EpisodeInspectionReport(
            episode_id=manifest.episode_id,
            shots_inspected=len(items),
            shots_passed=passed_cnt,
            flagged_shots=flagged,
            mean_luma=mean_l,
            mean_contrast_std=mean_s,
            rubric_score=rubric,
            verdict=verdict,
            shot_results=items,
        )

    @staticmethod
    def apply_targeted_shot_repair(shot: ShotSpec, fix_action: str) -> ShotSpec:
        """Apply surgical parameter repair on a single flagged shot cleanly."""
        repaired = shot.model_copy(deep=True)
        if fix_action == "brighten_lighting":
            repaired.lighting = "bright_comedy"
            repaired.time_of_day = "daytime"
        elif fix_action == "pull_camera_wide":
            repaired.camera.shot_type = "medium_wide"
            repaired.camera.zoom_factor = 0.92
        return repaired
