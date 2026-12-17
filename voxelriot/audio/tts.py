"""Local TTS synthesis, WAV caching, amplitude lip-sync envelopes, and word timing."""

from __future__ import annotations

import hashlib
import math
import platform
import re
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from pydantic import BaseModel, Field

from voxelriot.core.config import AppConfig, CharacterVoice
from voxelriot.database.repository import Repository
from voxelriot.timeline.schema import WordTiming
from voxelriot.utils.logging import get_logger


class TTSResult(BaseModel):
    """Synthesized dialogue line metadata and animation envelopes."""

    audio_path: Path
    duration_sec: float
    sample_rate: int
    provider: str
    cached: bool = False
    lip_sync_frames: list[float] = Field(default_factory=list)
    word_timings: list[WordTiming] = Field(default_factory=list)


def measure_wav_duration(wav_path: Path) -> tuple[float, int]:
    """Return exact duration in seconds and sample rate of a WAV file."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return (frames / float(rate) if rate > 0 else 0.0), rate


def extract_lip_sync_envelope(wav_path: Path, fps: int = 30) -> list[float]:
    """Compute normalized per-frame [0..1] mouth openness from WAV RMS energy."""
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())

    if not raw or rate <= 0:
        return [0.0]

    dtype = np.int16 if sampwidth == 2 else np.uint8
    samples = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    if sampwidth == 2:
        samples /= 32768.0
    else:
        samples = (samples - 128.0) / 128.0

    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)

    total_frames = max(1, int(math.ceil((len(samples) / float(rate)) * fps)))
    samples_per_frame = max(1, int(rate / fps))
    rms_values: list[float] = []
    for i in range(total_frames):
        start = i * samples_per_frame
        end = min(len(samples), start + samples_per_frame)
        chunk = samples[start:end]
        if len(chunk) == 0:
            rms_values.append(0.0)
        else:
            rms_values.append(float(np.sqrt(np.mean(chunk * chunk))))

    peak = max(rms_values) if rms_values else 0.0
    if peak < 1e-4:
        return [0.0] * len(rms_values)

    # Slight compression curve so conversational syllables open the mouth visibly.
    normalized = [min(1.0, (v / peak) ** 0.65) for v in rms_values]
    smoothed: list[float] = []
    prev = 0.0
    for val in normalized:
        val_clean = 0.0 if val < 0.08 else val
        cur = 0.45 * prev + 0.55 * val_clean
        smoothed.append(round(cur, 3))
        prev = cur
    return smoothed


def estimate_word_timings(
    text: str,
    duration_sec: float,
    wav_path: Path | None = None,
    use_whisper: bool = False,
) -> list[WordTiming]:
    """Generate accurate word-level timings (optional faster-whisper or weighted proportional)."""
    words = [w for w in re.findall(r"\S+", text.strip()) if w]
    if not words or duration_sec <= 0:
        return []

    if use_whisper and wav_path is not None and wav_path.exists():
        try:
            from faster_whisper import WhisperModel  # type: ignore

            model = WhisperModel("tiny.en", device="cpu", compute_type="int8")
            segments, _ = model.transcribe(str(wav_path), word_timestamps=True)
            aligned: list[WordTiming] = []
            for seg in segments:
                for w in getattr(seg, "words", []) or []:
                    aligned.append(
                        WordTiming(
                            word=str(w.word).strip(),
                            start_sec=round(float(w.start), 3),
                            end_sec=round(float(w.end), 3),
                        )
                    )
            if aligned:
                return aligned
        except Exception:
            pass

    # Weighted by syllable/character length with brief leading/trailing margin.
    lead = min(0.06, duration_sec * 0.04)
    tail = min(0.08, duration_sec * 0.06)
    usable = max(0.1, duration_sec - lead - tail)
    weights = [max(1.5, len(re.sub(r"[^A-Za-z0-9]", "", w)) + (1.2 if w.endswith((",", "!", "?", ".")) else 0.0)) for w in words]
    total_w = sum(weights)

    cursor = lead
    timings: list[WordTiming] = []
    for word, w in zip(words, weights):
        span = usable * (w / total_w)
        timings.append(
            WordTiming(
                word=word,
                start_sec=round(cursor, 3),
                end_sec=round(min(duration_sec, cursor + span), 3),
            )
        )
        cursor += span
    return timings


class TTSEngine:
    """Multi-backend local TTS synthesizer with SQLite + disk caching."""

    def __init__(self, cfg: AppConfig, repo: Repository | None = None) -> None:
        self.cfg = cfg
        self.repo = repo
        self.logger = get_logger("voxelriot.audio.tts")
        self.cache_dir = cfg.resolve_path(cfg.paths.data_dir) / "audio_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.voices_dir = cfg.resolve_path(cfg.paths.assets_dir) / "voices"
        self.voices_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_provider(self, voice: CharacterVoice) -> str:
        pref = self.cfg.tts.provider
        if pref in {"piper", "macos_say", "synth"}:
            return pref
        # Auto mode: prefer Piper when model exists on disk, else macOS say, else synth.
        piper_onnx = self.voices_dir / f"{voice.piper_model}.onnx"
        if not piper_onnx.exists():
            # Allow shared downloaded Piper model when per-character model isn't pulled yet
            any_onnx = sorted(self.voices_dir.glob("*.onnx"))
            piper_onnx = any_onnx[0] if any_onnx else piper_onnx
        if piper_onnx.exists() and (self._has_piper_module() or shutil.which("piper")):
            return "piper"
        if platform.system() == "Darwin" and shutil.which("say") and shutil.which("ffmpeg"):
            return "macos_say"
        return "synth"

    @staticmethod
    def _has_piper_module() -> bool:
        try:
            import piper_tts  # type: ignore  # noqa: F401

            return True
        except Exception:
            return False

    def synthesize(
        self,
        character_id: str,
        text: str,
        fps: int = 30,
        force_provider: str | None = None,
    ) -> TTSResult:
        """Synthesize a single dialogue line WAV with per-character voice shaping."""
        clean_text = " ".join(text.strip().split())
        char_def = self.cfg.characters.get(character_id)
        voice = char_def.voice if char_def else CharacterVoice()
        provider = force_provider or self._resolve_provider(voice)

        text_hash = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()[:16]
        cache_payload = (
            f"{character_id}|{provider}|{voice.macos_voice}|{voice.piper_model}|"
            f"{voice.pitch_semitones}|{voice.speed_rate}|{voice.volume_db}|{clean_text}"
        )
        cache_key = hashlib.sha256(cache_payload.encode("utf-8")).hexdigest()[:32]
        out_wav = self.cache_dir / f"{character_id}_{cache_key}.wav"

        if self.cfg.tts.cache_enabled and out_wav.exists() and out_wav.stat().st_size > 1000:
            dur, sr = measure_wav_duration(out_wav)
            if dur >= 0.15:
                return TTSResult(
                    audio_path=out_wav,
                    duration_sec=dur,
                    sample_rate=sr,
                    provider=provider,
                    cached=True,
                    lip_sync_frames=extract_lip_sync_envelope(out_wav, fps=fps),
                    word_timings=estimate_word_timings(
                        clean_text,
                        dur,
                        wav_path=out_wav,
                        use_whisper=self.cfg.tts.use_whisper_alignment,
                    ),
                )
            out_wav.unlink(missing_ok=True)

        if provider == "piper":
            ok = self._synth_piper(character_id, clean_text, voice, out_wav)
            if not ok:
                provider = "macos_say" if platform.system() == "Darwin" and shutil.which("say") else "synth"

        if provider == "macos_say":
            ok = self._synth_macos_say(character_id, clean_text, voice, out_wav)
            if not ok:
                provider = "synth"

        if provider == "synth":
            self._synth_formant_fallback(clean_text, voice, out_wav)

        dur, sr = measure_wav_duration(out_wav)
        if self.repo is not None:
            self.repo.save_audio_cache(
                cache_key=cache_key,
                character_id=character_id,
                provider=provider,
                text_hash=text_hash,
                file_path=str(out_wav),
                duration_sec=dur,
                sample_rate=sr,
            )

        self.logger.info(
            "tts_synthesized",
            character=character_id,
            provider=provider,
            duration_sec=round(dur, 2),
        )
        return TTSResult(
            audio_path=out_wav,
            duration_sec=dur,
            sample_rate=sr,
            provider=provider,
            cached=False,
            lip_sync_frames=extract_lip_sync_envelope(out_wav, fps=fps),
            word_timings=estimate_word_timings(
                clean_text,
                dur,
                wav_path=out_wav,
                use_whisper=self.cfg.tts.use_whisper_alignment,
            ),
        )

    def _synth_piper(
        self,
        character_id: str,
        text: str,
        voice: CharacterVoice,
        out_wav: Path,
    ) -> bool:
        model_path = self.voices_dir / f"{voice.piper_model}.onnx"
        if not model_path.exists():
            any_onnx = sorted(self.voices_dir.glob("*.onnx"))
            if not any_onnx:
                return False
            model_path = any_onnx[0]
        try:
            from piper_tts.config import SynthesisConfig  # type: ignore
            from piper_tts.voice import PiperVoice  # type: ignore

            pv = PiperVoice.load(str(model_path))
            syn_cfg = SynthesisConfig(length_scale=1.0 / max(0.6, min(1.6, voice.speed_rate)))
            raw_wav = out_wav.with_suffix(".raw.wav")
            with wave.open(str(raw_wav), "wb") as wf:
                pv.synthesize_wav(text, wf, syn_config=syn_cfg, set_wav_format=True)
            self._apply_ffmpeg_voice_fx(
                raw_wav,
                out_wav,
                voice,
                is_glitch=(character_id == "glitch"),
            )
            raw_wav.unlink(missing_ok=True)
            if out_wav.exists():
                dur, _ = measure_wav_duration(out_wav)
                if dur >= 0.15:
                    return True
                out_wav.unlink(missing_ok=True)
            return False
        except Exception as exc:
            self.logger.warning("piper_synth_failed", error=str(exc))
            return False

    def _synth_macos_say(
        self,
        character_id: str,
        text: str,
        voice: CharacterVoice,
        out_wav: Path,
    ) -> bool:
        raw_aiff = out_wav.with_suffix(".aiff")
        wpm = max(120, min(280, int(185 * voice.speed_rate)))
        cmd = ["say", "-v", voice.macos_voice, "-r", str(wpm), "-o", str(raw_aiff), text]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
            if proc.returncode != 0 or not raw_aiff.exists():
                # Retry with default system voice if named voice isn't installed
                fallback_cmd = ["say", "-r", str(wpm), "-o", str(raw_aiff), text]
                proc = subprocess.run(fallback_cmd, capture_output=True, text=True, timeout=30, check=False)
                if proc.returncode != 0 or not raw_aiff.exists():
                    return False

            self._apply_ffmpeg_voice_fx(
                raw_aiff,
                out_wav,
                voice,
                is_glitch=(character_id == "glitch"),
            )
            raw_aiff.unlink(missing_ok=True)
            if out_wav.exists():
                dur, _ = measure_wav_duration(out_wav)
                if dur >= 0.15:
                    return True
                out_wav.unlink(missing_ok=True)
            return False
        except Exception as exc:
            self.logger.warning("macos_say_failed", error=str(exc))
            raw_aiff.unlink(missing_ok=True)
            return False

    def _apply_ffmpeg_voice_fx(
        self,
        src_path: Path,
        dst_wav: Path,
        voice: CharacterVoice,
        is_glitch: bool = False,
    ) -> None:
        sr = self.cfg.tts.sample_rate
        pitch_ratio = 2.0 ** (voice.pitch_semitones / 12.0)
        filters: list[str] = [f"aresample={sr}"]
        if abs(pitch_ratio - 1.0) > 0.01:
            # Pitch-shift cleanly while preserving natural duration using asetrate + atempo
            filters.append(f"asetrate={int(sr * pitch_ratio)}")
            inv = 1.0 / pitch_ratio
            while inv > 2.0:
                filters.append("atempo=2.0")
                inv /= 2.0
            while inv < 0.5:
                filters.append("atempo=0.5")
                inv /= 0.5
            filters.append(f"atempo={inv:.4f}")
            filters.append(f"aresample={sr}")
        if is_glitch:
            filters.append("aecho=0.8:0.7:28:0.45")
        if abs(voice.volume_db) > 0.1:
            filters.append(f"volume={voice.volume_db}dB")

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(src_path),
            "-af",
            ",".join(filters),
            "-ac",
            "1",
            "-ar",
            str(sr),
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ]
        subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True)

    def _synth_formant_fallback(
        self,
        text: str,
        voice: CharacterVoice,
        out_wav: Path,
    ) -> None:
        """Pure-NumPy syllable formant synthesizer when external TTS is unavailable."""
        sr = self.cfg.tts.sample_rate
        words = max(1, len(text.split()))
        dur = max(1.1, min(6.5, (words * 0.34) / max(0.5, voice.speed_rate)))
        n_samples = int(dur * sr)
        t = np.linspace(0.0, dur, n_samples, endpoint=False)
        base_f0 = 155.0 * (2.0 ** (voice.pitch_semitones / 12.0))
        syllable_rate = max(3.5, words / dur * 1.8)
        env = np.clip(np.sin(np.pi * syllable_rate * t) ** 2, 0.05, 1.0)
        # Fade edges cleanly
        fade = min(int(0.04 * sr), n_samples // 4)
        env[:fade] *= np.linspace(0.0, 1.0, fade)
        env[-fade:] *= np.linspace(1.0, 0.0, fade)

        f0 = base_f0 + 18.0 * np.sin(2.0 * np.pi * 2.2 * t)
        phase = 2.0 * np.pi * np.cumsum(f0) / sr
        signal = (0.55 * np.sin(phase) + 0.30 * np.sin(2.0 * phase) + 0.15 * np.sin(3.0 * phase)) * env * 0.55
        pcm = (np.clip(signal, -1.0, 1.0) * 32767.0).astype(np.int16)
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())
