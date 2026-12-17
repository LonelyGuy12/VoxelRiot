"""Generate and inspect all three VoxelRiot 2.0 acceptance demonstration episodes + benchmarks."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from voxelriot.core.config import load_config
from voxelriot.core.orchestrator import ProductionOrchestrator
from voxelriot.database.repository import Repository
from voxelriot.database.session import DatabaseManager
from voxelriot.utils.benchmark import run_benchmark


def main() -> None:
    cfg = load_config()
    cfg.ensure_directories()
    # Force safe local Ollama AI routing when cloud keys aren't present on host
    cfg.ai.mode = "hybrid"
    cfg.ai.zero_cost_mode = True
    cfg.ai.allow_paid_models = False

    db = DatabaseManager(cfg.database_url)
    db.init_db()
    repo = Repository(db)
    repo.sync_registries(cfg)

    print("=== Running Multi-Preset Hardware Benchmarks ===")
    bench_rows = run_benchmark(cfg, repo, presets=["preview", "balanced", "high"], trim_duration_sec=3.0)
    print(json.dumps(bench_rows, indent=2))

    orch = ProductionOrchestrator(cfg, repo)
    specs = [
        {
            "label": "Episode A — School Comedy (Classroom)",
            "theme": "Mr. Block catches Benny using a ridiculously terrible shortcut for a pop quiz while Bob eggs him on",
            "category_hint": "school_comedy",
            "environment_hint": "classroom",
            "seed": 201,
        },
        {
            "label": "Episode B — Horror Comedy (Haunted House)",
            "theme": "Benny and Bob investigate spooky footsteps in the Haunted House until Glitch playfully spooks them",
            "category_hint": "horror_comedy",
            "environment_hint": "haunted_house",
            "seed": 202,
        },
        {
            "label": "Episode C — Outdoor Friendship Comedy (Park)",
            "theme": "Bob convinces Benny and Mia to follow a crazy obstacle shortcut across the park bench and fountain",
            "category_hint": "friendship_comedy",
            "environment_hint": "park",
            "seed": 203,
        },
    ]

    summary: list[dict] = []
    demos_dir = cfg.resolve_path(cfg.paths.output_dir) / "demos"
    demos_dir.mkdir(parents=True, exist_ok=True)

    for idx, spec in enumerate(specs, start=1):
        print(f"\n=== Generating {spec['label']} ===")
        res = orch.run_full_episode(
            theme_hint=spec["theme"],
            preview=False,
            offline=False,
            seed=spec["seed"],
            preset_override="high",
            duration_preset="micro",
            category_hint=spec["category_hint"],
            environment_hint=spec["environment_hint"],
            preview_revision_gate=True,
            output_subdir="demos",
        )
        res["label"] = spec["label"]
        summary.append(res)
        print(json.dumps(res, indent=2, default=str))

        # Reclaim any lingering tmp intermediates aggressively due to disk limits
        tmp_root = cfg.resolve_path(cfg.paths.output_dir) / "tmp"
        if tmp_root.exists():
            shutil.rmtree(tmp_root, ignore_errors=True)
            tmp_root.mkdir(parents=True, exist_ok=True)

    summary_path = demos_dir / "acceptance_summary.json"
    summary_path.write_text(
        json.dumps({"benchmarks": bench_rows, "demos": summary}, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"\nSaved acceptance summary to {summary_path}")
    db.dispose()


if __name__ == "__main__":
    main()
