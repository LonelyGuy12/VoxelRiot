"""Strict versioned Pydantic schemas for VoxelRiot stories, timelines, and manifests."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

SCHEMA_VERSION = "2.0"

DURATION_PRESETS: dict[str, tuple[int, int]] = {
    "micro": (15, 25),
    "standard": (30, 60),
    "extended": (60, 120),
}

ANIMATION_IDS: tuple[str, ...] = (
    # Movement
    "idle",
    "walk",
    "run",
    "jump",
    "sprint",
    "turn",
    "sit",
    "stand",
    "crawl",
    "fall",
    "trip",
    "dance",
    "ragdoll",
    "teleport",
    "sneak",
    "chase",
    "slow_turn",
    # Emotional
    "laugh",
    "cry",
    "panic",
    "anger",
    "shock",
    "confusion",
    "embarrassment",
    "facepalm",
    "frustration",
    "celebration",
    "fear",
    "sarcastic_reaction",
    "stare_disbelief",
    "double_take",
    "recoil_shock",
    "shrug",
    "victory_dance",
    "nod",
    "shake_head",
    # Interaction / Conversation
    "conversation_gesture",
    "point",
    "wave",
    "pick_up_object",
    "drop_object",
    "throw_object",
    "open_door",
    "close_door",
    "push_object",
    "shake_hands",
    "hug",
    "use_phone",
    "eat_food",
    "write",
    "interact_furniture",
)

EXPRESSION_IDS: tuple[str, ...] = (
    "neutral",
    "smile",
    "frown",
    "shock",
    "angry",
    "confused",
    "crying",
    "panic",
    "sarcastic",
    "embarrassed",
    "smug",
    "wide_eyed",
    "skeptical",
    "determined",
)

CAMERA_SHOTS: tuple[str, ...] = (
    "establishing_shot",
    "wide_shot",
    "two_shot",
    "medium_shot",
    "close_up",
    "extreme_close_up",
    "over_the_shoulder",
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
)

VFX_IDS: tuple[str, ...] = (
    "none",
    "glitch_burst",
    "sweat_drop",
    "exclamation_pop",
    "question_pop",
    "dust_puff",
    "impact_stars",
    "light_flash",
    "spooky_mist",
    "sparkle_pop",
)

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
