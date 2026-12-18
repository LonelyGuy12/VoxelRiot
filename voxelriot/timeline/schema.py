"""Strict versioned Pydantic schemas for VoxelRiot stories, timelines, and manifests."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from voxelriot.assets.registry import (
    ANIMATION_LIBRARY,
    EXPRESSION_IDS as REG_EXPRESSION_IDS,
    TRANSFORMATION_IDS as REG_TRANSFORMATION_IDS,
    VFX_REGISTRY,
)

SCHEMA_VERSION = "3.0"

DURATION_PRESETS: dict[str, tuple[int, int]] = {
    "micro": (15, 25),
    "standard": (30, 60),
    "extended": (60, 120),
    "machinima": (90, 150),
}

ANIMATION_IDS: tuple[str, ...] = tuple(dict.fromkeys(list(ANIMATION_LIBRARY) + [
    "conversation_gesture",
    "chase",
    "slow_turn",
    "stare_disbelief",
    "recoil_shock",
    "victory_dance",
    "dramatic_collapse",
]))

EXPRESSION_IDS: tuple[str, ...] = REG_EXPRESSION_IDS
TRANSFORMATION_IDS: tuple[str, ...] = REG_TRANSFORMATION_IDS

CAMERA_SHOTS: tuple[str, ...] = (
    "establishing_shot",
    "wide_shot",
    "medium_wide",
    "two_shot",
    "medium_shot",
    "close_up",
    "extreme_close_up",
    "over_the_shoulder",
    "overhead_shot",
    "low_angle",
    "high_angle",
    "character_tracking",
    "dolly",
    "push_in",
    "pull_out",
    "orbit_shot",
    "pan",
    "tilt",
    "whip_pan",
    "dramatic_zoom",
    "snap_zoom",
    "crash_zoom",
    "camera_shake",
    "dutch_angle",
    "reaction_shot",
    "focus_pull",
)

SFX_IDS: tuple[str, ...] = (
    "cartoon_impact",
    "dramatic_sting",
    "footstep",
    "door_open",
    "door_slam",
    "falling_whistle",
    "surprise_boing",
    "awkward_silence",
    "notification_ding",
    "whoosh",
    "cartoon_explosion",
    "glitch_zap",
    "room_ambience",
    "chuckle_pop",
    "creaky_door",
    "thunder_rumble",
    "outdoor_wind",
    "music_comedy_bed",
    "music_spooky_bed",
    "power_up_charge",
    "electric_crack",
    "wifi_connect_chime",
    "crowd_gasp",
    "crowd_cheer",
    "crowd_clap",
    "transformation_whoosh",
    "sparkle_chime",
)

VFX_IDS: tuple[str, ...] = tuple(dict.fromkeys(list(VFX_REGISTRY) + [
    "glitch_burst",
    "sweat_drop",
    "question_pop",
    "dust_puff",
    "impact_stars",
    "light_flash",
    "spooky_mist",
]))

TRANSITION_IDS: tuple[str, ...] = (
    "cut",
    "fade_in",
    "fade_out",
    "whip_pan",
    "glitch_cut",
)

LIGHTING_PRESETS: tuple[str, ...] = (
    "normal",
    "bright_comedy",
    "cozy_indoor",
    "daylight",
    "nighttime",
    "horror_comedy",
    "dramatic_confrontation",
    "dramatic_dim",
    "emotional",
    "dream_sequence",
    "sci_fi",
    "alarm_red",
    "spotlight",
    "glitch_neon",
    "warm_sunset",
)

STORY_CATEGORIES: tuple[str, ...] = (
    "school_comedy",
    "friendship_comedy",
    "gaming_comedy",
    "family_comedy",
    "supernatural_comedy",
    "workplace_comedy",
    "absurd_situation",
    "horror_comedy",
    "everyday_relatable",
    "misunderstanding",
    "unexpected_betrayal",
    "ridiculous_challenges",
    "chaotic_adventures",
    "plot_twist",
)

STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "cartoon_comedy": {
        "style_id": "cartoon_comedy",
        "saturation": 1.12,
        "contrast": 1.06,
        "warmth": 1.04,
        "bloom_intensity": 0.14,
        "vignette_intensity": 0.12,
        "rim_energy": 0.85,
        "ssao_intensity": 0.65,
    },
    "cozy_slice": {
        "style_id": "cozy_slice",
        "saturation": 1.05,
        "contrast": 1.02,
        "warmth": 1.12,
        "bloom_intensity": 0.18,
        "vignette_intensity": 0.16,
        "rim_energy": 0.75,
        "ssao_intensity": 0.7,
    },
    "spooky_cartoons": {
        "style_id": "spooky_cartoons",
        "saturation": 0.96,
        "contrast": 1.15,
        "warmth": 0.88,
        "bloom_intensity": 0.24,
        "vignette_intensity": 0.34,
        "rim_energy": 1.15,
        "ssao_intensity": 0.85,
    },
    "high_chaos": {
        "style_id": "high_chaos",
        "saturation": 1.18,
        "contrast": 1.1,
        "warmth": 1.0,
        "bloom_intensity": 0.2,
        "vignette_intensity": 0.18,
        "rim_energy": 1.05,
        "ssao_intensity": 0.7,
    },
}


class PropPlacement(BaseModel):
    prop_id: str = Field(..., min_length=1, max_length=64)
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)
    rotation_deg: float = 0.0


class ListenerReactionDraft(BaseModel):
    character: str
    expression: str = "wide_eyed"
    gesture: str = "idle"
    intensity: float = Field(default=0.8, ge=0.0, le=1.0)


class TimelineEventDraft(BaseModel):
    """Single timeline beat produced by AI Director or authored manually."""

    time: float = Field(..., ge=0.0, le=150.0)
    duration: float | None = Field(default=None, gt=0.1, le=30.0)
    character: str | None = None
    animation: str | None = None
    expression: str | None = None
    dialogue: str | None = Field(default=None, max_length=260)
    emotion: str | None = None
    camera: str | None = None
    camera_target: str | None = None
    sound: str | None = None
    vfx: str | None = None
    lighting: str | None = None
    transition: str | None = None
    target_character: str | None = None
    target_position: list[float] | None = Field(default=None, min_length=3, max_length=3)
    pause_after_sec: float = Field(default=0.25, ge=0.0, le=5.0)
    intensity: float = Field(default=1.0, ge=0.2, le=1.5)
    camera_fov: float | None = Field(default=None, ge=25.0, le=85.0)
    dutch_deg: float = Field(default=0.0, ge=-25.0, le=25.0)
    zoom_factor: float = Field(default=1.0, ge=0.7, le=1.8)
    listener_reactions: list[ListenerReactionDraft] = Field(default_factory=list)


class EpisodeDraftTimeline(BaseModel):
    """Validated uncompiled timeline (supports both `events` and `timeline` keys)."""

    schema_version: str = SCHEMA_VERSION
    episode_id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=160)
    category: str = "school_comedy"
    environment: str = "classroom"
    duration_preset: str = "standard"
    style_preset: str = "cartoon_comedy"
    intended_duration_sec: float = Field(default=32.0, ge=8.0, le=150.0)
    random_seed: int = Field(default=42, ge=0, le=2_147_483_647)
    characters: list[str] = Field(..., min_length=1, max_length=5)
    props: list[PropPlacement] = Field(default_factory=list)
    events: list[TimelineEventDraft] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _normalize_timeline_alias(cls, data: Any) -> Any:
        if isinstance(data, dict):
            copied = dict(data)
            if "events" not in copied and "timeline" in copied:
                copied["events"] = copied.pop("timeline")
            return copied
        return data

    @model_validator(mode="after")
    def _validate_events_nonempty(self) -> EpisodeDraftTimeline:
        if not self.events:
            raise ValueError("EpisodeDraftTimeline requires at least one timeline event")
        return self


class WordTiming(BaseModel):
    word: str
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)


class VisemeFrame(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    shape: Literal["rest", "AA", "EE", "OO", "FV", "L", "M"] = "rest"
    openness: float = Field(default=0.5, ge=0.0, le=1.0)


class CompiledCharacterSetup(BaseModel):
    id: str
    display_name: str
    spawn_point: str
    position: list[float] = Field(..., min_length=3, max_length=3)
    yaw_deg: float = 0.0
    clothing_variation: str | None = None
    appearance: dict[str, Any] = Field(default_factory=dict)
    caption_color: str = "#FFFFFF"


class AnimationKeyframe(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    character: str
    animation: str
    target_character: str | None = None
    target_position: list[float] | None = None
    speed: float = 1.0
    intensity: float = Field(default=1.0, ge=0.2, le=1.5)
    layer: str = "full"  # full | upper_body | additive


class ExpressionKeyframe(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    character: str
    expression: str
    intensity: float = Field(default=1.0, ge=0.0, le=1.0)


class ReactionKeyframe(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    character: str
    expression: str = "neutral"
    gesture: str = "idle"
    look_at_character: str | None = None
    intensity: float = Field(default=0.8, ge=0.0, le=1.0)


class CompiledDialogueLine(BaseModel):
    line_id: str
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    character: str
    text: str
    emotion: str = "neutral"
    caption_color: str = "#FFFFFF"
    audio_path: str
    lip_sync_frames: list[float] = Field(default_factory=list)
    viseme_frames: list[VisemeFrame] = Field(default_factory=list)
    word_timings: list[WordTiming] = Field(default_factory=list)


class CameraKeyframe(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    shot_type: str
    target_character: str | None = None
    secondary_character: str | None = None
    transition: str = "cut"
    shake_intensity: float = 0.0
    dutch_deg: float = 0.0
    zoom_factor: float = 1.0
    fov_deg: float = 48.0
    dof_enabled: bool = False
    easing: str = "smooth"
    composition_offset: list[float] = Field(default_factory=lambda: [0.0, 0.0])


class AudioSfxCue(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    duration_sec: float = Field(..., ge=0.05)
    sound_id: str
    audio_path: str
    volume_db: float = -4.0
    bus: str = "sfx"  # sfx | ambience | foley | music | sting
    pan: float = Field(default=0.0, ge=-1.0, le=1.0)


class LightingKeyframe(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    preset: str = "normal"
    ambient_energy: float = 0.9
    key_energy: float = 1.25
    tint_hex: str = "#FFFFFF"


class VfxCue(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    vfx_type: str
    target_character: str | None = None
    intensity: float = 1.0


class TransitionCue(BaseModel):
    time_sec: float = Field(..., ge=0.0)
    transition_type: Literal["cut", "fade_in", "fade_out", "whip_pan", "glitch_cut"] = "cut"
    duration_sec: float = 0.3


class VisualStyleConfig(BaseModel):
    style_id: str = "cartoon_comedy"
    saturation: float = 1.12
    contrast: float = 1.06
    warmth: float = 1.04
    bloom_intensity: float = 0.14
    vignette_intensity: float = 0.12
    rim_energy: float = 0.85
    ssao_intensity: float = 0.65


class ShotListItem(BaseModel):
    shot_index: int
    start_sec: float
    end_sec: float
    shot_type: str
    subject: str
    purpose: str = "story_beat"


class CompiledManifest(BaseModel):
    """Frame-accurate deterministic rendering manifest consumed by Godot 4 and FFmpeg."""

    schema_version: str = SCHEMA_VERSION
    episode_id: str
    title: str
    category: str
    environment: str
    environment_config: dict[str, Any] = Field(default_factory=dict)
    visual_style: VisualStyleConfig = Field(default_factory=VisualStyleConfig)
    render_settings: dict[str, Any] = Field(default_factory=dict)
    duration_preset: str = "standard"
    random_seed: int
    fps: int = 30
    width: int = 1080
    height: int = 1920
    total_duration_sec: float = Field(..., gt=0.0)
    total_frames: int = Field(..., gt=0)
    characters: list[CompiledCharacterSetup]
    props: list[PropPlacement] = Field(default_factory=list)
    animation_tracks: list[AnimationKeyframe] = Field(default_factory=list)
    expression_tracks: list[ExpressionKeyframe] = Field(default_factory=list)
    reaction_tracks: list[ReactionKeyframe] = Field(default_factory=list)
    dialogue_tracks: list[CompiledDialogueLine] = Field(default_factory=list)
    camera_tracks: list[CameraKeyframe] = Field(default_factory=list)
    shot_list: list[ShotListItem] = Field(default_factory=list)
    audio_tracks: list[AudioSfxCue] = Field(default_factory=list)
    lighting_tracks: list[LightingKeyframe] = Field(default_factory=list)
    vfx_tracks: list[VfxCue] = Field(default_factory=list)
    transitions: list[TransitionCue] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ==============================================================================
# VoxelRiot 3.0 Hierarchical Machinima Production Schema
# Episode -> Scene -> Shot -> Multi-Tracks (independently renderable & cacheable)
# ==============================================================================


class ShotCharacterTrack(BaseModel):
    """Per-character pose, expression, transformation, and prop assignment for a single shot."""

    id: str
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.4])
    yaw_deg: float = 180.0
    animation: str = "idle"
    intensity: float = 1.0
    expression: str = "neutral"
    expression_intensity: float = 1.0
    transformation: str = "none"
    transform_color: str = ""
    held_prop: str = ""
    target_character: str = ""
    target_position: list[float] | None = None
    listener_gesture: str = ""


class ShotVfxTrack(BaseModel):
    """Visual effects cue active inside a shot (relative local time)."""

    type: str = "none"
    target: str = ""
    start: float = 0.0
    duration: float = 1.5
    color: str = ""
    scale: float = 1.0
    position: list[float] | None = None


class ShotCameraSpec(BaseModel):
    """Camera setup for a single shot."""

    shot_type: str = "medium_wide"
    target_character: str = ""
    secondary_character: str = ""
    movement: str = "cut"
    fov_deg: float = 52.0
    dutch_deg: float = 0.0
    shake_intensity: float = 0.0
    dof_enabled: bool = False
    zoom_factor: float = 1.0
    composition_offset: list[float] = Field(default_factory=lambda: [0.0, 0.0])


class ShotCrowdSpec(BaseModel):
    """Background crowd configuration per shot."""

    count: int = 0
    layout: str = ""
    behavior: str = "watching"


class ShotVehicleSpec(BaseModel):
    vehicle_id: str = "car"
    color: str = ""
    position: list[float] = Field(default_factory=lambda: [-2.6, 0.0, 2.0])
    end_position: list[float] | None = None
    yaw_deg: float = 90.0


class ShotAnimalSpec(BaseModel):
    animal_id: str = "dog"
    position: list[float] = Field(default_factory=lambda: [1.5, 0.0, 0.8])
    yaw_deg: float = 180.0
    animation: str = "idle"


class ShotSpec(BaseModel):
    """Independently addressable, seed-hashed machinima shot unit."""

    shot_id: str
    scene_id: str
    beat_index: int = 0
    narrative_purpose: str = "story_beat"
    start_sec: float = 0.0
    end_sec: float = 2.0
    duration_sec: float = 2.0
    environment: str = "classroom"
    env_seed: int = 42
    lighting: str = "normal"
    time_of_day: str = "daytime"
    transition: str = "cut"
    aspect_mode: str = "3:4"
    narration_text: str = ""
    dialogue_speaker: str = ""
    dialogue_text: str = ""
    audio_path: str = ""
    audio_duration_sec: float = 0.0
    viseme_frames: list[dict[str, Any]] = Field(default_factory=list)
    word_timings: list[dict[str, Any]] = Field(default_factory=list)
    sfx: str = ""
    sfx_start: float = 0.1
    characters: list[ShotCharacterTrack] = Field(default_factory=list)
    camera: ShotCameraSpec = Field(default_factory=ShotCameraSpec)
    effects: list[ShotVfxTrack] = Field(default_factory=list)
    crowd: ShotCrowdSpec = Field(default_factory=ShotCrowdSpec)
    vehicles: list[ShotVehicleSpec] = Field(default_factory=list)
    animals: list[ShotAnimalSpec] = Field(default_factory=list)
    render_seed: int = 42
    shot_hash: str = ""

    def to_godot_manifest(
        self,
        char_defs: dict[str, dict[str, Any]],
        env_defs: dict[str, dict[str, Any]],
        width: int,
        height: int,
        fps: int,
    ) -> dict[str, Any]:
        """Compile this isolated shot into a standalone Godot 4 Movie Maker JSON dict."""
        dur = max(0.35, float(self.duration_sec))
        total_frames = max(6, int(round(dur * float(fps))))
        env_cfg = dict(env_defs.get(self.environment, {}))
        if self.time_of_day == "nighttime":
            env_cfg["lighting"] = "nighttime"

        g_chars: list[dict[str, Any]] = []
        g_anims: list[dict[str, Any]] = []
        g_exprs: list[dict[str, Any]] = []
        g_transforms: list[dict[str, Any]] = []
        g_props: list[dict[str, Any]] = []
        g_reacts: list[dict[str, Any]] = []

        for ch in self.characters:
            cinfo = dict(char_defs.get(ch.id, {}))
            g_chars.append(
                {
                    "id": ch.id,
                    "display_name": cinfo.get("display_name", ch.id.replace("_", " ").title()),
                    "position": ch.position,
                    "yaw_deg": ch.yaw_deg,
                    "appearance": cinfo.get("appearance", {}),
                }
            )
            g_anims.append(
                {
                    "start_sec": 0.0,
                    "end_sec": dur + 0.1,
                    "character": ch.id,
                    "animation": ch.animation,
                    "intensity": ch.intensity,
                    "target_character": ch.target_character,
                    "target_position": ch.target_position,
                }
            )
            g_exprs.append(
                {
                    "start_sec": 0.0,
                    "end_sec": dur + 0.1,
                    "character": ch.id,
                    "expression": ch.expression,
                }
            )
            if ch.transformation and ch.transformation != "none":
                g_transforms.append(
                    {
                        "start_sec": 0.0,
                        "end_sec": dur + 0.1,
                        "character": ch.id,
                        "transformation": ch.transformation,
                        "color": ch.transform_color,
                    }
                )
            if ch.held_prop:
                g_props.append(
                    {
                        "start_sec": 0.0,
                        "end_sec": dur + 0.1,
                        "character": ch.id,
                        "prop": ch.held_prop,
                    }
                )
            if ch.listener_gesture:
                g_reacts.append(
                    {
                        "start_sec": 0.0,
                        "end_sec": dur + 0.1,
                        "character": ch.id,
                        "expression": ch.expression,
                        "gesture": ch.listener_gesture,
                        "look_at_character": ch.target_character,
                    }
                )

        g_vfx = [
            {
                "vfx_type": e.type,
                "target_character": e.target,
                "start_sec": e.start,
                "end_sec": min(dur + 0.1, e.start + e.duration),
                "color": e.color,
                "scale": e.scale,
                "position": e.position,
            }
            for e in self.effects
            if e.type and e.type != "none"
        ]

        g_dials: list[dict[str, Any]] = []
        if self.dialogue_speaker and self.dialogue_text:
            g_dials.append(
                {
                    "start_sec": 0.05,
                    "end_sec": max(0.25, dur - 0.05),
                    "character": self.dialogue_speaker,
                    "text": self.dialogue_text,
                    "viseme_frames": self.viseme_frames,
                }
            )
        g_narrs: list[dict[str, Any]] = []
        if self.narration_text and not self.dialogue_speaker:
            g_narrs.append({"start_sec": 0.0, "end_sec": dur + 0.1, "text": self.narration_text})

        return {
            "schema_version": "3.0",
            "episode_id": f"{self.scene_id}_{self.shot_id}",
            "environment": self.environment,
            "environment_config": env_cfg,
            "visual_style": {
                "style_id": "roblox_comedy",
                "time_of_day": self.time_of_day,
                "saturation": 1.12,
                "contrast": 1.05,
                "bloom_intensity": 0.05,
                "skip_edge_fades": self.transition == "cut",
            },
            "render_settings": {"msaa": 2, "ssao_enabled": True, "glow_enabled": True},
            "random_seed": self.env_seed,
            "width": width,
            "height": height,
            "fps": fps,
            "total_duration_sec": dur,
            "total_frames": total_frames,
            "crowd": self.crowd.model_dump() if self.crowd.count > 0 else {},
            "vehicle_tracks": [v.model_dump() for v in self.vehicles],
            "animal_tracks": [a.model_dump() for a in self.animals],
            "characters": g_chars,
            "animation_tracks": g_anims,
            "expression_tracks": g_exprs,
            "reaction_tracks": g_reacts,
            "transformation_tracks": g_transforms,
            "prop_tracks": g_props,
            "dialogue_tracks": g_dials,
            "narration_tracks": g_narrs,
            "camera_tracks": [
                {
                    "start_sec": 0.0,
                    "end_sec": dur + 0.1,
                    "shot_type": self.camera.shot_type,
                    "target_character": self.camera.target_character,
                    "secondary_character": self.camera.secondary_character,
                    "transition": "cut" if self.camera.movement == "cut" else self.camera.movement,
                    "fov_deg": self.camera.fov_deg,
                    "dutch_deg": self.camera.dutch_deg,
                    "shake_intensity": self.camera.shake_intensity,
                    "dof_enabled": self.camera.dof_enabled,
                    "zoom_factor": self.camera.zoom_factor,
                    "composition_offset": self.camera.composition_offset,
                }
            ],
            "lighting_tracks": [
                {
                    "start_sec": 0.0,
                    "end_sec": dur + 0.1,
                    "preset": self.lighting,
                }
            ],
            "vfx_tracks": g_vfx,
            "transitions": [],
        }


class SceneSpec(BaseModel):
    """Logical scene grouping multiple fast-cut shots in a location."""

    scene_id: str
    title: str
    environment: str
    env_seed: int = 42
    lighting: str = "normal"
    time_of_day: str = "daytime"
    shots: list[ShotSpec] = Field(default_factory=list)


class EpisodeManifestV3(BaseModel):
    """Full VoxelRiot 3.0 hierarchical production manifest."""

    schema_version: str = "3.0"
    episode_id: str
    title: str
    category: str = "school_comedy"
    story_mode: str = "narration_machinima"
    aspect_mode: str = "3:4"
    narration_voice: str = "en_US-lessac-medium"
    fps: int = 60
    width: int = 720
    height: int = 960
    total_duration_sec: float = 0.0
    scenes: list[SceneSpec] = Field(default_factory=list)
    shots: list[ShotSpec] = Field(default_factory=list)
    asset_gaps_resolved: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
