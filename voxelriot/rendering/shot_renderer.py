"""Shot-level Godot Movie Maker renderer, persistent shot cache, and FFmpeg assembler."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from voxelriot.audio.sfx import SFXLibrary
from voxelriot.core.config import AppConfig
from voxelriot.production.captions import generate_reference_ass_captions
from voxelriot.timeline.schema import EpisodeManifestV3, ShotSpec
from voxelriot.utils.logging import get_logger
from voxelriot.utils.system import detect_hardware, find_godot_binary


class ShotRenderStatus(BaseModel):
    shot_id: str
    shot_hash: str
    cached: bool
    segment_path: Path
    duration_sec: float
    render_elapsed_sec: float = 0.0


class ShotEpisodeAssembler:
    """Renders, caches, repairs, mixes, and concatenates hierarchical V3 episodes shot-by-shot."""

    def __init__(self, cfg: AppConfig, sfx: SFXLibrary | None = None) -> None:
        self.cfg = cfg
        self.sfx = sfx or SFXLibrary(cfg)
        self.cache_dir = cfg.resolve_path(cfg.paths.data_dir) / "shot_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.logger = get_logger("voxelriot.shot_renderer")

    def _is_valid_clip(self, mp4_path: Path, expected_dur: float) -> bool:
        if not mp4_path.exists() or mp4_path.stat().st_size < 3000:
            return False
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(mp4_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            return False
        try:
            dur = float(proc.stdout.strip())
            return dur >= max(0.25, expected_dur * 0.72)
        except ValueError:
            return False

    def render_shot(
        self,
        shot: ShotSpec,
        work_dir: Path,
        width: int,
        height: int,
        fps: int,
        force: bool = False,
        timeout_sec: int = 120,
    ) -> ShotRenderStatus:
        """Render or reuse cached video segment for one shot; deletes raw AVI immediately."""
        t0 = time.monotonic()
        cached_mp4 = self.cache_dir / f"{shot.shot_id}_{shot.shot_hash}.mp4"
        if not force and self._is_valid_clip(cached_mp4, shot.duration_sec):
            return ShotRenderStatus(
                shot_id=shot.shot_id,
                shot_hash=shot.shot_hash,
                cached=True,
                segment_path=cached_mp4,
                duration_sec=shot.duration_sec,
                render_elapsed_sec=0.0,
            )

        godot_bin = find_godot_binary(self.cfg.env_settings.godot_bin)
        if not godot_bin:
            raise RuntimeError("Godot 4 executable not found.")

        project_dir = self.cfg.resolve_path(self.cfg.paths.godot_dir)
        hw = detect_hardware()
        char_defs = {cid: c.model_dump() for cid, c in self.cfg.characters.items()}
        env_defs = {eid: e.model_dump() for eid, e in self.cfg.environments.items()}

        shot_manifest_dict = shot.to_godot_manifest(
            char_defs=char_defs,
            env_defs=env_defs,
            width=width,
            height=height,
            fps=fps,
        )
        work_dir = work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = (work_dir / f"{shot.shot_id}_manifest.json").resolve()
        raw_avi = (work_dir / f"{shot.shot_id}_raw.avi").resolve()
        manifest_path.write_text(json.dumps(shot_manifest_dict, indent=2), encoding="utf-8")

        if raw_avi.exists():
            raw_avi.unlink()

        total_frames = int(shot_manifest_dict["total_frames"])
        cmd = [
            godot_bin,
            "--path",
            str(project_dir),
            "--write-movie",
            str(raw_avi),
            "--fixed-fps",
            str(fps),
            "--rendering-driver",
            hw.recommended_render_driver,
            "--audio-driver",
            "Dummy",
            "--disable-vsync",
            "--quit-after",
            str(total_frames + 8),
            "--",
            f"--timeline={manifest_path}",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec, check=False)
        if proc.returncode != 0 or not raw_avi.exists() or raw_avi.stat().st_size < 1000:
            raise RuntimeError(f"Godot failed rendering shot {shot.shot_id}: {proc.stderr[-300:]}")

        # Convert raw AVI -> exact aspect-framed shot cache MP4 without stretching!
        # Godot records 1080x1920 natively: for 3:4 (720x960), cleanly crop excess ceiling/floor!
        if shot.aspect_mode == "3:4" or abs((width / max(1, height)) - 0.75) < 0.08:
            vf = (
                f"crop=min(iw\\,ih*3/4):min(ih\\,iw*4/3):(iw-min(iw\\,ih*3/4))/2:max(0\\,(ih-min(ih\\,iw*4/3))*0.28),"
                f"scale={width}:{height}:flags=lanczos,"
                f"fps={fps},setsar=1"
            )
        else:
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},"
                f"fps={fps},setsar=1"
            )

        trans_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_avi),
            "-t",
            f"{shot.duration_sec:.3f}",
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(cached_mp4),
        ]
        t_proc = subprocess.run(trans_cmd, capture_output=True, text=True, timeout=120, check=False)
        raw_avi.unlink(missing_ok=True)
        if t_proc.returncode != 0 or not cached_mp4.exists():
            raise RuntimeError(f"FFmpeg shot encode failed for {shot.shot_id}: {t_proc.stderr[-300:]}")

        return ShotRenderStatus(
            shot_id=shot.shot_id,
            shot_hash=shot.shot_hash,
            cached=False,
            segment_path=cached_mp4,
            duration_sec=shot.duration_sec,
            render_elapsed_sec=round(time.monotonic() - t0, 2),
        )

    def mix_episode_audio(self, manifest: EpisodeManifestV3, out_wav: Path) -> Path:
        """Mix continuous narration, character dialogue, multi-layer SFX & ducked music bed."""
        self.sfx.ensure_all_generated()
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        total_dur = max(1.0, manifest.total_duration_sec)
        sr = 44100

        inputs: list[str] = ["-f", "lavfi", "-i", f"anullsrc=r={sr}:cl=stereo"]
        filter_parts: list[str] = []
        voice_labels: list[str] = []
        sfx_labels: list[str] = []
        input_idx = 1

        # Add continuous subtle upbeat comedy bed across whole video (ducked gently under voice)
        has_horror = any(s.lighting == "horror_comedy" for s in manifest.shots)
        music_id = "music_spooky_bed" if has_horror else "music_comedy_bed"
        music_wav = self.sfx.resolve(music_id)
        inputs.extend(["-stream_loop", "-1", "-i", str(music_wav)])
        m_lbl = f"s{input_idx}"
        filter_parts.append(
            f"[{input_idx}:a]aformat=sample_rates={sr}:channel_layouts=stereo,volume=-19.0dB[{m_lbl}]"
        )
        sfx_labels.append(f"[{m_lbl}]")
        input_idx += 1

        # Spoken narration / dialogue clips placed on exact timeline timestamps
        for idx, sh in enumerate(manifest.shots):
            if sh.audio_path and Path(sh.audio_path).exists():
                inputs.extend(["-i", sh.audio_path])
                delay_ms = max(0, int(round(sh.start_sec * 1000.0)))
                lbl = f"v{idx}"
                filter_parts.append(
                    f"[{input_idx}:a]aformat=sample_rates={sr}:channel_layouts=stereo,"
                    f"volume=1.5dB,adelay={delay_ms}|{delay_ms}[{lbl}]"
                )
                voice_labels.append(f"[{lbl}]")
                input_idx += 1

            if sh.sfx:
                sfx_wav = self.sfx.resolve(sh.sfx)
                inputs.extend(["-i", str(sfx_wav)])
                delay_ms = max(0, int(round((sh.start_sec + sh.sfx_start) * 1000.0)))
                lbl = f"fx{idx}"
                filter_parts.append(
                    f"[{input_idx}:a]aformat=sample_rates={sr}:channel_layouts=stereo,"
                    f"volume=-5.5dB,adelay={delay_ms}|{delay_ms}[{lbl}]"
                )
                sfx_labels.append(f"[{lbl}]")
                input_idx += 1

        if voice_labels:
            if len(voice_labels) == 1:
                filter_parts.append(f"{voice_labels[0]}acopy[voice_bus]")
            else:
                filter_parts.append(
                    f"{''.join(voice_labels)}amix=inputs={len(voice_labels)}:duration=longest:normalize=0[voice_bus]"
                )
        else:
            filter_parts.append("[0:a]acopy[voice_bus]")

        if len(sfx_labels) == 1:
            filter_parts.append(f"{sfx_labels[0]}acopy[sfx_bus]")
        else:
            filter_parts.append(
                f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:duration=longest:normalize=0[sfx_bus]"
            )

        filter_parts.append(
            "[voice_bus]asplit=2[v_main][v_sc];"
            "[sfx_bus][v_sc]sidechaincompress=threshold=0.035:ratio=6:attack=15:release=260[sfx_ducked];"
            "[0:a][v_main][sfx_ducked]amix=inputs=3:duration=first:normalize=0,"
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
            str(sr),
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ]
        subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=True)
        return out_wav

    def assemble_episode(
        self,
        manifest: EpisodeManifestV3,
        final_mp4_path: Path,
        work_dir: Path,
        force_shots: set[str] | None = None,
    ) -> dict[str, Any]:
        """Render missing/invalid shots from cache, concatenate seamlessly, and burn reference subtitles."""
        t0 = time.monotonic()
        work_dir = work_dir.resolve()
        final_mp4_path = final_mp4_path.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        final_mp4_path.parent.mkdir(parents=True, exist_ok=True)
        force_set = force_shots or set()

        statuses: list[ShotRenderStatus] = []
        concat_lines: list[str] = []
        for sh in manifest.shots:
            st = self.render_shot(
                shot=sh,
                work_dir=work_dir / "shots",
                width=manifest.width,
                height=manifest.height,
                fps=manifest.fps,
                force=sh.shot_id in force_set,
            )
            statuses.append(st)
            escaped = str(st.segment_path).replace("'", "'\\''")
            concat_lines.append(f"file '{escaped}'")

        concat_txt = work_dir / f"{manifest.episode_id}_concat.txt"
        concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

        concat_mp4 = work_dir / f"{manifest.episode_id}_video_only.mp4"
        concat_cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            str(concat_mp4),
        ]
        c_proc = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=120, check=False)
        if c_proc.returncode != 0:
            raise RuntimeError(f"FFmpeg concat failed: {c_proc.stderr[-300:]}")

        mixed_wav = work_dir / f"{manifest.episode_id}_mixed.wav"
        self.mix_episode_audio(manifest, mixed_wav)

        ass_path = work_dir / f"{manifest.episode_id}_ref.ass"
        generate_reference_ass_captions(manifest, ass_path)

        escaped_ass = str(ass_path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        final_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(concat_mp4),
            "-i",
            str(mixed_wav),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-vf",
            f"ass='{escaped_ass}'",
            "-c:v",
            "libx264",
            "-preset",
            self.cfg.video.preset,
            "-crf",
            str(self.cfg.video.crf),
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(final_mp4_path),
        ]
        f_proc = subprocess.run(final_cmd, capture_output=True, text=True, timeout=240, check=False)
        if f_proc.returncode != 0 or not final_mp4_path.exists():
            raise RuntimeError(f"Final episode encode failed: {f_proc.stderr[-350:]}")

        concat_mp4.unlink(missing_ok=True)
        cache_hits = sum(1 for s in statuses if s.cached)
        return {
            "final_mp4": str(final_mp4_path),
            "shots_total": len(statuses),
            "shots_cached": cache_hits,
            "shots_rendered": len(statuses) - cache_hits,
            "elapsed_sec": round(time.monotonic() - t0, 2),
        }
