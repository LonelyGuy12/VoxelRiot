"""Unified rendering backend abstraction supporting Godot 4 presets and optional Blender."""

from __future__ import annotations

import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from voxelriot.core.config import AppConfig
from voxelriot.rendering.godot_runner import GodotRenderer, RenderResult


class RenderPresetSpec(BaseModel):
    name: str
    width: int
    height: int
    fps: int
    ssao_enabled: bool
    glow_enabled: bool
    volumetric_fog_enabled: bool
    shadow_quality: str
    msaa: int
    crf: int


RENDER_PRESETS: dict[str, RenderPresetSpec] = {
    "preview": RenderPresetSpec(
        name="preview",
        width=540,
        height=960,
        fps=24,
        ssao_enabled=False,
        glow_enabled=False,
        volumetric_fog_enabled=False,
        shadow_quality="low",
        msaa=0,
        crf=24,
    ),
    "balanced": RenderPresetSpec(
        name="balanced",
        width=1080,
        height=1920,
        fps=30,
        ssao_enabled=False,
        glow_enabled=True,
        volumetric_fog_enabled=False,
        shadow_quality="medium",
        msaa=2,
        crf=19,
    ),
    "high": RenderPresetSpec(
        name="high",
        width=1080,
        height=1920,
        fps=30,
        ssao_enabled=True,
        glow_enabled=True,
        volumetric_fog_enabled=False,
        shadow_quality="high",
        msaa=2,
        crf=18,
    ),
    "ultra": RenderPresetSpec(
        name="ultra",
        width=1440,
        height=2560,
        fps=30,
        ssao_enabled=True,
        glow_enabled=True,
        volumetric_fog_enabled=True,
        shadow_quality="ultra",
        msaa=4,
        crf=16,
    ),
}


class RenderBackend(ABC):
    name: str

    @abstractmethod
    def is_available(self) -> tuple[bool, str]:
        """Check whether backend binary and capabilities are available on host."""

    @abstractmethod
    def render_manifest(
        self,
        manifest_path: Path,
        output_video: Path,
        preset: str = "high",
        preview: bool = False,
        timeout_sec: int = 360,
    ) -> RenderResult:
        """Render compiled production manifest into raw video frames."""


class GodotRenderBackend(RenderBackend):
    name = "godot"

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.runner = GodotRenderer(cfg)

    def is_available(self) -> tuple[bool, str]:
        from voxelriot.utils.system import find_godot_binary

        bin_path = find_godot_binary(self.cfg.env_settings.godot_bin)
        if not bin_path:
            return False, "Godot 4 binary not found"
        return True, bin_path

    def render_manifest(
        self,
        manifest_path: Path,
        output_video: Path,
        preset: str = "high",
        preview: bool = False,
        timeout_sec: int = 360,
    ) -> RenderResult:
        spec = RENDER_PRESETS.get("preview" if preview else preset, RENDER_PRESETS["high"])
        return self.runner.render(
            manifest_path=manifest_path,
            output_movie=output_video,
            width=spec.width,
            height=spec.height,
            fps=spec.fps,
            preview=preview,
            timeout_sec=timeout_sec,
        )


class BlenderRenderBackend(RenderBackend):
    """Optional offline Blender Eevee/Cycles adapter (requires installed `blender` CLI)."""

    name = "blender"

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg

    def is_available(self) -> tuple[bool, str]:
        path = shutil.which("blender")
        if not path:
            return False, "Blender CLI binary not found in PATH; install Blender 4+ to use Blender backend"
        return True, path

    def render_manifest(
        self,
        manifest_path: Path,
        output_video: Path,
        preset: str = "high",
        preview: bool = False,
        timeout_sec: int = 600,
    ) -> RenderResult:
        avail, detail = self.is_available()
        if not avail:
            return RenderResult(success=False, error=detail)
        return RenderResult(
            success=False,
            error=(
                f"Blender found at {detail}, but automated scene export bridge requires a calibrated "
                "Blender helper script run explicitly against this manifest before production selection."
            ),
        )


def list_backend_capabilities(cfg: AppConfig) -> dict[str, Any]:
    godot = GodotRenderBackend(cfg)
    blender = BlenderRenderBackend(cfg)
    g_ok, g_msg = godot.is_available()
    b_ok, b_msg = blender.is_available()
    return {
        "active_backend": cfg.render.backend,
        "active_preset": cfg.render.preset,
        "presets": {k: v.model_dump() for k, v in RENDER_PRESETS.items()},
        "backends": {
            "godot": {"available": g_ok, "detail": g_msg},
            "blender": {"available": b_ok, "detail": b_msg},
        },
    }


def get_render_backend(cfg: AppConfig) -> RenderBackend:
    if (cfg.render.backend or "godot").lower() == "blender":
        blender = BlenderRenderBackend(cfg)
        ok, _ = blender.is_available()
        if ok:
            return blender
    return GodotRenderBackend(cfg)
