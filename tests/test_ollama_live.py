"""Live Ollama integration test generating and compiling an original episode."""

from __future__ import annotations

from pathlib import Path

import pytest

from voxelriot.agents.pipeline import run_creative_pipeline
from voxelriot.core.config import load_config
from voxelriot.database.repository import Repository
from voxelriot.database.session import DatabaseManager
from voxelriot.timeline.compiler import TimelineCompiler
from voxelriot.utils.system import detect_ollama


def _has_local_ollama_model() -> bool:
    ok, models = detect_ollama("http://127.0.0.1:11434")
    return ok and any(not m.endswith("-cloud") for m in models)


@pytest.mark.skipif(not _has_local_ollama_model(), reason="Local Ollama model not available in current environment")
def test_live_ollama_story_and_timeline_compilation(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.paths.data_dir = tmp_path / "data"
    cfg.paths.output_dir = tmp_path / "output"
    cfg.env_settings.database_url = f"sqlite:///{tmp_path / 'live_ollama.db'}"
    cfg.ensure_directories()

    db = DatabaseManager(cfg.database_url)
    db.init_db()
    repo = Repository(db)
    repo.sync_registries(cfg)

    try:
        script, draft, pub_meta, script_id = run_creative_pipeline(
            cfg,
            repo,
            theme_hint="Benny brings an inflatable pool inside the classroom",
            offline=False,
        )
        assert script_id > 0
        assert len(script.beats) >= 4
        assert pub_meta.title

        compiler = TimelineCompiler(cfg, repo=repo)
        manifest = compiler.compile(draft, preview=True)
        assert manifest.total_frames > 0
        assert len(manifest.dialogue_tracks) >= 3
    finally:
        db.dispose()
