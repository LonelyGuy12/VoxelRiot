"""Phase 1 tests: config, secret redaction, hardware detection, and SQLite repository."""

from __future__ import annotations

from pathlib import Path

import pytest

from voxelriot.core.config import ensure_within, load_config, save_runtime_overrides
from voxelriot.database.repository import Repository
from voxelriot.database.session import DatabaseManager
from voxelriot.timeline.schema import EpisodeDraftTimeline
from voxelriot.utils.logging import redact_mapping, redact_text
from voxelriot.utils.system import select_best_ollama_model


def test_load_config_and_registries() -> None:
    cfg = load_config()
    assert cfg.studio.name == "VoxelRiot"
    assert cfg.studio.default_channel == "Blockheads.exe"
    assert {"benny", "bob", "mia", "mr_block", "glitch"}.issubset(cfg.characters.keys())
    assert len(cfg.characters) >= 10
    assert "classroom" in cfg.environments
    assert "bedroom" in cfg.environments
    assert "school_auditorium" in cfg.environments
    assert len(cfg.environments) >= 29
    assert cfg.publishing.dry_run is True
    assert cfg.publishing.publishing_enabled is False


def test_ensure_within_prevents_path_traversal(tmp_path: Path) -> None:
    allowed = tmp_path / "assets"
    allowed.mkdir()
    inside = allowed / "sounds" / "pop.wav"
    assert ensure_within(inside, allowed) == inside.resolve()
    outside = tmp_path / "secrets" / "token.json"
    with pytest.raises(ValueError):
        ensure_within(outside, allowed)


def test_secret_redaction() -> None:
    raw = 'Authorization: Bearer ya29.secret_tok_12345 {"refresh_token": "r_9876", "api_key": "AIzaSyExampleKey1234567890"}'
    cleaned = redact_text(raw)
    assert "ya29.secret_tok_12345" not in cleaned
    assert "r_9876" not in cleaned
    assert "AIzaSyExampleKey1234567890" not in cleaned

    nested = redact_mapping({"client_secret": "supersecret", "safe": "ok"})
    assert nested["client_secret"] == "[REDACTED]"
    assert nested["safe"] == "ok"


def test_low_ram_model_selection() -> None:
    available = ["qwen2.5:7b", "qwen2.5:3b", "gpt-oss:120b-cloud"]
    assert select_best_ollama_model(available, "qwen2.5:7b", ["qwen2.5:3b"], ram_gb=16.0) == "qwen2.5:7b"
    assert select_best_ollama_model(available, "qwen2.5:7b", ["qwen2.5:3b"], ram_gb=8.0) == "qwen2.5:3b"


def test_database_transactions_and_crash_recovery(tmp_path: Path) -> None:
    db = DatabaseManager(f"sqlite:///{tmp_path / 'test.db'}")
    db.init_db()
    assert db.health_check() is True

    repo = Repository(db)
    cfg = load_config()
    repo.sync_registries(cfg)

    job = repo.create_job("job_001")
    assert job.status == "queued"
    assert repo.acquire_job_lock("job_001", "worker_1") is True
    assert repo.acquire_job_lock("job_001", "worker_2") is False

    repo.update_job_checkpoint("job_001", stage="tts", progress_pct=45.0, checkpoint={"step": 2})
    recovered = repo.recover_interrupted_jobs()
    assert recovered == ["job_001"]

    reloaded = repo.get_job("job_001")
    assert reloaded is not None
    assert reloaded.status == "pending_resume"
    assert reloaded.checkpoint_json["step"] == 2
    db.dispose()


def test_timeline_draft_example_alias_validation() -> None:
    draft = EpisodeDraftTimeline.model_validate(
        {
            "schema_version": "1.0",
            "episode_id": "ep_test",
            "title": "Never Call Your Teacher Mom",
            "environment": "classroom",
            "characters": ["benny", "bob", "mr_block"],
            "timeline": [
                {
                    "time": 0,
                    "character": "mr_block",
                    "animation": "point",
                    "expression": "angry",
                    "dialogue": "Where is your homework?",
                    "camera": "medium_shot",
                }
            ],
        }
    )
    assert len(draft.events) == 1
    assert draft.events[0].character == "mr_block"


def test_runtime_overrides_roundtrip(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.paths.data_dir = tmp_path
    save_runtime_overrides(cfg, {"ollama": {"temperature": 0.42}})
    assert cfg.ollama.temperature == 0.42
