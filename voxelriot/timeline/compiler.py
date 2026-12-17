"""Deterministic timeline compiler converting draft episodes into frame-accurate manifests."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from voxelriot.audio.sfx import SFXLibrary
from voxelriot.audio.tts import TTSEngine
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.timeline.schema import (
    ANIMATION_IDS,
    CAMERA_SHOTS,
    EXPRESSION_IDS,
    LIGHTING_PRESETS,
    SFX_IDS,
    TRANSITION_IDS,
    VFX_IDS,
    AnimationKeyframe,
    AudioSfxCue,
    CompiledCharacterSetup,
    CompiledDialogueLine,
    CompiledManifest,
    EpisodeDraftTimeline,
    ExpressionKeyframe,
    CameraKeyframe,
    LightingKeyframe,
    TransitionCue,
    VfxCue,
)
from voxelriot.utils.logging import get_logger


class TimelineCompilationError(ValueError):
    """Raised when a draft timeline references invalid assets, actions, or timestamps."""


class TimelineCompiler:
    """Validates draft timelines, synthesizes dialogue audio, resolves timing, and emits CompiledManifest."""

    def __init__(
        self,
        cfg: AppConfig,
        repo: Repository | None = None,
        tts: TTSEngine | None = None,
        sfx: SFXLibrary | None = None,
    ) -> None:
        self.cfg = cfg
        self.repo = repo
        self.tts = tts or TTSEngine(cfg, repo=repo)
        self.sfx = sfx or SFXLibrary(cfg, repo=repo)
        self.logger = get_logger("voxelriot.timeline.compiler")

    def validate_draft(self, draft: EpisodeDraftTimeline) -> None:
        """Strictly reject unsupported characters, environments, animations, expressions, cameras, or VFX."""
        if draft.environment not in self.cfg.environments:
            raise TimelineCompilationError(f"Unsupported environment ID: '{draft.environment}'")

        if len(set(draft.characters)) != len(draft.characters):
            raise TimelineCompilationError("Duplicate character IDs in episode characters list")

        for cid in draft.characters:
            if cid not in self.cfg.characters:
                raise TimelineCompilationError(f"Unsupported character ID: '{cid}'")

        valid_chars = set(draft.characters)
        for idx, ev in enumerate(draft.events):
            if ev.character and ev.character not in valid_chars:
                raise TimelineCompilationError(
                    f"Event {idx}: character '{ev.character}' is not cast in episode {draft.characters}"
                )
            if ev.target_character and ev.target_character not in valid_chars:
                raise TimelineCompilationError(
                    f"Event {idx}: target_character '{ev.target_character}' is not cast in episode"
                )
            if ev.animation and ev.animation not in ANIMATION_IDS:
                raise TimelineCompilationError(f"Event {idx}: unsupported animation '{ev.animation}'")
            if ev.expression and ev.expression not in EXPRESSION_IDS:
                raise TimelineCompilationError(f"Event {idx}: unsupported expression '{ev.expression}'")
            if ev.camera and ev.camera not in CAMERA_SHOTS:
                raise TimelineCompilationError(f"Event {idx}: unsupported camera '{ev.camera}'")
            if ev.sound and ev.sound not in SFX_IDS:
                raise TimelineCompilationError(f"Event {idx}: unsupported sound '{ev.sound}'")
            if ev.vfx and ev.vfx not in VFX_IDS:
                raise TimelineCompilationError(f"Event {idx}: unsupported VFX '{ev.vfx}'")
            if ev.lighting and ev.lighting not in LIGHTING_PRESETS:
                raise TimelineCompilationError(f"Event {idx}: unsupported lighting '{ev.lighting}'")
            if ev.transition and ev.transition not in TRANSITION_IDS:
                raise TimelineCompilationError(f"Event {idx}: unsupported transition '{ev.transition}'")

    def compile(
        self,
        draft: EpisodeDraftTimeline,
        preview: bool = False,
        output_manifest_path: Path | None = None,
    ) -> CompiledManifest:
        """Compile validated draft timeline into a deterministic frame-accurate production manifest."""
        self.validate_draft(draft)
        self.sfx.ensure_all_generated()

        fps = self.cfg.video.preview_fps if preview else self.cfg.video.fps
        width = self.cfg.video.preview_width if preview else self.cfg.video.width
        height = self.cfg.video.preview_height if preview else self.cfg.video.height
        env_def = self.cfg.environments[draft.environment]

        # 1. Assign non-colliding spawn points & facing yaw toward stage center.
        spawn_order = ["desk_left", "desk_right", "front_center", "back_center", "doorway"]
        char_setups: list[CompiledCharacterSetup] = []
        for idx, cid in enumerate(draft.characters):
            cdef = self.cfg.characters[cid]
            # Authority characters naturally stand at front_center when available.
            if cdef.role == "strict_authority" and "front_center" in env_def.spawn_points:
                sp_name = "front_center"
            else:
                sp_name = spawn_order[idx % len(spawn_order)]
                while any(cs.spawn_point == sp_name for cs in char_setups) and len(env_def.spawn_points) > len(char_setups):
                    idx_alt = (spawn_order.index(sp_name) + 1) % len(spawn_order)
                    sp_name = spawn_order[idx_alt]

            pos = list(env_def.spawn_points.get(sp_name, [float(idx - 1) * 1.3, 0.0, 0.0]))
            # Face toward (0, 0, -0.5) by default so faces point into the scene (-Z local forward)
            dx = 0.0 - pos[0]
            dz = -0.5 - pos[2]
            yaw_deg = math.degrees(math.atan2(-dx, -dz)) if (abs(dx) > 0.05 or abs(dz) > 0.05) else 0.0

            char_setups.append(
                CompiledCharacterSetup(
                    id=cid,
                    display_name=cdef.display_name,
                    spawn_point=sp_name,
                    position=pos,
                    yaw_deg=round(yaw_deg, 1),
                    appearance=cdef.appearance.model_dump(),
                    caption_color=cdef.caption_color,
                )
            )

        # 2. Sort draft events chronologically and resolve speech timing + overlaps.
        sorted_events = sorted(draft.events, key=lambda e: e.time)
        anim_tracks: list[AnimationKeyframe] = []
        expr_tracks: list[ExpressionKeyframe] = []
        dialogue_tracks: list[CompiledDialogueLine] = []
        camera_tracks: list[CameraKeyframe] = []
        audio_tracks: list[AudioSfxCue] = []
        lighting_tracks: list[LightingKeyframe] = []
        vfx_tracks: list[VfxCue] = []
        transitions: list[TransitionCue] = [TransitionCue(time_sec=0.0, transition_type="fade_in", duration_sec=0.28)]

        cursor_sec = 0.0
        last_dialogue_end = 0.0
        char_anim_end: dict[str, float] = {}
        char_expr_end: dict[str, float] = {}

        for idx, ev in enumerate(sorted_events):
            start_sec = max(ev.time, cursor_sec)
            actor = ev.character or draft.characters[0]

            speech_dur = 0.0
            if ev.dialogue and ev.dialogue.strip():
                # Ensure clean gap between consecutive dialogue speakers.
                start_sec = max(start_sec, last_dialogue_end + (0.18 if idx > 0 else 0.15))
                tts_res = self.tts.synthesize(actor, ev.dialogue.strip(), fps=fps)
                speech_dur = tts_res.duration_sec
                line_end = round(start_sec + speech_dur, 3)
                cdef = self.cfg.characters[actor]
                dialogue_tracks.append(
                    CompiledDialogueLine(
                        line_id=f"{draft.episode_id}_line_{len(dialogue_tracks):02d}",
                        start_sec=round(start_sec, 3),
                        end_sec=line_end,
                        character=actor,
                        text=ev.dialogue.strip(),
                        caption_color=cdef.caption_color,
                        audio_path=str(tts_res.audio_path),
                        lip_sync_frames=tts_res.lip_sync_frames,
                        word_timings=tts_res.word_timings,
                    )
                )
                last_dialogue_end = line_end

            beat_dur = ev.duration if ev.duration is not None else max(1.8, speech_dur + ev.pause_after_sec)
            beat_dur = max(beat_dur, speech_dur + 0.15)
            end_sec = round(start_sec + beat_dur, 3)

            # Prevent overlapping animation state on the same character by clamping start
            if ev.animation:
                anim_start = max(start_sec, char_anim_end.get(actor, 0.0))
                if anim_start < end_sec:
                    anim_tracks.append(
                        AnimationKeyframe(
                            start_sec=round(anim_start, 3),
                            end_sec=end_sec,
                            character=actor,
                            animation=ev.animation,
                            target_character=ev.target_character,
                            target_position=ev.target_position,
                        )
                    )
                    char_anim_end[actor] = end_sec

            if ev.expression:
                expr_start = max(start_sec, char_expr_end.get(actor, 0.0))
                if expr_start < end_sec:
                    expr_tracks.append(
                        ExpressionKeyframe(
                            start_sec=round(expr_start, 3),
                            end_sec=end_sec,
                            character=actor,
                            expression=ev.expression,
                        )
                    )
                    char_expr_end[actor] = end_sec

            cam_shot = ev.camera or ("wide_shot" if idx == 0 else "medium_shot")
            cam_target = ev.camera_target or actor
            if camera_tracks and camera_tracks[-1].end_sec > start_sec:
                camera_tracks[-1].end_sec = round(start_sec, 3)
            camera_tracks.append(
                CameraKeyframe(
                    start_sec=round(start_sec, 3),
                    end_sec=end_sec,
                    shot_type=cam_shot,
                    target_character=cam_target,
                    secondary_character=ev.target_character,
                    transition=ev.transition or "cut",
                    shake_intensity=0.08 if cam_shot == "camera_shake" else 0.0,
                    dutch_deg=14.0 if cam_shot == "dutch_angle" else 0.0,
                )
            )

            if ev.sound:
                sfx_path = self.sfx.resolve(ev.sound)
                audio_tracks.append(
                    AudioSfxCue(
                        start_sec=round(start_sec, 3),
                        duration_sec=0.8,
                        sound_id=ev.sound,
                        audio_path=str(sfx_path),
                        volume_db=-5.0,
                    )
                )

            if ev.vfx and ev.vfx != "none":
                vfx_tracks.append(
                    VfxCue(
                        start_sec=round(start_sec, 3),
                        end_sec=round(min(end_sec, start_sec + 1.8), 3),
                        vfx_type=ev.vfx,
                        target_character=actor,
                    )
                )

            if ev.lighting:
                lighting_tracks.append(
                    LightingKeyframe(
                        start_sec=round(start_sec, 3),
                        end_sec=end_sec,
                        preset=ev.lighting,
                        ambient_energy=env_def.ambient_energy,
                        key_energy=env_def.key_light_energy,
                    )
                )

            if ev.transition and ev.transition != "cut":
                transitions.append(
                    TransitionCue(
                        time_sec=round(start_sec, 3),
                        transition_type=ev.transition,  # type: ignore[arg-type]
                        duration_sec=0.25,
                    )
                )

            # Next event starts after speech finishes (or mid-beat for non-dialogue reactions).
            cursor_sec = round(max(last_dialogue_end + 0.12, start_sec + 0.9), 3)

        # Ensure subtle ambient room tone bed across episode
        total_duration = round(
            max(
                [last_dialogue_end + 0.8]
                + [a.end_sec for a in anim_tracks]
                + [c.end_sec for c in camera_tracks]
                + [12.0]
            ),
            3,
        )
        transitions.append(
            TransitionCue(
                time_sec=round(max(0.0, total_duration - 0.32), 3),
                transition_type="fade_out",
                duration_sec=0.32,
            )
        )
        amb_path = self.sfx.resolve("room_ambience")
        audio_tracks.append(
            AudioSfxCue(
                start_sec=0.0,
                duration_sec=total_duration,
                sound_id="room_ambience",
                audio_path=str(amb_path),
                volume_db=-24.0,
            )
        )

        # Fill gaps in camera track so every frame has an explicit shot
        camera_tracks = self._fill_camera_gaps(camera_tracks, total_duration, draft.characters[0])
        total_frames = max(1, int(math.ceil(total_duration * fps)))

        manifest = CompiledManifest(
            episode_id=draft.episode_id,
            title=draft.title,
            category=draft.category,
            environment=draft.environment,
            environment_config=env_def.model_dump(),
            random_seed=draft.random_seed,
            fps=fps,
            width=width,
            height=height,
            total_duration_sec=total_duration,
            total_frames=total_frames,
            characters=char_setups,
            props=draft.props,
            animation_tracks=anim_tracks,
            expression_tracks=expr_tracks,
            dialogue_tracks=dialogue_tracks,
            camera_tracks=camera_tracks,
            audio_tracks=audio_tracks,
            lighting_tracks=lighting_tracks,
            vfx_tracks=vfx_tracks,
            transitions=transitions,
            metadata=draft.metadata,
        )

        manifest_json_str = manifest.model_dump_json(indent=2)
        manifest_hash = hashlib.sha256(manifest_json_str.encode("utf-8")).hexdigest()

        if output_manifest_path is not None:
            output_manifest_path.parent.mkdir(parents=True, exist_ok=True)
            output_manifest_path.write_text(manifest_json_str, encoding="utf-8")

        if self.repo is not None:
            if self.repo.get_episode(manifest.episode_id) is None:
                self.repo.upsert_episode(
                    manifest.episode_id,
                    title=manifest.title,
                    category=manifest.category,
                    environment_id=manifest.environment,
                    characters_json=[c.id for c in manifest.characters],
                    random_seed=manifest.random_seed,
                    duration_sec=manifest.total_duration_sec,
                    status="compiled",
                )
            self.repo.save_manifest(
                episode_id=manifest.episode_id,
                manifest_json=json.loads(manifest_json_str),
                manifest_hash=manifest_hash,
                total_duration_sec=manifest.total_duration_sec,
                schema_version=manifest.schema_version,
            )

        self.logger.info(
            "timeline_compiled",
            episode_id=manifest.episode_id,
            duration_sec=manifest.total_duration_sec,
            total_frames=manifest.total_frames,
            dialogue_lines=len(manifest.dialogue_tracks),
        )
        return manifest

    @staticmethod
    def _fill_camera_gaps(
        tracks: list[CameraKeyframe],
        total_duration: float,
        fallback_char: str,
    ) -> list[CameraKeyframe]:
        if not tracks:
            return [
                CameraKeyframe(
                    start_sec=0.0,
                    end_sec=total_duration,
                    shot_type="wide_shot",
                    target_character=fallback_char,
                )
            ]
        ordered = sorted(tracks, key=lambda c: c.start_sec)
        filled: list[CameraKeyframe] = []
        cursor = 0.0
        for cam in ordered:
            if cam.start_sec > cursor + 0.05:
                filled.append(
                    CameraKeyframe(
                        start_sec=round(cursor, 3),
                        end_sec=round(cam.start_sec, 3),
                        shot_type="wide_shot",
                        target_character=cam.target_character or fallback_char,
                    )
                )
            filled.append(cam)
            cursor = max(cursor, cam.end_sec)
        if cursor < total_duration - 0.05:
            filled.append(
                CameraKeyframe(
                    start_sec=round(cursor, 3),
                    end_sec=round(total_duration, 3),
                    shot_type="wide_shot",
                    target_character=fallback_char,
                )
            )
        return filled
