"""Procedural cartoon SFX synthesizer and asset license manifest manager."""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository

SFX_IDS: tuple[str, ...] = (
    "cartoon_impact",
    "dramatic_sting",
    "footstep",
    "door_open",
    "door_slam",
    "falling_whistle",
    "surprise_boing",
    "awkward_silence",
    "notification_ding",
    "whoosh",
    "cartoon_explosion",
    "glitch_zap",
    "room_ambience",
    "chuckle_pop",
    "creaky_door",
    "thunder_rumble",
    "outdoor_wind",
    "music_comedy_bed",
    "music_spooky_bed",
    "power_up_charge",
    "electric_crack",
    "wifi_connect_chime",
    "crowd_gasp",
    "crowd_cheer",
    "crowd_clap",
    "transformation_whoosh",
    "sparkle_chime",
)


def _write_mono_wav(path: Path, samples: np.ndarray, sample_rate: int = 22050) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(samples))) if len(samples) else 1.0
    if peak > 0.95:
        samples = samples * (0.92 / peak)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return len(pcm) / float(sample_rate)


class SFXLibrary:
    """Generates and resolves licensed original procedural cartoon sound effects."""

    def __init__(self, cfg: AppConfig, repo: Repository | None = None) -> None:
        self.cfg = cfg
        self.repo = repo
        self.sounds_dir = cfg.resolve_path(cfg.paths.assets_dir) / "sounds"
        self.licenses_dir = cfg.resolve_path(cfg.paths.assets_dir) / "licenses"
        self.sounds_dir.mkdir(parents=True, exist_ok=True)
        self.licenses_dir.mkdir(parents=True, exist_ok=True)
        self.sample_rate = cfg.tts.sample_rate

    def ensure_all_generated(self) -> dict[str, Path]:
        """Generate all registered procedural SFX WAVs and write the license manifest."""
        paths: dict[str, Path] = {}
        license_entries: list[dict[str, object]] = []
        for sound_id in SFX_IDS:
            out_path = self.sounds_dir / f"{sound_id}.wav"
            if not out_path.exists():
                dur = self._generate_sound(sound_id, out_path)
            else:
                with wave.open(str(out_path), "rb") as wf:
                    dur = wf.getnframes() / float(wf.getframerate())
            paths[sound_id] = out_path
            license_entries.append(
                {
                    "id": f"sfx_{sound_id}",
                    "type": "sound",
                    "file": f"assets/sounds/{sound_id}.wav",
                    "license": "Procedural-Original-MIT",
                    "commercial_allowed": True,
                    "source": "VoxelRiot Procedural Audio Synth",
                    "duration_sec": round(dur, 3),
                }
            )
            if self.repo is not None:
                self.repo.register_asset(
                    asset_id=f"sfx_{sound_id}",
                    asset_type="sound",
                    name=sound_id,
                    file_path=str(out_path),
                    license_name="Procedural-Original-MIT",
                    source="VoxelRiot Procedural Audio Synth",
                    commercial_allowed=True,
                    metadata={"duration_sec": round(dur, 3)},
                )

        manifest_file = self.licenses_dir / "manifest.json"
        manifest_file.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "studio": "VoxelRiot",
                    "assets": license_entries,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return paths

    def resolve(self, sound_id: str) -> Path:
        """Return path to a sound WAV, generating the procedural library if needed."""
        clean_id = sound_id if sound_id in SFX_IDS else "cartoon_impact"
        target = self.sounds_dir / f"{clean_id}.wav"
        if not target.exists():
            self.ensure_all_generated()
        return target

    def _generate_sound(self, sound_id: str, out_path: Path) -> float:
        sr = self.sample_rate
        rng = np.random.default_rng(abs(hash(sound_id)) % (2**31))

        if sound_id == "cartoon_impact":
            t = np.linspace(0.0, 0.45, int(sr * 0.45), endpoint=False)
            freq = 180.0 * np.exp(-9.0 * t) + 45.0
            thump = np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-8.5 * t)
            pop = np.sin(2.0 * np.pi * 620.0 * t) * np.exp(-24.0 * t) * 0.4
            noise = rng.normal(0.0, 0.2, len(t)) * np.exp(-18.0 * t)
            sig = thump + pop + noise
        elif sound_id == "dramatic_sting":
            t = np.linspace(0.0, 0.9, int(sr * 0.9), endpoint=False)
            env = np.exp(-3.2 * t)
            sig = (
                0.4 * np.sin(2 * np.pi * 220 * t)
                + 0.35 * np.sin(2 * np.pi * 233.08 * t)
                + 0.3 * np.sin(2 * np.pi * 311.13 * t)
            ) * env
        elif sound_id == "surprise_boing":
            t = np.linspace(0.0, 0.65, int(sr * 0.65), endpoint=False)
            freq = 240.0 + 380.0 * (1.0 - np.exp(-6.0 * t)) + 45.0 * np.sin(2 * np.pi * 24.0 * t)
            sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-3.8 * t) * 0.75
        elif sound_id == "falling_whistle":
            t = np.linspace(0.0, 0.95, int(sr * 0.95), endpoint=False)
            freq = 1350.0 * np.exp(-1.55 * t)
            sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.sin(np.pi * t / 0.95) * 0.6
        elif sound_id == "whoosh":
            t = np.linspace(0.0, 0.42, int(sr * 0.42), endpoint=False)
            noise = rng.normal(0.0, 1.0, len(t))
            kernel = np.ones(16) / 16.0
            filtered = np.convolve(noise, kernel, mode="same")
            env = np.sin(np.pi * t / 0.42) ** 1.5
            sig = filtered * env * 0.85
        elif sound_id == "notification_ding":
            t = np.linspace(0.0, 0.55, int(sr * 0.55), endpoint=False)
            sig = (
                0.65 * np.sin(2 * np.pi * 1046.5 * t)
                + 0.35 * np.sin(2 * np.pi * 1567.98 * t)
            ) * np.exp(-6.0 * t)
        elif sound_id == "chuckle_pop":
            t = np.linspace(0.0, 0.38, int(sr * 0.38), endpoint=False)
            bursts = (
                np.exp(-((t - 0.06) ** 2) / 0.0005)
                + np.exp(-((t - 0.16) ** 2) / 0.0005)
                + np.exp(-((t - 0.27) ** 2) / 0.0006)
            )
            sig = np.sin(2 * np.pi * 520.0 * t) * bursts * 0.65
        elif sound_id == "cartoon_explosion":
            t = np.linspace(0.0, 0.85, int(sr * 0.85), endpoint=False)
            noise = rng.normal(0.0, 0.9, len(t))
            low = np.sin(2 * np.pi * 65.0 * t) * 0.8
            sig = (noise * 0.6 + low) * np.exp(-3.6 * t)
        elif sound_id == "glitch_zap":
            t = np.linspace(0.0, 0.4, int(sr * 0.4), endpoint=False)
            carrier = np.sign(np.sin(2 * np.pi * (440.0 + 380.0 * np.sin(2 * np.pi * 35.0 * t)) * t))
            sig = carrier * np.exp(-6.5 * t) * 0.45
        elif sound_id in {"door_open", "door_slam"}:
            dur = 0.35 if sound_id == "door_slam" else 0.48
            t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
            thud = np.sin(2 * np.pi * 95.0 * t) * np.exp(-12.0 * t)
            creak = np.sin(2 * np.pi * (300.0 + 110.0 * t) * t) * 0.25 if sound_id == "door_open" else 0.0
            sig = thud + creak + rng.normal(0.0, 0.18, len(t)) * np.exp(-14.0 * t)
        elif sound_id == "footstep":
            t = np.linspace(0.0, 0.14, int(sr * 0.14), endpoint=False)
            sig = (np.sin(2 * np.pi * 120.0 * t) + rng.normal(0.0, 0.25, len(t))) * np.exp(-24.0 * t)
        elif sound_id == "awkward_silence":
            t = np.linspace(0.0, 0.75, int(sr * 0.75), endpoint=False)
            chirp = ((np.sin(2 * np.pi * 32.0 * t) > 0).astype(float)) * np.sin(2 * np.pi * 4100.0 * t)
            env = np.exp(-((t - 0.35) ** 2) / 0.025)
            sig = chirp * env * 0.12
        elif sound_id == "creaky_door":
            t = np.linspace(0.0, 0.85, int(sr * 0.85), endpoint=False)
            wobble = 210.0 + 95.0 * np.sin(2 * np.pi * 7.5 * t) + 60.0 * t
            harm = np.sin(2 * np.pi * np.cumsum(wobble) / sr) + 0.45 * np.sin(4 * np.pi * np.cumsum(wobble) / sr)
            sig = harm * np.sin(np.pi * t / 0.85) * 0.38
        elif sound_id == "thunder_rumble":
            t = np.linspace(0.0, 1.8, int(sr * 1.8), endpoint=False)
            raw_n = rng.normal(0.0, 1.0, len(t))
            kernel = np.ones(48) / 48.0
            rumble = np.convolve(raw_n, kernel, mode="same")
            sub = np.sin(2 * np.pi * (48.0 + 18.0 * np.sin(2 * np.pi * 1.8 * t)) * t)
            crack = rng.normal(0.0, 0.7, len(t)) * np.exp(-16.0 * t)
            sig = (rumble * 2.2 + sub * 0.35) * np.exp(-1.3 * t) + crack
        elif sound_id == "outdoor_wind":
            t = np.linspace(0.0, 3.0, int(sr * 3.0), endpoint=False)
            raw_n = rng.normal(0.0, 0.25, len(t))
            kernel = np.ones(64) / 64.0
            breeze = np.convolve(raw_n, kernel, mode="same")
            swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.35 * t)
            sig = breeze * swell * 0.35
        elif sound_id == "music_comedy_bed":
            # Bouncy marimba-style light comedy plucks (8 bars / 4.0s seamless loop)
            dur = 4.0
            t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
            notes = [261.63, 329.63, 392.00, 329.63, 293.66, 349.23, 440.00, 392.00]
            sig = np.zeros_like(t)
            step = dur / len(notes)
            for idx, freq in enumerate(notes):
                mask = (t >= idx * step) & (t < (idx + 1) * step)
                lt = t[mask] - idx * step
                pluck = np.sin(2 * np.pi * freq * lt) * 0.7 + np.sin(4 * np.pi * freq * lt) * 0.22
                sig[mask] = pluck * np.exp(-7.5 * lt) * 0.16
        elif sound_id == "power_up_charge":
            t = np.linspace(0.0, 1.1, int(sr * 1.1), endpoint=False)
            freq = 160.0 + 720.0 * (t / 1.1) ** 1.7
            sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.linspace(0.15, 0.75, len(t))
        elif sound_id in ("electric_crack", "transformation_whoosh"):
            t = np.linspace(0.0, 0.55, int(sr * 0.55), endpoint=False)
            noise = rng.normal(0.0, 0.35, len(t)) * np.exp(-5.0 * t)
            mod = np.sin(2 * np.pi * (480.0 + 620.0 * np.sin(38.0 * t)) * t) * np.exp(-6.0 * t) * 0.45
            sig = noise + mod
        elif sound_id in ("wifi_connect_chime", "sparkle_chime"):
            t = np.linspace(0.0, 0.65, int(sr * 0.65), endpoint=False)
            part1 = np.sin(2 * np.pi * 880.0 * t) * np.exp(-9.0 * t) * 0.38
            mask = t > 0.14
            part2 = np.zeros_like(t)
            part2[mask] = np.sin(2 * np.pi * 1318.5 * (t[mask] - 0.14)) * np.exp(-8.0 * (t[mask] - 0.14)) * 0.45
            sig = part1 + part2
        elif sound_id == "crowd_gasp":
            t = np.linspace(0.0, 0.65, int(sr * 0.65), endpoint=False)
            env = np.sin(np.pi * t / 0.65)
            sig = rng.normal(0.0, 0.18, len(t)) * env + np.sin(2 * np.pi * 340.0 * t) * env * 0.12
        elif sound_id in ("crowd_cheer", "crowd_clap"):
            t = np.linspace(0.0, 1.4, int(sr * 1.4), endpoint=False)
            env = np.sin(np.pi * np.clip(t / 1.4, 0.0, 1.0)) ** 0.7
            bursts = (np.sin(2 * np.pi * 14.0 * t) > 0.2).astype(np.float32) * 0.16 + 0.12
            sig = rng.normal(0.0, 1.0, len(t)) * bursts * env
        elif sound_id == "music_spooky_bed":
            # Playful spooky pizzicato & eerie pad (4.0s loop)
            dur = 4.0
            t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
            notes = [220.0, 261.63, 233.08, 196.0, 220.0, 311.13, 293.66, 207.65]
            sig = 0.04 * np.sin(2 * np.pi * 110.0 * t)
            step = dur / len(notes)
            for idx, freq in enumerate(notes):
                mask = (t >= idx * step) & (t < (idx + 1) * step)
                lt = t[mask] - idx * step
                sig[mask] += np.sin(2 * np.pi * freq * lt) * np.exp(-9.0 * lt) * 0.14
        else:  # room_ambience
            t = np.linspace(0.0, 2.0, int(sr * 2.0), endpoint=False)
            sig = rng.normal(0.0, 0.008, len(t))

        return _write_mono_wav(out_path, sig, sample_rate=sr)
