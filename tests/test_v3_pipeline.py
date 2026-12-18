"""Automated tests for VoxelRiot 3.0 Procedural Asset Factory, Gap Resolution,
Story Bible, Hierarchical Shot Compiler, Reference Captions, Visual Supervisor, & V3 API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from voxelriot.api.app import create_app
from voxelriot.assets.factory import ProceduralAssetFactory
from voxelriot.audio.tts import TTSEngine
from voxelriot.core.config import load_config
from voxelriot.database.repository import Repository
from voxelriot.database.session import DatabaseManager
from voxelriot.production.captions import generate_reference_ass_captions
from voxelriot.quality.visual_inspector import VisualInspector
from voxelriot.story.machinima_generator import build_human_wifi_router_screenplay
from voxelriot.story.story_bible import StoryBible
from voxelriot.timeline.schema import ShotSpec
from voxelriot.timeline.shot_compiler import MachinimaShotCompiler


def test_procedural_asset_factory_and_gap_resolution(tmp_path: Path) -> None:
    assets_dir = tmp_path / "assets"
    fac = ProceduralAssetFactory(assets_dir)
    manifest = fac.build_all()

    assert manifest.total_assets >= 250
    assert (assets_dir / "manifest.json").exists()
    assert (assets_dir / "textures" / "faces" / "eyes_wide.png").exists()
    assert (assets_dir / "textures" / "faces" / "mouth_shadow_grin.png").exists()
    assert (assets_dir / "textures" / "outfits" / "chest_jacket_yellow.png").exists()
    assert (assets_dir / "textures" / "outfits" / "chest_wifi_spark.png").exists()

    reg = fac.registry()
    env_res, warn = reg.resolve_gap("environment", "auditorium")
    assert env_res == "school_auditorium" and warn is not None
    tf_res, _ = reg.resolve_gap("transformation", "shadow")
    assert tf_res == "shadow_silhouette"
    vfx_res, _ = reg.resolve_gap("vfx", "wifi")
    assert vfx_res == "wifi_waves"
    prop_res, _ = reg.resolve_gap("prop", "router")
    assert prop_res == "wifi_router"


def test_story_bible_persistence_and_v3_shot_compiler(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.ensure_directories()
    bible_path = tmp_path / "story_bible.json"
    bible = StoryBible.load(bible_path)
    assert bible.canonical_seed_for("kitchen") == bible.canonical_seed_for("kitchen")
    assert "Blockville" in bible.context_prompt_block()

    fac = ProceduralAssetFactory(tmp_path / "assets")
    fac.build_all()
    reg = fac.registry()
    tts = TTSEngine(cfg)

    draft = build_human_wifi_router_screenplay()
    compiler = MachinimaShotCompiler(cfg, tts=tts, registry=reg, story_bible=bible)
    manifest = compiler.compile_episode(
        draft=draft,
        episode_id="ep_unit_v3",
        width=720,
        height=960,
        fps=30,
        aspect_mode="3:4",
        split_long_shots=True,
    )
    assert manifest.schema_version == "3.0"
    assert len(manifest.scenes) == 5
    assert len(manifest.shots) >= 40
    assert 90.0 <= manifest.total_duration_sec <= 165.0
    # Verify narration animation enforcement: zero narrated shots have all actors standing idle
    for sh in manifest.shots:
        if sh.narration_text:
            assert any(c.animation != "idle" for c in sh.characters)
        assert sh.shot_hash

    ass_path = tmp_path / "ref.ass"
    generate_reference_ass_captions(manifest, ass_path)
    ass_text = ass_path.read_text(encoding="utf-8")
    assert "Style: RefWord," in ass_text
    assert "Style: RefBadge," in ass_text
    assert "Dialogue: 0," in ass_text


def test_v3_visual_supervisor_shot_repair() -> None:
    sh = ShotSpec(shot_id="shot_dark", scene_id="scene_01", lighting="nighttime", time_of_day="nighttime")
    repaired = VisualInspector.apply_targeted_shot_repair(sh, "brighten_lighting")
    assert repaired.lighting == "bright_comedy"
    assert repaired.time_of_day == "daytime"

    wide = VisualInspector.apply_targeted_shot_repair(sh, "pull_camera_wide")
    assert wide.camera.shot_type == "medium_wide"


def test_v3_api_studios_endpoints(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.paths.data_dir = tmp_path / "data"
    cfg.paths.output_dir = tmp_path / "output"
    cfg.ensure_directories()
    db = DatabaseManager(f"sqlite:///{tmp_path / 'test_v3.db'}")
    db.init_db()
    repo = Repository(db)
    app = create_app(cfg, repo)
    client = TestClient(app)

    r_ref = client.get("/api/v3/reference-analysis")
    assert r_ref.status_code == 200
    assert r_ref.json()["reference_metrics"]["resolution"] == "720x960"

    r_assets = client.get("/api/v3/assets")
    assert r_assets.status_code == 200
    assert r_assets.json()["stats"]["total_assets"] >= 250

    r_bible = client.get("/api/v3/story-bible")
    assert r_bible.status_code == 200
    assert len(r_bible.json()["established_rules"]) >= 4

    r_sb = client.get("/api/v3/storyboard")
    assert r_sb.status_code == 200
    assert "Wi-Fi" in r_sb.json()["title"]
    db.dispose()
