"""Automated Godot 4 Movie Maker invocation and output validation."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from pydantic import BaseModel

from voxelriot.core.config import AppConfig, ensure_within
from voxelriot.utils.logging import get_logger
from voxelriot.utils.system import detect_hardware, find_godot_binary


class RenderResult(BaseModel):
    """Result metadata from a Godot Movie Maker render."""

    success: bool
    raw_video_path: Path | None = None
    width: int = 0
    height: int = 0
    fps: int = 30
    duration_sec: float = 0.0
    elapsed_sec: float = 0.0
    render_driver: str = "metal"
    error: str | None = None


class GodotRenderer:
    """Executes Godot 4 Movie Maker from CLI with timeout and output checks."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.logger = get_logger("voxelriot.rendering")

    def build_command(
        self,
        manifest_path: Path,
        output_movie: Path,
        width: int,
        height: int,
        fps: int,
        render_driver: str = "metal",
        total_frames: int | None = None,
    ) -> list[str]:
        godot_bin = find_godot_binary(self.cfg.env_settings.godot_bin)
        if not godot_bin:
            raise RuntimeError("Godot 4 executable not found. Run `voxelriot doctor` for setup details.")

        project_dir = self.cfg.resolve_path(self.cfg.paths.godot_dir)
        cmd = [
            godot_bin,
            "--path",
            str(project_dir),
            "--write-movie",
            str(output_movie),
            "--fixed-fps",
            str(fps),
            "--resolution",
            f"{width}x{height}",
            "--rendering-driver",
            render_driver,
            "--audio-driver",
            "Dummy",
            "--disable-vsync",
        ]
        if render_driver.startswith("opengl3"):
            cmd.extend(["--rendering-method", "gl_compatibility"])
        if total_frames and total_frames > 0:
            cmd.extend(["--quit-after", str(total_frames + 2)])
        cmd.extend(["--", f"--timeline={manifest_path}"])
        return cmd

    def render(
        self,
        manifest_path: Path,
        output_movie: Path,
        width: int | None = None,
        height: int | None = None,
        fps: int | None = None,
        preview: bool = False,
        timeout_sec: int = 300,
    ) -> RenderResult:
        """Run Godot 4 Movie Maker synchronously with strict path & failure validation."""
        out_dir = self.cfg.resolve_path(self.cfg.paths.output_dir)
        ensure_within(output_movie, out_dir)
        output_movie.parent.mkdir(parents=True, exist_ok=True)
        if output_movie.exists():
            output_movie.unlink()

        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        target_fps = fps or int(
            manifest_data.get(
                "fps",
                self.cfg.video.preview_fps if preview else self.cfg.video.fps,
            )
        )
        target_w = width or int(
            self.cfg.video.preview_width if preview else manifest_data.get("width", self.cfg.video.width)
        )
        target_h = height or int(
            self.cfg.video.preview_height if preview else manifest_data.get("height", self.cfg.video.height)
        )
        total_frames = int(manifest_data.get("total_frames", 0)) or None

        hw = detect_hardware(workspace=self.cfg.root_dir, godot_bin=self.cfg.env_settings.godot_bin)
        driver_candidates = [hw.recommended_render_driver]
        if "opengl3" not in driver_candidates:
            driver_candidates.append("opengl3")

        t0 = time.monotonic()
        last_err = "Unknown Godot rendering failure"

        for driver in driver_candidates:
            try:
                cmd = self.build_command(
                    manifest_path=manifest_path,
                    output_movie=output_movie,
                    width=target_w,
                    height=target_h,
                    fps=target_fps,
                    render_driver=driver,
                    total_frames=total_frames,
                )
            except Exception as exc:
                return RenderResult(success=False, error=str(exc))

            self.logger.info(
                "godot_render_start",
                driver=driver,
                width=target_w,
                height=target_h,
                fps=target_fps,
                output=str(output_movie),
            )
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                last_err = f"Godot render timed out after {timeout_sec}s (driver={driver})"
                self.logger.error("godot_render_timeout", driver=driver, timeout_sec=timeout_sec)
                continue

            if proc.returncode == 0 and output_movie.exists() and output_movie.stat().st_size > 10_000:
                elapsed = round(time.monotonic() - t0, 2)
                self.logger.info(
                    "godot_render_complete",
                    driver=driver,
                    elapsed_sec=elapsed,
                    bytes=output_movie.stat().st_size,
                )
                return RenderResult(
                    success=True,
                    raw_video_path=output_movie,
                    width=target_w,
                    height=target_h,
                    fps=target_fps,
                    duration_sec=float(manifest_data.get("total_duration_sec", 0.0)),
                    elapsed_sec=elapsed,
                    render_driver=driver,
                )

            stderr_tail = (proc.stderr or proc.stdout or "").strip()[-800:]
            last_err = f"Godot exited {proc.returncode} (driver={driver}): {stderr_tail}"
            self.logger.warning("godot_render_driver_failed", driver=driver, exit_code=proc.returncode)

        return RenderResult(
            success=False,
            elapsed_sec=round(time.monotonic() - t0, 2),
            error=last_err,
        )
