"""Strict Pydantic output schemas for every AI agent in VoxelRiot."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field


def _clamp_fov(v: object) -> float:
    try:
        return max(28.0, min(85.0, float(v)))
    except Exception:
        return 46.0


def _clamp_dutch(v: object) -> float:
    try:
        return max(-22.0, min(22.0, float(v)))
    except Exception:
        return 0.0


class TrendReport(BaseModel):
    source: str = "offline_historical"
    trending_topics: list[str] = Field(default_factory=list, max_length=10)
    comedy_formats: list[str] = Field(default_factory=list, max_length=8)
    safe_notes: str = ""


class StoryConcept(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    category: str
    hook: str = Field(..., min_length=5, max_length=400)
    premise: str = Field(..., min_length=10, max_length=600)
    conflict: str = Field(..., min_length=8, max_length=500)
    payoff: str = Field(..., min_length=8, max_length=500)
    characters: list[str] = Field(..., min_length=1, max_length=5)
    environment: str
    visual_gag: str = ""


class ConceptBatch(BaseModel):
    concepts: list[StoryConcept] = Field(..., min_length=1, max_length=6)


class ConceptScore(BaseModel):
    index: int
    originality: float = Field(..., ge=0.0, le=10.0)
    entertainment: float = Field(..., ge=0.0, le=10.0)
    hook_strength: float = Field(..., ge=0.0, le=10.0)
    comedy: float = Field(..., ge=0.0, le=10.0)
    visual_storytelling: float = Field(..., ge=0.0, le=10.0)
    feasibility: float = Field(..., ge=0.0, le=10.0)
    novelty_vs_history: float = Field(..., ge=0.0, le=10.0)
    audience_suitability: float = Field(..., ge=0.0, le=10.0)
    total_score: float = Field(..., ge=0.0, le=100.0)
    reason: str = ""


class IdeaEvaluationResult(BaseModel):
    scores: list[ConceptScore]
    selected_index: int = 0
    rationale: str = ""


class DialogueLineDraft(BaseModel):
    character: str
    dialogue: str = Field(..., min_length=2, max_length=260)
    animation: str = "idle"
    expression: str = "neutral"
    emotion: str = "neutral"
    camera: str = "medium_shot"
    target_character: str | None = None
    listener_expression: str | None = None
    listener_gesture: str | None = None
    sound: str | None = None
    vfx: str | None = None
    lighting: str | None = None
    intensity: float = Field(default=1.0, ge=0.3, le=1.5)
    pause_after_sec: float = Field(default=0.25, ge=0.0, le=3.5)


class ComedyScript(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    category: str
    environment: str
    duration_preset: str = "standard"
    style_preset: str = "cartoon_comedy"
    characters: list[str] = Field(..., min_length=1, max_length=5)
    hook: str = Field(..., min_length=4, max_length=400)
    running_gag: str = ""
    beats: list[DialogueLineDraft] = Field(..., min_length=4, max_length=18)


class ScriptCritique(BaseModel):
    approved: bool
    score: float = Field(..., ge=0.0, le=10.0)
    issues: list[str] = Field(default_factory=list)
    policy_safe: bool = True
    comedy_punchup_notes: str = ""
    revision_instructions: str = ""


class StoryboardShot(BaseModel):
    beat_index: int
    shot_type: str = "medium_shot"
    camera_target: str | None = None
    transition: str = "cut"
    fov_deg: Annotated[float, BeforeValidator(_clamp_fov)] = 46.0
    dutch_deg: Annotated[float, BeforeValidator(_clamp_dutch)] = 0.0
    sound_cue: str | None = None
    lighting_preset: str | None = None


class StoryboardPlan(BaseModel):
    style_preset: str = "cartoon_comedy"
    shots: list[StoryboardShot] = Field(default_factory=list)


class VisualCritiqueResult(BaseModel):
    story_alignment_score: float = Field(default=8.0, ge=0.0, le=10.0)
    visual_polish_score: float = Field(default=8.0, ge=0.0, le=10.0)
    framing_score: float = Field(default=8.0, ge=0.0, le=10.0)
    expression_score: float = Field(default=8.0, ge=0.0, le=10.0)
    lighting_score: float = Field(default=8.0, ge=0.0, le=10.0)
    defects: list[str] = Field(default_factory=list)
    suggested_repairs: list[str] = Field(default_factory=list)
    summary: str = ""


class PublishingMetadata(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=10, max_length=1000)
    hashtags: list[str] = Field(default_factory=list, max_length=8)
    thumbnail_overlay_text: str = Field(default="", max_length=36)
    thumbnail_focus_character: str = "benny"
