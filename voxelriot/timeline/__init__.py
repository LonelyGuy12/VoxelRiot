"""Timeline schemas and deterministic compiler."""

from voxelriot.timeline.schema import (
    ANIMATION_IDS,
    CAMERA_SHOTS,
    EXPRESSION_IDS,
    LIGHTING_PRESETS,
    SFX_IDS,
    STORY_CATEGORIES,
    TRANSITION_IDS,
    VFX_IDS,
    CompiledManifest,
    EpisodeDraftTimeline,
)


def __getattr__(name: str):
    if name in ("TimelineCompiler", "TimelineCompilationError"):
        from voxelriot.timeline.compiler import TimelineCompilationError, TimelineCompiler

        return TimelineCompiler if name == "TimelineCompiler" else TimelineCompilationError
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "ANIMATION_IDS",
    "CAMERA_SHOTS",
    "EXPRESSION_IDS",
    "LIGHTING_PRESETS",
    "SFX_IDS",
    "STORY_CATEGORIES",
    "TRANSITION_IDS",
    "VFX_IDS",
    "CompiledManifest",
    "EpisodeDraftTimeline",
    "TimelineCompilationError",
    "TimelineCompiler",
]
