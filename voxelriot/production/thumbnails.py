"""Automated expressive thumbnail candidate extraction and title overlay composition."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from voxelriot.timeline.schema import CompiledManifest
from voxelriot.utils.logging import get_logger


def _score_frame(img_path: Path) -> float:
    """Score frame clarity based on luminance balance and contrast variance."""
    with Image.open(img_path) as im:
        gray = np.asarray(im.convert("L"), dtype=np.float32)
    mean_lum = float(np.mean(gray))
    contrast = float(np.std(gray))
    # Penalize near-black or blown-out frames; reward strong visual contrast
    lum_penalty = abs(mean_lum - 132.0) * 0.45
    return contrast - lum_penalty


def _load_bold_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


class ThumbnailGenerator:
    """Extracts expressive frames and generates local thumbnail candidates."""

    def __init__(self) -> None:
        self.logger = get_logger("voxelriot.production.thumbnails")

    def generate(
        self,
        video_path: Path,
        manifest: CompiledManifest,
        out_dir: Path,
        overlay_text: str | None = None,
    ) -> tuple[Path | None, list[Path]]:
        """Extract expressive candidate timestamps, pick the best, and compose thumbnail PNG."""
        out_dir.mkdir(parents=True, exist_ok=True)
        dur = max(2.0, manifest.total_duration_sec)

        # Prefer beats with dramatic expressions or VFX
        expressive_times: list[float] = []
        for ex in manifest.expression_tracks:
            if ex.expression in {"shock", "wide_eyed", "panic", "angry", "smug", "laugh"}:
                expressive_times.append(min(dur - 0.5, ex.start_sec + 0.6))
        for vfx in manifest.vfx_tracks:
            expressive_times.append(min(dur - 0.5, vfx.start_sec + 0.35))

        fallback_times = [dur * 0.18, dur * 0.48, dur * 0.78]
        sample_times = sorted({round(max(0.5, min(dur - 0.4, t)), 2) for t in (expressive_times[:4] + fallback_times)})[:5]

        candidates: list[tuple[float, Path]] = []
        for idx, ts in enumerate(sample_times):
            cand_path = out_dir / f"{manifest.episode_id}_cand_{idx}.jpg"
            cmd = [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.2f}",
                "-i",
                str(video_path),
                "-vframes",
                "1",
                "-q:v",
                "2",
                str(cand_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
            if proc.returncode == 0 and cand_path.exists() and cand_path.stat().st_size > 1000:
                candidates.append((_score_frame(cand_path), cand_path))

        if not candidates:
            return None, []

        candidates.sort(key=lambda item: item[0], reverse=True)
        best_path = candidates[0][1]
        final_thumb = out_dir / f"{manifest.episode_id}_thumb.png"

        text = (overlay_text or manifest.title).strip()[:34].upper()
        with Image.open(best_path) as im:
            canvas = im.convert("RGB")
            draw = ImageDraw.Draw(canvas)
            w, h = canvas.size
            font = _load_bold_font(max(32, int(w * 0.065)))

            # Draw high-contrast top banner badge without obscuring faces
            lines = self._wrap_text(text, max_chars=18)
            y_cursor = int(h * 0.055)
            for line in lines[:2]:
                bbox = draw.textbbox((0, 0), line, font=font)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                tx = max(20, (w - tw) // 2)
                draw.rounded_rectangle(
                    [tx - 20, y_cursor - 10, tx + tw + 20, y_cursor + th + 14],
                    radius=16,
                    fill=(15, 23, 42),
                    outline=(168, 85, 247),
                    width=4,
                )
                draw.text((tx, y_cursor), line, font=font, fill=(253, 224, 71))
                y_cursor += th + 28

            canvas.save(final_thumb, format="PNG")

        self.logger.info(
            "thumbnail_generated",
            episode_id=manifest.episode_id,
            thumbnail=str(final_thumb),
            candidates=len(candidates),
        )
        return final_thumb, [p for _, p in candidates]

    @staticmethod
    def _wrap_text(text: str, max_chars: int = 18) -> list[str]:
        words = text.split()
        lines: list[str] = []
        current: list[str] = []
        for word in words:
            if sum(len(x) + 1 for x in current) + len(word) > max_chars and current:
                lines.append(" ".join(current))
                current = [word]
            else:
                current.append(word)
        if current:
            lines.append(" ".join(current))
        return lines
