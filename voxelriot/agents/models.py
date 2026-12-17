"""Strict Pydantic output schemas for every AI agent in VoxelRiot."""

from __future__ import annotations

from pydantic import BaseModel, Field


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
    dialogue: str = Field(..., min_length=2, max_length=240)
    animation: str = "idle"
    expression: str = "neutral"
    camera: str = "medium_shot"
    target_character: str | None = None
    sound: str | None = None
    vfx: str | None = None
    lighting: str | None = None
    pause_after_sec: float = Field(default=0.25, ge=0.0, le=3.5)


class ComedyScript(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    category: str
    environment: str
    characters: list[str] = Field(..., min_length=1, max_length=5)
    hook: str = Field(..., min_length=4, max_length=400)
    beats: list[DialogueLineDraft] = Field(..., min_length=4, max_length=16)


class ScriptCritique(BaseModel):
    approved: bool
    score: float = Field(..., ge=0.0, le=10.0)
    issues: list[str] = Field(default_factory=list)
    policy_safe: bool = True
    revision_instructions: str = ""


class PublishingMetadata(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=10, max_length=1000)
    hashtags: list[str] = Field(default_factory=list, max_length=8)
    thumbnail_overlay_text: str = Field(default="", max_length=36)
    thumbnail_focus_character: str = "benny"
