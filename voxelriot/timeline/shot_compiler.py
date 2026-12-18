"""Hierarchical VoxelRiot 3.0 Machinima Shot Compiler with Asset-Gap Resolution & Audio Sync."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from voxelriot.assets.registry import CapabilityRegistry
from voxelriot.audio.tts import TTSEngine
from voxelriot.core.config import AppConfig
from voxelriot.story.story_bible import StoryBible
from voxelriot.timeline.schema import (
    EpisodeManifestV3,
    SceneSpec,
    ShotAnimalSpec,
    ShotCameraSpec,
    ShotCharacterTrack,
    ShotCrowdSpec,
    ShotSpec,
    ShotVehicleSpec,
    ShotVfxTrack,
)
from voxelriot.utils.logging import get_logger


def compute_shot_hash(shot: ShotSpec, width: int, height: int, fps: int) -> str:
    """Deterministic content hash for a single shot's visual/timing definition."""
    payload = {
        "shot_id": shot.shot_id,
        "duration_sec": round(shot.duration_sec, 3),
        "environment": shot.environment,
        "env_seed": shot.env_seed,
        "lighting": shot.lighting,
        "time_of_day": shot.time_of_day,
        "aspect_mode": shot.aspect_mode,
        "characters": [c.model_dump() for c in shot.characters],
        "camera": shot.camera.model_dump(),
        "effects": [e.model_dump() for e in shot.effects],
        "crowd": shot.crowd.model_dump(),
        "vehicles": [v.model_dump() for v in shot.vehicles],
        "animals": [a.model_dump() for a in shot.animals],
        "dialogue_speaker": shot.dialogue_speaker,
        "dialogue_text": shot.dialogue_text,
        "w": width,
        "h": height,
        "fps": fps,
    }
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class MachinimaShotCompiler:
    """Compiles multi-scene storyboards into frame-accurate V3 shot manifests."""

    def __init__(
        self,
        cfg: AppConfig,
        tts: TTSEngine,
        registry: CapabilityRegistry,
        story_bible: StoryBible | None = None,
    ) -> None:
        self.cfg = cfg
        self.tts = tts
        self.registry = registry
        self.story_bible = story_bible or StoryBible()
        self.logger = get_logger("voxelriot.shot_compiler")

    def compile_episode(
        self,
        draft: dict[str, Any],
        episode_id: str,
        width: int = 720,
        height: int = 960,
        fps: int = 60,
        aspect_mode: str = "3:4",
        split_long_shots: bool = True,
        max_visual_shot_sec: float = 3.1,
    ) -> EpisodeManifestV3:
        """Resolve asset gaps, synthesize narration/dialogue audio first, measure durations, and lock shot timings."""
        gaps: list[str] = []
        title = str(draft.get("title", "Untitled Blockheads Episode"))
        category = str(draft.get("category", "school_comedy"))
        story_mode = str(draft.get("story_mode", "narration_machinima"))
        raw_scenes: list[dict[str, Any]] = list(draft.get("scenes", []))

        compiled_scenes: list[SceneSpec] = []
        all_shots: list[ShotSpec] = []
        cursor_sec = 0.0
        shot_counter = 1

        for s_idx, raw_scene in enumerate(raw_scenes):
            env_req = str(raw_scene.get("environment", "classroom"))
            env_id, env_warn = self.registry.resolve_gap("environment", env_req, default="classroom")
            if env_warn:
                gaps.append(f"scene_{s_idx+1}: {env_warn}")

            env_seed = int(raw_scene.get("env_seed") or self.story_bible.canonical_seed_for(env_id))
            scene_lighting = str(raw_scene.get("lighting", "bright_comedy"))
            time_of_day = str(raw_scene.get("time_of_day", "daytime"))
            scene_id = str(raw_scene.get("scene_id", f"scene_{s_idx+1:02d}"))
            scene_title = str(raw_scene.get("title", env_id.replace("_", " ").title()))

            scene_shots: list[ShotSpec] = []
            for b_idx, raw_shot in enumerate(raw_scene.get("shots", [])):
                shot_id = str(raw_shot.get("shot_id", f"shot_{shot_counter:03d}"))
                shot_env_req = str(raw_shot.get("environment", env_id))
                shot_env, se_warn = self.registry.resolve_gap("environment", shot_env_req, default=env_id)
                if se_warn:
                    gaps.append(f"{shot_id}: {se_warn}")
                shot_seed = self.story_bible.canonical_seed_for(shot_env)

                narr_text = str(raw_shot.get("narration", raw_shot.get("narration_text", ""))).strip()
                dial_speaker = str(raw_shot.get("dialogue_speaker", "")).strip()
                dial_text = str(raw_shot.get("dialogue_text", "")).strip()

                # Synthesize spoken audio FIRST so animation timing locks to exact measured length
                audio_path = ""
                audio_dur = 0.0
                visemes: list[dict[str, Any]] = []
                word_timings: list[dict[str, Any]] = []

                spoken_actor = dial_speaker if (dial_speaker and dial_text) else ("narrator" if narr_text else "")
                spoken_line = dial_text if (dial_speaker and dial_text) else narr_text
                if spoken_actor and spoken_line:
                    tts_res = self.tts.synthesize(spoken_actor, spoken_line, fps=fps)
                    audio_path = str(tts_res.audio_path)
                    audio_dur = float(tts_res.duration_sec)
                    visemes = [v.model_dump() for v in tts_res.viseme_frames]
                    word_timings = [w.model_dump() for w in tts_res.word_timings]

                base_target_dur = float(raw_shot.get("duration_sec", raw_shot.get("duration", 2.0)))
                pause_pad = float(raw_shot.get("pause_after_sec", 0.22))
                locked_dur = round(max(1.2, base_target_dur, audio_dur + pause_pad if audio_dur > 0 else base_target_dur), 3)

                # Validate & build character tracks
                char_tracks: list[ShotCharacterTrack] = []
                raw_chars = raw_shot.get("characters", [])
                for c_idx, rc in enumerate(raw_chars):
                    cid = str(rc.get("id", "benny"))
                    if cid not in self.cfg.characters:
                        gaps.append(f"{shot_id}: Unknown character '{cid}', mapped -> 'benny'")
                        cid = "benny"
                    anim_req = str(rc.get("animation", "idle"))
                    anim_res, a_warn = self.registry.resolve_gap("animation", anim_req, default="conversation_gesture")
                    if a_warn:
                        gaps.append(f"{shot_id}/{cid}: {a_warn}")

                    expr_req = str(rc.get("expression", "neutral"))
                    expr_res, ex_warn = self.registry.resolve_gap("expression", expr_req, default="neutral")
                    if ex_warn:
                        gaps.append(f"{shot_id}/{cid}: {ex_warn}")

                    tf_req = str(rc.get("transformation", "none"))
                    tf_res, tf_warn = self.registry.resolve_gap("transformation", tf_req, default="none")
                    if tf_warn:
                        gaps.append(f"{shot_id}/{cid}: {tf_warn}")

                    prop_req = str(rc.get("held_prop", "")).strip()
                    prop_res = ""
                    if prop_req:
                        prop_res, p_warn = self.registry.resolve_gap("prop", prop_req, default="phone")
                        if p_warn:
                            gaps.append(f"{shot_id}/{cid}: {p_warn}")

                    default_pos = [[-1.15, 0.0, 0.45], [0.0, 0.0, 0.35], [1.15, 0.0, 0.45]][c_idx % 3]
                    char_tracks.append(
                        ShotCharacterTrack(
                            id=cid,
                            position=list(rc.get("position", default_pos)),
                            yaw_deg=float(rc.get("yaw_deg", 180.0)),
                            animation=anim_res,
                            intensity=float(rc.get("intensity", 1.0)),
                            expression=expr_res,
                            expression_intensity=float(rc.get("expression_intensity", 1.0)),
                            transformation=tf_res,
                            transform_color=str(rc.get("transform_color", "")),
                            held_prop=prop_res,
                            target_character=str(rc.get("target_character", "")),
                            target_position=rc.get("target_position"),
                            listener_gesture=str(rc.get("listener_gesture", "")),
                        )
                    )

                # Narration rule: never leave an entire narrated beat with all characters passively idle!
                if narr_text and char_tracks and all(c.animation == "idle" for c in char_tracks):
                    char_tracks[0].animation = "explain" if char_tracks[0].expression in ("neutral", "happy", "smile") else "panic"
                    gaps.append(f"{shot_id}: Upgraded static idle during narration -> '{char_tracks[0].animation}'")

                # Validate VFX tracks
                vfx_list: list[ShotVfxTrack] = []
                for rv in raw_shot.get("effects", []):
                    vt, v_warn = self.registry.resolve_gap("vfx", str(rv.get("type", "none")), default="sparkle_pop")
                    if v_warn:
                        gaps.append(f"{shot_id}: {v_warn}")
                    vfx_list.append(
                        ShotVfxTrack(
                            type=vt,
                            target=str(rv.get("target", char_tracks[0].id if char_tracks else "")),
                            start=float(rv.get("start", 0.0)),
                            duration=min(locked_dur, float(rv.get("duration", locked_dur))),
                            color=str(rv.get("color", "")),
                            scale=float(rv.get("scale", 1.0)),
                            position=rv.get("position"),
                        )
                    )

                # Validate Crowd, Vehicles, Animals
                raw_crowd = raw_shot.get("crowd", {})
                c_beh, cb_warn = self.registry.resolve_gap("crowd_behavior", str(raw_crowd.get("behavior", "watching")), default="watching")
                if raw_crowd and cb_warn:
                    gaps.append(f"{shot_id}: {cb_warn}")
                crowd_spec = ShotCrowdSpec(
                    count=int(raw_crowd.get("count", 0)),
                    layout=str(raw_crowd.get("layout", "")),
                    behavior=c_beh,
                )

                veh_specs: list[ShotVehicleSpec] = []
                for rveh in raw_shot.get("vehicles", []):
                    vid, vw = self.registry.resolve_gap("vehicle", str(rveh.get("vehicle_id", "car")), default="car")
                    if vw:
                        gaps.append(f"{shot_id}: {vw}")
                    veh_specs.append(
                        ShotVehicleSpec(
                            vehicle_id=vid,
                            color=str(rveh.get("color", "")),
                            position=list(rveh.get("position", [-2.6, 0.0, 2.0])),
                            end_position=rveh.get("end_position"),
                            yaw_deg=float(rveh.get("yaw_deg", 90.0)),
                        )
                    )

                anim_specs: list[ShotAnimalSpec] = []
                for ran in raw_shot.get("animals", []):
                    aid, aw = self.registry.resolve_gap("animal", str(ran.get("animal_id", "dog")), default="dog")
                    if aw:
                        gaps.append(f"{shot_id}: {aw}")
                    anim_specs.append(
                        ShotAnimalSpec(
                            animal_id=aid,
                            position=list(ran.get("position", [1.5, 0.0, 0.8])),
                            yaw_deg=float(ran.get("yaw_deg", 180.0)),
                            animation=str(ran.get("animation", "idle")),
                        )
                    )

                raw_cam = raw_shot.get("camera", {})
                cam_type = str(raw_cam.get("type", raw_cam.get("shot_type", "medium_wide")))
                cam_spec = ShotCameraSpec(
                    shot_type=cam_type,
                    target_character=str(raw_cam.get("target", raw_cam.get("target_character", char_tracks[0].id if char_tracks else ""))),
                    secondary_character=str(raw_cam.get("secondary_character", "")),
                    movement=str(raw_cam.get("movement", "cut")),
                    fov_deg=float(raw_cam.get("fov_deg", 52.0)),
                    dutch_deg=float(raw_cam.get("dutch_deg", 0.0)),
                    shake_intensity=float(raw_cam.get("shake_intensity", 0.0)),
                    dof_enabled=bool(raw_cam.get("dof_enabled", False)),
                    zoom_factor=float(raw_cam.get("zoom_factor", 1.0)),
                )

                start_sec = round(cursor_sec, 3)
                end_sec = round(start_sec + locked_dur, 3)
                cursor_sec = end_sec

                # Split long (> max_visual_shot_sec) beats into crisp A/B camera cuts (~1.8-3.0s each)
                # while keeping the underlying synthesized voice line continuous across shots!
                num_cuts = 2 if (split_long_shots and locked_dur > max_visual_shot_sec) else 1
                sub_dur_base = round(locked_dur / float(num_cuts), 3)
                sub_cursor = start_sec

                for cut_i in range(num_cuts):
                    sub_id = shot_id if num_cuts == 1 else f"{shot_id}_{chr(ord('a') + cut_i)}"
                    sub_dur = round((end_sec - sub_cursor) if cut_i == num_cuts - 1 else sub_dur_base, 3)
                    sub_start = round(sub_cursor, 3)
                    sub_end = round(sub_start + sub_dur, 3)
                    sub_cursor = sub_end

                    cut_cam = cam_spec.model_copy(deep=True)
                    cut_chars = [c.model_copy(deep=True) for c in char_tracks]
                    if num_cuts == 2 and cut_i == 1:
                        # Cut B switches to reaction or closer punch framing for crisp visual pacing
                        if cut_cam.shot_type in ("wide_shot", "establishing_shot", "medium_wide"):
                            cut_cam.shot_type = "close_up" if cut_chars else cut_cam.shot_type
                            if len(cut_chars) > 1 and not dial_speaker:
                                cut_cam.target_character = cut_chars[1].id
                        elif cut_cam.shot_type == "close_up":
                            cut_cam.shot_type = "reaction_shot" if len(cut_chars) > 1 else "medium_shot"
                            if len(cut_chars) > 1:
                                cut_cam.target_character = cut_chars[1].id
                        else:
                            cut_cam.shot_type = "push_in"

                    cut_vfx = []
                    for e in vfx_list:
                        local_offset = sub_start - start_sec
                        if e.start + e.duration > local_offset and e.start < local_offset + sub_dur:
                            new_s = max(0.0, e.start - local_offset)
                            new_d = min(sub_dur - new_s, (e.start + e.duration) - max(e.start, local_offset))
                            if new_d > 0.05:
                                cut_vfx.append(
                                    ShotVfxTrack(
                                        type=e.type,
                                        target=e.target,
                                        start=round(new_s, 3),
                                        duration=round(new_d, 3),
                                        color=e.color,
                                        scale=e.scale,
                                        position=e.position,
                                    )
                                )

                    frame_off = int(round((sub_start - start_sec) * float(fps)))
                    frame_end = int(round((sub_end - start_sec) * float(fps)))
                    sub_visemes = visemes[frame_off:frame_end] if visemes else []

                    shot_obj = ShotSpec(
                        shot_id=sub_id,
                        scene_id=scene_id,
                        beat_index=shot_counter - 1,
                        narrative_purpose=str(raw_shot.get("purpose", "story_beat")),
                        start_sec=sub_start,
                        end_sec=sub_end,
                        duration_sec=sub_dur,
                        environment=shot_env,
                        env_seed=shot_seed,
                        lighting=str(raw_shot.get("lighting", scene_lighting)),
                        time_of_day=str(raw_shot.get("time_of_day", time_of_day)),
                        transition=str(raw_shot.get("transition", "cut")),
                        aspect_mode=aspect_mode,
                        narration_text=narr_text if cut_i == 0 else "",
                        dialogue_speaker=dial_speaker,
                        dialogue_text=dial_text if (cut_i == 0 or sub_visemes) else "",
                        audio_path=audio_path if cut_i == 0 else "",
                        audio_duration_sec=round(audio_dur, 3) if cut_i == 0 else 0.0,
                        viseme_frames=sub_visemes,
                        word_timings=word_timings if cut_i == 0 else [],
                        sfx=str(raw_shot.get("sfx", "")) if cut_i == 0 else "",
                        sfx_start=float(raw_shot.get("sfx_start", 0.1)),
                        characters=cut_chars,
                        camera=cut_cam,
                        effects=cut_vfx,
                        crowd=crowd_spec,
                        vehicles=veh_specs,
                        animals=anim_specs,
                        render_seed=shot_seed + shot_counter,
                    )
                    shot_obj.shot_hash = compute_shot_hash(shot_obj, width=width, height=height, fps=fps)
                    scene_shots.append(shot_obj)
                    all_shots.append(shot_obj)
                    shot_counter += 1

            compiled_scenes.append(
                SceneSpec(
                    scene_id=scene_id,
                    title=scene_title,
                    environment=env_id,
                    env_seed=env_seed,
                    lighting=scene_lighting,
                    time_of_day=time_of_day,
                    shots=scene_shots,
                )
            )

        manifest = EpisodeManifestV3(
            episode_id=episode_id,
            title=title,
            category=category,
            story_mode=story_mode,
            aspect_mode=aspect_mode,
            fps=fps,
            width=width,
            height=height,
            total_duration_sec=round(cursor_sec, 3),
            scenes=compiled_scenes,
            shots=all_shots,
            asset_gaps_resolved=gaps,
            metadata=dict(draft.get("metadata", {})),
        )
        self.logger.info(
            "Compiled V3 episode '%s': %d scenes, %d shots, %.2fs total, %d gaps auto-resolved",
            title,
            len(compiled_scenes),
            len(all_shots),
            manifest.total_duration_sec,
            len(gaps),
        )
        return manifest
