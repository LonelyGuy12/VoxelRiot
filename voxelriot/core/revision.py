"""Autonomous targeted scene/timeline revision engine without full regeneration."""

from __future__ import annotations

from voxelriot.quality.visual_inspector import VisualInspectionResult
from voxelriot.timeline.schema import CompiledManifest, EpisodeDraftTimeline, LightingKeyframe


class TargetedRevisionEngine:
    """Applies surgical fixes to a compiled manifest or draft based on visual defects."""

    def apply_repairs(
        self,
        manifest: CompiledManifest,
        inspection: VisualInspectionResult,
        draft: EpisodeDraftTimeline | None = None,
    ) -> tuple[CompiledManifest, list[str]]:
        actions = {str(a.get("action", "")) for a in inspection.repair_actions}
        if not actions and inspection.verdict == "revise":
            actions.update({"adjust_camera", "upgrade_lighting"})

        applied: list[str] = []
        updated = manifest.model_copy(deep=True)

        if "upgrade_lighting" in actions:
            updated.visual_style.warmth = min(1.15, updated.visual_style.warmth + 0.06)
            updated.visual_style.rim_energy = min(1.4, updated.visual_style.rim_energy + 0.25)
            updated.render_settings["ssao_enabled"] = True
            updated.render_settings["glow_enabled"] = True
            if updated.lighting_tracks:
                for lt in updated.lighting_tracks:
                    lt.ambient_energy = round(max(0.75, lt.ambient_energy * 1.25), 2)
                    lt.key_energy = round(max(1.15, lt.key_energy * 1.22), 2)
            else:
                updated.lighting_tracks.append(
                    LightingKeyframe(
                        start_sec=0.0,
                        end_sec=updated.total_duration_sec,
                        preset="bright_comedy" if updated.environment != "haunted_house" else "horror_comedy",
                        ambient_energy=0.85,
                        key_energy=1.35,
                    )
                )
            applied.append("boosted_3point_lighting_and_ambient_exposure")

        if "adjust_camera" in actions and updated.camera_tracks:
            variety_cycle = ["establishing_shot", "two_shot", "close_up", "over_the_shoulder", "reaction_shot", "push_in"]
            chars = [c.id for c in updated.characters]
            for idx, cam in enumerate(updated.camera_tracks):
                if idx == 0:
                    cam.shot_type = "establishing_shot"
                else:
                    cam.shot_type = variety_cycle[idx % len(variety_cycle)]
                    cam.dof_enabled = cam.shot_type in {"close_up", "reaction_shot"}
                if cam.shot_type == "reaction_shot" and len(chars) > 1:
                    alt = next((cid for cid in chars if cid != cam.target_character), cam.target_character)
                    cam.target_character = alt
            applied.append("diversified_camera_shots_and_reaction_cuts")

        if "boost_animation_variety" in actions and updated.animation_tracks:
            lively = ["conversation_gesture", "point", "shrug", "double_take", "jump", "laugh"]
            for idx, anim in enumerate(updated.animation_tracks):
                if anim.animation == "idle" and idx % 2 == 1:
                    anim.animation = lively[idx % len(lively)]
                    anim.intensity = 1.15
            applied.append("activated_expressive_body_gestures")

        if "fix_reaction_pacing" in actions and updated.expression_tracks:
            exprs = ["smile", "wide_eyed", "sarcastic", "shock", "smug"]
            for idx, ex in enumerate(updated.expression_tracks):
                if ex.expression == "neutral":
                    ex.expression = exprs[idx % len(exprs)]
            applied.append("enriched_facial_expression_beats")

        if draft is not None and applied:
            draft.metadata["targeted_repairs"] = list(draft.metadata.get("targeted_repairs", [])) + applied

        return updated, applied
