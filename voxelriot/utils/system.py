"""Hardware, tool, and rendering-capability detection utilities."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field


class HardwareProfile(BaseModel):
    """Detected host hardware and runtime dependencies."""

    os_name: str
    os_version: str
    arch: str
    cpu_brand: str = "unknown"
    cpu_cores: int = 1
    ram_total_gb: float = 0.0
    gpu_summary: str = "unknown"
    disk_total_gb: float = 0.0
    disk_free_gb: float = 0.0
    godot_path: str | None = None
    godot_version: str | None = None
    ffmpeg_path: str | None = None
    ffmpeg_version: str | None = None
    ffprobe_path: str | None = None
    ollama_reachable: bool = False
    ollama_models: list[str] = Field(default_factory=list)
    tts_backends: list[str] = Field(default_factory=list)
    recommended_model: str = "qwen2.5:7b"
    recommended_render_driver: str = "metal"


def _run_quick(cmd: list[str], timeout: float = 5.0) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        output = (proc.stdout or proc.stderr or "").strip()
        return output if proc.returncode == 0 and output else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def find_godot_binary(explicit_path: str | None = None) -> str | None:
    """Locate a compatible Godot 4 executable on macOS or PATH."""
    candidates: list[str] = []
    if explicit_path:
        candidates.append(explicit_path)
    env_bin = os.environ.get("VOXELRIOT_GODOT_BIN")
    if env_bin:
        candidates.append(env_bin)
    for which_name in ("godot", "godot4"):
        found = shutil.which(which_name)
        if found:
            candidates.append(found)
    candidates.extend(
        [
            "/Applications/Godot.app/Contents/MacOS/Godot",
            str(Path.home() / "Applications/Godot.app/Contents/MacOS/Godot"),
            "/opt/homebrew/bin/godot",
            "/usr/local/bin/godot",
        ]
    )
    for path in candidates:
        p = Path(path).expanduser()
        if p.exists() and os.access(p, os.X_OK):
            return str(p)
    return None


def _detect_mac_hardware() -> tuple[str, float, str]:
    brand = _run_quick(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor() or "Apple"
    mem_raw = _run_quick(["sysctl", "-n", "hw.memsize"])
    ram_gb = round(int(mem_raw) / (1024**3), 2) if mem_raw and mem_raw.isdigit() else 0.0
    gpu = "Apple Silicon Unified GPU (Metal)" if platform.machine() == "arm64" else "macOS GPU"
    return brand, ram_gb, gpu


def _detect_generic_ram_gb() -> float:
    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
        phys_pages = os.sysconf("SC_PHYS_PAGES")
        return round((page_size * phys_pages) / (1024**3), 2)
    except (ValueError, OSError, AttributeError):
        return 0.0


def detect_ollama(host: str = "http://127.0.0.1:11434") -> tuple[bool, list[str]]:
    """Probe local Ollama HTTP endpoint for reachability and pulled models."""
    try:
        with httpx.Client(timeout=2.5) as client:
            resp = client.get(f"{host.rstrip('/')}/api/tags")
            if resp.status_code != 200:
                return False, []
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return True, models
    except Exception:
        return False, []


def detect_tts_backends() -> list[str]:
    """Return available local TTS engines in priority order."""
    available: list[str] = []
    try:
        import piper_tts  # type: ignore  # noqa: F401

        available.append("piper")
    except Exception:
        if shutil.which("piper"):
            available.append("piper")
    if platform.system() == "Darwin" and shutil.which("say"):
        available.append("macos_say")
    available.append("synth")
    return available


def select_best_ollama_model(
    available_models: list[str],
    preferred: str = "qwen2.5:7b",
    low_memory_models: list[str] | None = None,
    ram_gb: float = 16.0,
) -> str:
    """Pick the most suitable local LLM given available models and host RAM."""
    fallbacks = low_memory_models or ["qwen2.5:3b", "qwen2.5:1.5b"]
    local_models = [m for m in available_models if not m.endswith("-cloud")]

    # Prefer smaller model when host RAM is constrained (<10 GB).
    ordered_candidates = (
        [*fallbacks, preferred] if ram_gb and ram_gb < 10.0 else [preferred, *fallbacks]
    )
    for candidate in ordered_candidates:
        if candidate in local_models:
            return candidate
    if local_models:
        return local_models[0]
    return fallbacks[0] if ram_gb and ram_gb < 10.0 else preferred


def detect_hardware(
    workspace: Path | None = None,
    godot_bin: str | None = None,
    ollama_host: str = "http://127.0.0.1:11434",
    preferred_model: str = "qwen2.5:7b",
    low_memory_models: list[str] | None = None,
) -> HardwareProfile:
    """Inspect OS, CPU, RAM, disk space, Godot, FFmpeg, Ollama, and TTS tools."""
    target_path = workspace or Path.cwd()
    usage = shutil.disk_usage(target_path)
    os_name = platform.system()
    arch = platform.machine()

    if os_name == "Darwin":
        cpu_brand, ram_gb, gpu_summary = _detect_mac_hardware()
        os_version = platform.mac_ver()[0] or platform.release()
        render_driver = "opengl3" if arch == "x86_64" else "metal"
    else:
        cpu_brand = platform.processor() or "unknown"
        ram_gb = _detect_generic_ram_gb()
        gpu_summary = "OpenGL3 / Vulkan"
        os_version = platform.release()
        render_driver = "opengl3"

    godot_path = find_godot_binary(godot_bin)
    godot_version = _run_quick([godot_path, "--version"]) if godot_path else None

    ffmpeg_path = shutil.which("ffmpeg")
    ffmpeg_raw = _run_quick([ffmpeg_path, "-version"]) if ffmpeg_path else None
    ffmpeg_version = ffmpeg_raw.splitlines()[0] if ffmpeg_raw else None
    ffprobe_path = shutil.which("ffprobe")

    ollama_ok, ollama_models = detect_ollama(ollama_host)
    tts_backends = detect_tts_backends()
    recommended_model = select_best_ollama_model(
        ollama_models,
        preferred=preferred_model,
        low_memory_models=low_memory_models,
        ram_gb=ram_gb,
    )

    return HardwareProfile(
        os_name=os_name,
        os_version=os_version,
        arch=arch,
        cpu_brand=cpu_brand,
        cpu_cores=os.cpu_count() or 1,
        ram_total_gb=ram_gb,
        gpu_summary=gpu_summary,
        disk_total_gb=round(usage.total / (1024**3), 2),
        disk_free_gb=round(usage.free / (1024**3), 2),
        godot_path=godot_path,
        godot_version=godot_version,
        ffmpeg_path=ffmpeg_path,
        ffmpeg_version=ffmpeg_version,
        ffprobe_path=ffprobe_path,
        ollama_reachable=ollama_ok,
        ollama_models=ollama_models,
        tts_backends=tts_backends,
        recommended_model=recommended_model,
        recommended_render_driver=render_driver,
    )


def build_godot_render_args(
    godot_bin: str,
    project_dir: Path,
    movie_output: Path,
    fps: int,
    width: int,
    height: int,
    timeline_path: Path,
    render_driver: str = "opengl3",
) -> list[str]:
    """Build deterministic Godot 4 Movie Maker CLI flags (non-headless GPU/GL rendering)."""
    # Note: --headless sets DisplayServer=headless and produces zero frames!
    # Using gl_compatibility / opengl3 or metal ensures actual frames render cleanly.
    args = [
        godot_bin,
        "--path",
        str(project_dir),
        "--write-movie",
        str(movie_output),
        "--fixed-fps",
        str(fps),
        "--resolution",
        f"{width}x{height}",
        "--rendering-driver",
        render_driver,
        "--",
        f"--timeline={timeline_path}",
    ]
    return args


def get_system_health_snapshot(workspace: Path | None = None) -> dict[str, Any]:
    """Return lightweight live resource metrics for scheduler & dashboard."""
    target_path = workspace or Path.cwd()
    usage = shutil.disk_usage(target_path)
    load1, load5, load15 = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)
    return {
        "disk_free_gb": round(usage.free / (1024**3), 2),
        "disk_total_gb": round(usage.total / (1024**3), 2),
        "disk_used_pct": round((usage.used / usage.total) * 100, 1) if usage.total else 0.0,
        "cpu_cores": os.cpu_count() or 1,
        "load_1m": round(load1, 2),
        "load_5m": round(load5, 2),
        "load_15m": round(load15, 2),
    }
