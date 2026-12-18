"""Tests for VoxelRiot 2.0 Writers' Room, Visemes, Visual QA, Revision Engine, Render Backends, and API v2."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from voxelriot.agents.pipeline import run_creative_pipeline
from voxelriot.audio.tts import TTSEngine, apply_pronunciation_dict
from voxelriot.core.config import AppConfig, PathsConfig, load_config
from voxelriot.core.revision import TargetedRevisionEngine
from voxelriot.database.repository import Repository
from voxelriot.database.session import DatabaseManager
from voxelriot.api.app import create_app
from voxelriot.quality.checker import QualityCheckReport
from voxelriot.quality.visual_inspector import VisualInspector
from voxelriot.rendering.backend import RENDER_PRESETS, list_backend_capabilities
from voxelriot.story.generator import OfflineStoryGenerator
from voxelriot.timeline.compiler import TimelineCompiler


def _setup_repo(tmp_path: Path) -> tuple[AppConfig, DatabaseManager, Repository]:
    cfg = load_config()
    cfg.paths = PathsConfig(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        logs_dir=tmp_path / "logs",
        assets_dir=cfg.resolve_path(cfg.paths.assets_dir),
        schemas_dir=tmp_path / "schemas",
        godot_dir=cfg.resolve_path(cfg.paths.godot_dir),
    )
    cfg.ensure_directories()
    db = DatabaseManager(f"sqlite:///{tmp_path / 'test.db'}")
    db.init_db()
    repo = Repository(db)
    repo.sync_registries(cfg)
    return cfg, db, repo


def test_pronunciation_dict_and_viseme_compilation(tmp_path: Path) -> None:
    cfg, db, repo = _setup_repo(tmp_path)
    assert "Blockheads dot E X E" in apply_pronunciation_dict("Welcome to Blockheads.exe!")

    tts = TTSEngine(cfg, repo=repo)
    res = tts.synthesize("benny", "Hello there!", force_provider="synth")
    assert res.audio_path.exists()
    assert len(res.viseme_frames) > 0

    script = OfflineStoryGenerator(cfg).generate_script(seed=10)
    assert len(script.beats) >= 6
    _s, draft, _pub, _sid = run_creative_pipeline(cfg, repo, offline=True, seed=10)
    manifest = TimelineCompiler(cfg, repo=repo, tts=tts).compile(draft, preview=True)
    assert manifest.schema_version in {"2.0", "3.0"}
    assert len(manifest.dialogue_tracks) >= 5
    assert any(len(d.viseme_frames) > 0 for d in manifest.dialogue_tracks)
    assert len(manifest.reaction_tracks) > 0
    assert len(manifest.shot_list) == len(manifest.camera_tracks)
    assert any(c.bus == "music" for c in manifest.audio_tracks)
    db.dispose()


def test_visual_inspector_and_targeted_revision(tmp_path: Path) -> None:
    cfg, db, repo = _setup_repo(tmp_path)
    _s, draft, _pub, _sid = run_creative_pipeline(cfg, repo, offline=True, seed=11)
    tts = TTSEngine(cfg, repo=repo)
    manifest = TimelineCompiler(cfg, repo=repo, tts=tts).compile(draft, preview=True)

    # Collapse camera shots & lighting to trigger targeted revision actions cleanly
    for cam in manifest.camera_tracks:
        cam.shot_type = "wide_shot"
    for anim in manifest.animation_tracks:
        anim.animation = "idle"

    from PIL import Image
    import numpy as np

    # Create dark low-motion sample frames to exercise deterministic defect checks
    work_dir = tmp_path / "output" / "tmp" / "insp"
    inspect_dir = work_dir / "inspect_0"
    inspect_dir.mkdir(parents=True, exist_ok=True)
    img_dark = Image.fromarray(np.full((480, 270, 3), 24, dtype=np.uint8))
    frames = []
    for name in ("inspect_opening.png", "inspect_climax.png"):
        fp = inspect_dir / name
        img_dark.save(fp)
        frames.append(fp)
    img_dark.save(inspect_dir / "motion_pair_a.png")
    img_dark.save(inspect_dir / "motion_pair_b.png")

    inspector = VisualInspector(cfg, repo=repo, router=None)
    # Patch frame extraction to use synthetic frames cleanly
    inspector.extract_key_frames = lambda *_args, **_kw: (
        frames,
        [(inspect_dir / "motion_pair_a.png", inspect_dir / "motion_pair_b.png")],
    )
    qa = QualityCheckReport(passed=True, checks={"max_peak_db": -1.2})
    report = inspector.inspect(tmp_path / "dummy.mp4", manifest, qa, work_dir=work_dir)
    assert report.total_score < 85.0
    assert report.verdict == "revise"
    assert len(report.repair_actions) >= 2

    rev = TargetedRevisionEngine()
    revised, applied = rev.apply_repairs(manifest, report, draft=draft)
    assert len(applied) >= 2
    assert len({c.shot_type for c in revised.camera_tracks}) >= 3
    assert any(a.animation != "idle" for a in revised.animation_tracks)
    db.dispose()


def test_render_presets_and_v2_api_endpoints(tmp_path: Path, monkeypatch) -> None:
    from voxelriot.ai.secrets_store import SecretsStore

    monkeypatch.setattr(SecretsStore, "get_key", lambda self, p: self._mem_test.get(p) if hasattr(self, "_mem_test") else None)
    monkeypatch.setattr(
        SecretsStore,
        "set_key",
        lambda self, p, s: (setattr(self, "_mem_test", {**getattr(self, "_mem_test", {}), p: s}) or "memory_test"),
    )

    assert RENDER_PRESETS["high"].width == 1080
    assert RENDER_PRESETS["high"].height == 1920
    assert RENDER_PRESETS["preview"].fps == 24

    cfg, db, repo = _setup_repo(tmp_path)
    caps = list_backend_capabilities(cfg)
    assert "godot" in caps["backends"]
    assert "blender" in caps["backends"]

    api = create_app(cfg, repo)
    with TestClient(api) as client:
        r_ai = client.get("/api/ai/providers")
        assert r_ai.status_code == 200
        ai_json = r_ai.json()
        assert ai_json["zero_cost_mode"] is True
        assert any(p["name"] == "groq" for p in ai_json["providers"])
        assert any(p["name"] == "openrouter" for p in ai_json["providers"])

        # Save masked key & ensure raw secret is NEVER returned!
        r_key = client.post("/api/ai/providers/groq/key", json={"api_key": "gsk_secret_value_abc123"})
        assert r_key.status_code == 200
        assert "gsk_secret_value_abc123" not in r_key.text
        assert r_key.json()["secret"]["configured"] is True

        r_render = client.get("/api/render/studio")
        assert r_render.status_code == 200
        assert "presets" in r_render.json()["capabilities"]

        r_vp = client.post("/api/characters/benny/voice-preview")
        assert r_vp.status_code == 200
        assert r_vp.json()["audio_url"].endswith(".wav")

        r_insp = client.get("/api/quality/inspections")
        assert r_insp.status_code == 200
    db.dispose()
