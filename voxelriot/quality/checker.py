"""Automated video, audio, metadata, duplicate, and policy QA checks."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from pydantic import BaseModel, Field

from voxelriot.agents.sanitization import contains_blocked_terms, jaccard_similarity
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.timeline.schema import ANIMATION_IDS, CompiledManifest
from voxelriot.utils.logging import get_logger


class QualityCheckReport(BaseModel):
    passed: bool
    checks: dict[str, Any] = Field(default_factory=dict)
    failures: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    frame_hashes: list[str] = Field(default_factory=list)


def compute_dhash(img_path: Path, hash_size: int = 8) -> str:
    """Compute 64-bit perceptual difference hash (dHash) using Pillow + NumPy."""
    with Image.open(img_path) as im:
        resized = im.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
        arr = np.asarray(resized, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = "".join("1" if val else "0" for val in diff.flatten())
    return f"{int(bits, 2):016x}"


def hamming_similarity(hex_a: str, hex_b: str) -> float:
    """Return normalized perceptual similarity [0..1] between two 64-bit hex hashes."""
    try:
        xor_val = int(hex_a, 16) ^ int(hex_b, 16)
        dist = xor_val.bit_count()
        return 1.0 - (dist / 64.0)
    except ValueError:
        return 0.0


class QualityChecker:
    """Runs deterministic technical, visual, audio, novelty, and policy QA checks."""

    def __init__(self, cfg: AppConfig, repo: Repository | None = None) -> None:
        self.cfg = cfg
        self.repo = repo
        self.logger = get_logger("voxelriot.quality")

    def evaluate(
        self,
        video_path: Path,
        manifest: CompiledManifest,
        work_dir: Path,
        expected_preview: bool = False,
        metadata_title: str | None = None,
        metadata_description: str | None = None,
    ) -> QualityCheckReport:
        failures: list[str] = []
        warnings: list[str] = []
        checks: dict[str, Any] = {}

        # 1. File existence & size
        if not video_path.exists() or video_path.stat().st_size < 10_000:
            failures.append("Final video file is missing or empty")
            return QualityCheckReport(passed=False, checks=checks, failures=failures)

        # 2. FFprobe stream inspection (resolution, aspect ratio, duration, audio stream)
        probe = self._ffprobe_streams(video_path)
        v_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), None)
        a_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), None)
        fmt_dur = float(probe.get("format", {}).get("duration", 0.0) or 0.0)

        if v_stream is None:
            failures.append("No valid video stream found")
        else:
            w = int(v_stream.get("width", 0))
            h = int(v_stream.get("height", 0))
            exp_w = self.cfg.video.preview_width if expected_preview else self.cfg.video.width
            exp_h = self.cfg.video.preview_height if expected_preview else self.cfg.video.height
            checks["resolution"] = f"{w}x{h}"
            if w != exp_w or h != exp_h:
                failures.append(f"Resolution mismatch: got {w}x{h}, expected {exp_w}x{exp_h}")
            aspect = (w / float(h)) if h > 0 else 0.0
            checks["aspect_ratio"] = round(aspect, 4)
            if abs(aspect - (9.0 / 16.0)) > 0.02:
                failures.append(f"Invalid aspect ratio {aspect:.4f}; expected 9:16 (0.5625)")

        checks["duration_sec"] = round(fmt_dur, 2)
        if fmt_dur < self.cfg.quality.min_duration_seconds or fmt_dur > self.cfg.quality.max_duration_seconds:
            failures.append(
                f"Duration {fmt_dur:.2f}s outside allowed [{self.cfg.quality.min_duration_seconds}, {self.cfg.quality.max_duration_seconds}]"
            )

        if a_stream is None:
            failures.append("No valid audio stream found")

        # 3. Audio clipping & silence detection
        if a_stream is not None:
            max_db, silence_sec = self._analyze_audio(video_path)
            checks["audio_max_volume_db"] = max_db
            silence_ratio = (silence_sec / fmt_dur) if fmt_dur > 0 else 1.0
            checks["silence_ratio"] = round(silence_ratio, 3)
            if max_db is not None and max_db > self.cfg.quality.max_peak_db:
                failures.append(f"Audio clipping detected: max_volume={max_db} dB > {self.cfg.quality.max_peak_db} dB")
            if silence_ratio > self.cfg.quality.max_silence_ratio:
                failures.append(f"Excessive silence ratio {silence_ratio:.2f} > {self.cfg.quality.max_silence_ratio}")

        # 4. Black frames & frozen frames via perceptual dHash
        black_sec = self._detect_black_frames(video_path)
        black_ratio = (black_sec / fmt_dur) if fmt_dur > 0 else 0.0
        checks["black_frame_ratio"] = round(black_ratio, 3)
        if black_ratio > self.cfg.quality.max_black_frame_ratio:
            failures.append(f"Excessive black frames: ratio={black_ratio:.2f}")

        frame_hashes = self._sample_frame_hashes(video_path, fmt_dur, work_dir)
        frozen_ratio = self._compute_frozen_ratio(frame_hashes)
        checks["frozen_frame_ratio"] = round(frozen_ratio, 3)
        if len(frame_hashes) >= 4 and frozen_ratio > self.cfg.quality.max_frozen_ratio:
            failures.append(f"Video appears frozen: consecutive identical ratio={frozen_ratio:.2f}")

        # 5. Story, character, animation, metadata & license integrity
        if not manifest.dialogue_tracks:
            failures.append("Missing dialogue tracks in manifest")
        if len(manifest.characters) < 1:
            failures.append("Missing characters in manifest")
        unsupported_anims = [a.animation for a in manifest.animation_tracks if a.animation not in ANIMATION_IDS]
        if unsupported_anims:
            failures.append(f"Unsupported animations: {unsupported_anims}")
        title_to_check = (metadata_title or manifest.title).strip()
        if len(title_to_check) < 3:
            failures.append("Invalid or empty episode title")

        # 6. Policy & trademark terms check
        combined_text = f"{title_to_check} {metadata_description or ''} " + " ".join(
            d.text for d in manifest.dialogue_tracks
        )
        blocked_hits = contains_blocked_terms(combined_text, self.cfg.safety.blocked_terms)
        if blocked_hits:
            failures.append(f"Policy/trademark violations detected: {blocked_hits}")

        # 7. Asset license check
        if self.repo is not None:
            registered = {a.file_path: a for a in self.repo.list_assets()}
            for sfx in manifest.audio_tracks:
                rec = registered.get(sfx.audio_path)
                if rec is not None and not rec.commercial_allowed:
                    failures.append(f"Unlicensed non-commercial audio asset: {sfx.sound_id}")

        # 8. Repetitive scripts & near-duplicate video checks
        if self.repo is not None:
            cur_ep = self.repo.get_episode(manifest.episode_id)
            cur_script = " ".join(d.text for d in manifest.dialogue_tracks)
            for prev_script in self.repo.list_recent_scripts(limit=25):
                if cur_ep is not None and prev_script.id == cur_ep.script_id:
                    continue
                if prev_script.title == manifest.title and manifest.metadata.get("offline_demo"):
                    continue
                prev_text = " ".join(
                    b.get("dialogue", "") for b in prev_script.script_json.get("beats", [])
                )
                sim = jaccard_similarity(cur_script, prev_text)
                if sim >= self.cfg.quality.script_similarity_threshold:
                    warnings.append(f"High script similarity ({sim:.2f}) with '{prev_script.title}'")

            if frame_hashes:
                for prev_hashes in self.repo.list_recent_frame_hashes(
                    exclude_episode_id=manifest.episode_id, limit=25
                ):
                    pair_sims = [
                        hamming_similarity(a, b) for a, b in zip(frame_hashes, prev_hashes)
                    ]
                    if pair_sims and (sum(pair_sims) / len(pair_sims)) >= self.cfg.quality.frame_duplicate_threshold:
                        failures.append("Rendered video frames are near-duplicates of a previous episode")
                        break

        passed = len(failures) == 0
        if self.repo is not None:
            self.repo.save_quality_report(
                episode_id=manifest.episode_id,
                passed=passed,
                checks=checks,
                failures=failures,
                warnings=warnings,
                frame_hashes=frame_hashes,
            )

        self.logger.info(
            "qa_completed",
            episode_id=manifest.episode_id,
            passed=passed,
            failures=failures,
            warnings=warnings,
        )
        return QualityCheckReport(
            passed=passed,
            checks=checks,
            failures=failures,
            warnings=warnings,
            frame_hashes=frame_hashes,
        )

    @staticmethod
    def _ffprobe_streams(video_path: Path) -> dict[str, Any]:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(video_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        if proc.returncode != 0:
            return {}
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError:
            return {}

    @staticmethod
    def _analyze_audio(video_path: Path) -> tuple[float | None, float]:
        cmd = [
            "ffmpeg",
            "-i",
            str(video_path),
            "-af",
            "volumedetect,silencedetect=noise=-48dB:d=0.8",
            "-f",
            "null",
            "-",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
        stderr = proc.stderr or ""
        max_vol: float | None = None
        m = re.search(r"max_volume:\s*([-\d\.]+)\s*dB", stderr)
        if m:
            try:
                max_vol = float(m.group(1))
            except ValueError:
                pass
        silence_total = sum(
            float(val) for val in re.findall(r"silence_duration:\s*([\d\.]+)", stderr)
        )
        return max_vol, silence_total

    @staticmethod
    def _detect_black_frames(video_path: Path) -> float:
        cmd = [
            "ffmpeg",
            "-i",
            str(video_path),
            "-vf",
            "blackdetect=d=0.4:pix_th=0.10",
            "-an",
            "-f",
            "null",
            "-",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
        stderr = proc.stderr or ""
        return sum(float(val) for val in re.findall(r"black_duration:\s*([\d\.]+)", stderr))

    @staticmethod
    def _sample_frame_hashes(video_path: Path, duration: float, work_dir: Path) -> list[str]:
        if duration <= 0:
            return []
        hashes: list[str] = []
        work_dir.mkdir(parents=True, exist_ok=True)
        for i in range(6):
            ts = max(0.2, duration * ((i + 0.5) / 6.0))
            img_path = work_dir / f"qa_sample_{i}.png"
            cmd = [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.2f}",
                "-i",
                str(video_path),
                "-vframes",
                "1",
                str(img_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
            if proc.returncode == 0 and img_path.exists():
                hashes.append(compute_dhash(img_path))
                img_path.unlink(missing_ok=True)
        return hashes

    @staticmethod
    def _compute_frozen_ratio(frame_hashes: list[str]) -> float:
        if len(frame_hashes) < 2:
            return 0.0
        identical_pairs = sum(
            1
            for a, b in zip(frame_hashes, frame_hashes[1:])
            if hamming_similarity(a, b) >= 0.999
        )
        return identical_pairs / float(len(frame_hashes) - 1)
