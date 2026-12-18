"""FFmpeg audio mixing, ducking, loudnorm, caption burn-in, and vertical MP4 encoding."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from pydantic import BaseModel

from voxelriot.core.config import AppConfig, ensure_within
from voxelriot.production.captions import generate_ass_captions, generate_reference_ass_captions
from voxelriot.timeline.schema import CompiledManifest
from voxelriot.utils.logging import get_logger


class PostProductionResult(BaseModel):
    success: bool
    final_video_path: Path | None = None
    mixed_audio_path: Path | None = None
    subtitle_path: Path | None = None
    duration_sec: float = 0.0
    elapsed_sec: float = 0.0
    error: str | None = None


class PostProducer:
    """Composes mixed ducked audio, animated captions, and vertical H.264/AAC MP4."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.logger = get_logger("voxelriot.production.post")

    def mix_audio(self, manifest: CompiledManifest, out_wav: Path) -> Path:
        """Mix dialogue lines and SFX with automatic sidechain ducking and EBU R128 loudnorm."""
        out_dir = self.cfg.resolve_path(self.cfg.paths.output_dir)
        ensure_within(out_wav, out_dir)
        out_wav.parent.mkdir(parents=True, exist_ok=True)

        sr = self.cfg.tts.sample_rate
        total_dur = manifest.total_duration_sec

        dialogue_cues = [d for d in manifest.dialogue_tracks if Path(d.audio_path).exists()]
        sfx_cues = [s for s in manifest.audio_tracks if Path(s.audio_path).exists()]

        if not dialogue_cues and not sfx_cues:
            # Generate clean silent track of exact episode duration
            cmd = [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"anullsrc=r={sr}:cl=stereo",
                "-t",
                f"{total_dur:.3f}",
                str(out_wav),
            ]
            subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=True)
            return out_wav

        inputs: list[str] = ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", f"anullsrc=r={sr}:cl=stereo"]
        filter_parts: list[str] = []
        dial_labels: list[str] = []
        sfx_labels: list[str] = []
        input_idx = 1

        char_pan_map: dict[str, float] = {}
        for cs in manifest.characters:
            if cs.position:
                char_pan_map[cs.id] = max(-0.55, min(0.55, float(cs.position[0]) / 3.2))

        indoor = manifest.environment not in {"park", "playground", "city_street"}
        for d in dialogue_cues:
            inputs.extend(["-i", str(d.audio_path)])
            delay_ms = max(0, int(round(d.start_sec * 1000)))
            lbl = f"d{input_idx}"
            pan = char_pan_map.get(d.character, 0.0)
            left_g = round(max(0.35, min(1.0, 0.88 - pan * 0.35)), 3)
            right_g = round(max(0.35, min(1.0, 0.88 + pan * 0.35)), 3)
            reverb = ",aecho=0.85:0.78:26:0.12" if indoor else ""
            filter_parts.append(
                f"[{input_idx}:a]aformat=sample_rates={sr}:channel_layouts=stereo,"
                f"pan=stereo|c0={left_g}*c0|c1={right_g}*c1{reverb},adelay={delay_ms}|{delay_ms}[{lbl}]"
            )
            dial_labels.append(f"[{lbl}]")
            input_idx += 1

        for s in sfx_cues:
            inputs.extend(["-i", str(s.audio_path)])
            delay_ms = max(0, int(round(s.start_sec * 1000)))
            lbl = f"s{input_idx}"
            left_g = round(max(0.3, min(1.0, 0.85 - s.pan * 0.45)), 3)
            right_g = round(max(0.3, min(1.0, 0.85 + s.pan * 0.45)), 3)
            if s.sound_id in {"room_ambience", "outdoor_wind"}:
                filter_parts.append(
                    f"[{input_idx}:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},"
                    f"aformat=sample_rates={sr}:channel_layouts=stereo,volume={s.volume_db}dB[{lbl}]"
                )
            else:
                filter_parts.append(
                    f"[{input_idx}:a]aformat=sample_rates={sr}:channel_layouts=stereo,"
                    f"pan=stereo|c0={left_g}*c0|c1={right_g}*c1,"
                    f"volume={s.volume_db}dB,adelay={delay_ms}|{delay_ms}[{lbl}]"
                )
            sfx_labels.append(f"[{lbl}]")
            input_idx += 1

        # Combine dialogue streams first (with normalize=0 so overlapping sums stay predictable)
        if dial_labels:
            if len(dial_labels) == 1:
                filter_parts.append(f"{dial_labels[0]}acopy[dial_bus]")
            else:
                filter_parts.append(
                    f"{''.join(dial_labels)}amix=inputs={len(dial_labels)}:duration=longest:normalize=0[dial_bus]"
                )
        else:
            filter_parts.append("[0:a]acopy[dial_bus]")

        # Combine SFX streams and duck them under dialogue via sidechaincompress
        if sfx_labels:
            if len(sfx_labels) == 1:
                filter_parts.append(f"{sfx_labels[0]}acopy[sfx_bus]")
            else:
                filter_parts.append(
                    f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:duration=longest:normalize=0[sfx_bus]"
                )
            filter_parts.append(
                "[dial_bus]asplit=2[dial_main][dial_sc];"
                "[sfx_bus][dial_sc]sidechaincompress=threshold=0.04:ratio=6:attack=15:release=260[sfx_ducked];"
                "[0:a][dial_main][sfx_ducked]amix=inputs=3:duration=first:normalize=0,"
                f"loudnorm=I={self.cfg.video.target_lufs}:TP={min(-2.0, self.cfg.video.true_peak_db)}:LRA=11,"
                "alimiter=limit=0.78:level=disabled,volume=-1.0dB,aformat=channel_layouts=stereo[aout]"
            )
        else:
            filter_parts.append(
                "[0:a][dial_bus]amix=inputs=2:duration=first:normalize=0,"
                f"loudnorm=I={self.cfg.video.target_lufs}:TP={min(-2.0, self.cfg.video.true_peak_db)}:LRA=11,"
                "alimiter=limit=0.78:level=disabled,volume=-1.0dB,aformat=channel_layouts=stereo[aout]"
            )

        cmd = [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[aout]",
            "-t",
            f"{total_dur:.3f}",
            "-ar",
            "44100",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ]
        subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=True)
        return out_wav

    def produce(
        self,
        manifest: CompiledManifest,
        raw_video_path: Path,
        final_mp4_path: Path,
        work_dir: Path,
        preview: bool = False,
    ) -> PostProductionResult:
        """Execute full post-production: audio mix, animated ASS subtitles, and final MP4 export."""
        t0 = time.monotonic()
        out_dir = self.cfg.resolve_path(self.cfg.paths.output_dir)
        ensure_within(final_mp4_path, out_dir)
        ensure_within(work_dir, out_dir)
        work_dir.mkdir(parents=True, exist_ok=True)
        final_mp4_path.parent.mkdir(parents=True, exist_ok=True)

        target_w = self.cfg.video.preview_width if preview else self.cfg.video.width
        target_h = self.cfg.video.preview_height if preview else self.cfg.video.height
        target_fps = self.cfg.video.preview_fps if preview else min(60, max(24, manifest.fps))

        # Generate scaled manifest view for caption coordinate layout
        caption_manifest = manifest.model_copy(update={"width": target_w, "height": target_h})
        ass_path = work_dir / f"{manifest.episode_id}.ass"
        mixed_wav = work_dir / f"{manifest.episode_id}_mixed.wav"

        try:
            if getattr(self.cfg.video, "subtitle_style", "reference") == "reference":
                generate_reference_ass_captions(caption_manifest, ass_path)
            else:
                generate_ass_captions(caption_manifest, ass_path)
            self.mix_audio(manifest, mixed_wav)

            # Escape path cleanly for FFmpeg ass filter
            escaped_ass = str(ass_path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
            vf = (
                f"fps={target_fps},"
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,"
                f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2,"
                "setsar=1,"
                f"ass='{escaped_ass}'"
            )

            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_video_path),
                "-i",
                str(mixed_wav),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-vf",
                vf,
                "-c:v",
                self.cfg.video.video_codec,
                "-preset",
                "veryfast" if preview else self.cfg.video.preset,
                "-crf",
                str(24 if preview else self.cfg.video.crf),
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                self.cfg.video.audio_codec,
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(final_mp4_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
            if proc.returncode != 0 or not final_mp4_path.exists():
                return PostProductionResult(
                    success=False,
                    elapsed_sec=round(time.monotonic() - t0, 2),
                    error=f"FFmpeg post-production failed: {(proc.stderr or '')[-600:]}",
                )

            elapsed = round(time.monotonic() - t0, 2)
            self.logger.info(
                "post_production_complete",
                episode_id=manifest.episode_id,
                output=str(final_mp4_path),
                elapsed_sec=elapsed,
            )
            return PostProductionResult(
                success=True,
                final_video_path=final_mp4_path,
                mixed_audio_path=mixed_wav,
                subtitle_path=ass_path,
                duration_sec=manifest.total_duration_sec,
                elapsed_sec=elapsed,
            )
        except Exception as exc:
            return PostProductionResult(
                success=False,
                elapsed_sec=round(time.monotonic() - t0, 2),
                error=str(exc),
            )
