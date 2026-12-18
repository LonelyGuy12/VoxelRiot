"""Typer CLI entrypoint for VoxelRiot."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from voxelriot import __version__
from voxelriot.core.config import AppConfig, load_config
from voxelriot.database.repository import Repository
from voxelriot.database.session import DatabaseManager
from voxelriot.timeline.schema import CompiledManifest, EpisodeDraftTimeline
from voxelriot.utils.logging import configure_logging, get_logger
from voxelriot.utils.system import detect_hardware, get_system_health_snapshot

app = typer.Typer(
    name="voxelriot",
    help="VoxelRiot — Autonomous AI Animation Studio (Blockheads.exe)",
    no_args_is_help=True,
)
console = Console()


def _bootstrap() -> tuple[AppConfig, DatabaseManager, Repository]:
    cfg = load_config()
    cfg.ensure_directories()
    configure_logging(
        log_dir=cfg.resolve_path(cfg.paths.logs_dir),
        level=cfg.env_settings.log_level,
    )
    db = DatabaseManager(cfg.database_url)
    db.init_db()
    repo = Repository(db)
    repo.sync_registries(cfg)
    return cfg, db, repo


@app.command()
def version() -> None:
    """Show VoxelRiot version."""
    console.print(f"[bold magenta]VoxelRiot[/bold magenta] v{__version__}")


@app.command()
def init() -> None:
    """Initialize workspace directories, SQLite database, schemas, and registries."""
    cfg, db, repo = _bootstrap()
    schemas_dir = cfg.resolve_path(cfg.paths.schemas_dir)
    draft_schema_path = schemas_dir / "episode_draft_v1.json"
    manifest_schema_path = schemas_dir / "compiled_manifest_v1.json"
    draft_schema_path.write_text(
        json.dumps(EpisodeDraftTimeline.model_json_schema(), indent=2),
        encoding="utf-8",
    )
    manifest_schema_path.write_text(
        json.dumps(CompiledManifest.model_json_schema(), indent=2),
        encoding="utf-8",
    )
    recovered = repo.recover_interrupted_jobs()
    db_ok = db.health_check()
    db.dispose()

    console.print(
        Panel.fit(
            f"[bold green]Initialized VoxelRiot[/bold green]\n"
            f"Root: [cyan]{cfg.root_dir}[/cyan]\n"
            f"Database: [cyan]{cfg.database_url}[/cyan] (healthy={db_ok})\n"
            f"Characters registered: [yellow]{len(cfg.characters)}[/yellow]\n"
            f"Environments registered: [yellow]{len(cfg.environments)}[/yellow]\n"
            f"JSON Schemas exported: [cyan]{schemas_dir}[/cyan]\n"
            f"Recovered interrupted jobs: {len(recovered)}",
            title="VoxelRiot Init",
        )
    )


@app.command()
def doctor() -> None:
    """Verify hardware, Godot 4, FFmpeg, Ollama, TTS, database, and YouTube auth."""
    cfg = load_config()
    cfg.ensure_directories()
    hw = detect_hardware(
        workspace=cfg.root_dir,
        godot_bin=cfg.env_settings.godot_bin,
        ollama_host=cfg.ollama.host,
        preferred_model=cfg.ollama.model,
        low_memory_models=cfg.ollama.low_memory_models,
    )
    db = DatabaseManager(cfg.database_url)
    db.init_db()
    db_ok = db.health_check()
    db.dispose()

    table = Table(title="VoxelRiot System Diagnostics")
    table.add_column("Check", style="bold cyan")
    table.add_column("Status", style="bold")
    table.add_column("Details")

    table.add_row(
        "Host / CPU",
        "[green]OK[/green]",
        f"{hw.os_name} {hw.os_version} ({hw.arch}) • {hw.cpu_brand} • {hw.cpu_cores} cores",
    )
    table.add_row(
        "Memory & GPU",
        "[green]OK[/green]" if hw.ram_total_gb >= 8.0 else "[yellow]LOW RAM[/yellow]",
        f"{hw.ram_total_gb:.2f} GB RAM • {hw.gpu_summary} • Render driver: {hw.recommended_render_driver}",
    )
    table.add_row(
        "Disk Space",
        "[green]OK[/green]" if hw.disk_free_gb >= 4.0 else "[yellow]LOW DISK[/yellow]",
        f"{hw.disk_free_gb:.2f} GB free / {hw.disk_total_gb:.2f} GB total",
    )
    table.add_row(
        "Godot 4",
        "[green]OK[/green]" if hw.godot_path else "[red]MISSING[/red]",
        f"{hw.godot_version or 'not found'} ({hw.godot_path or 'Install Godot 4'})",
    )
    table.add_row(
        "FFmpeg / FFprobe",
        "[green]OK[/green]" if hw.ffmpeg_path and hw.ffprobe_path else "[red]MISSING[/red]",
        hw.ffmpeg_version or "Install ffmpeg via Homebrew: brew install ffmpeg",
    )
    local_models = [m for m in hw.ollama_models if not m.endswith("-cloud")]
    ollama_status = (
        "[green]OK[/green]"
        if hw.ollama_reachable and local_models
        else ("[yellow]NO LOCAL MODEL[/yellow]" if hw.ollama_reachable else "[yellow]UNREACHABLE[/yellow]")
    )
    table.add_row(
        "Ollama LLM",
        ollama_status,
        f"Host {cfg.ollama.host} • Models: {', '.join(hw.ollama_models) or 'none'} • Recommended: {hw.recommended_model}",
    )
    table.add_row(
        "TTS Engines",
        "[green]OK[/green]" if hw.tts_backends else "[red]MISSING[/red]",
        ", ".join(hw.tts_backends),
    )
    table.add_row(
        "SQLite Database",
        "[green]OK[/green]" if db_ok else "[red]ERROR[/red]",
        cfg.database_url,
    )
    secrets_exists = cfg.resolve_path(cfg.env_settings.youtube_client_secrets).exists()
    token_exists = cfg.resolve_path(cfg.env_settings.youtube_token_path).exists()
    table.add_row(
        "YouTube OAuth",
        "[green]READY[/green]" if (secrets_exists and token_exists) else "[yellow]OPTIONAL / NOT CONFIGURED[/yellow]",
        f"secrets={secrets_exists}, token={token_exists}, dry_run={cfg.publishing.dry_run}, kill_switch={cfg.publishing.emergency_kill_switch}",
    )

    console.print(table)
    if not hw.godot_path or not hw.ffmpeg_path:
        console.print("[red]Critical rendering/media dependency missing.[/red]")
        raise typer.Exit(code=1)


@app.command()
def status() -> None:
    """Display current episodes, jobs, publishing policy, and system health."""
    cfg, db, repo = _bootstrap()
    episodes = repo.list_episodes(limit=10)
    jobs = repo.list_jobs(limit=10)
    health = get_system_health_snapshot(cfg.root_dir)
    db.dispose()

    console.print(
        Panel.fit(
            f"[bold]{cfg.studio.name}[/bold] — {cfg.studio.default_channel}\n"
            f"Disk Free: {health['disk_free_gb']} GB ({health['disk_used_pct']}% used) • Load 1m: {health['load_1m']}\n"
            f"Publishing Enabled: {cfg.publishing.publishing_enabled} • Dry Run: {cfg.publishing.dry_run} • Kill Switch: {cfg.publishing.emergency_kill_switch}\n"
            f"Total Recent Episodes: {len(episodes)} • Recent Jobs: {len(jobs)}",
            title="Studio Status",
        )
    )
    if episodes:
        ep_table = Table(title="Recent Episodes")
        ep_table.add_column("ID", style="cyan")
        ep_table.add_column("Title")
        ep_table.add_column("Env")
        ep_table.add_column("Status")
        ep_table.add_column("Duration")
        for ep in episodes:
            ep_table.add_row(ep.id, ep.title, ep.environment_id, ep.status, f"{ep.duration_sec:.1f}s")
        console.print(ep_table)


@app.command()
def generate(
    theme: str = typer.Option("", "--theme", "-t", help="Optional comedy topic/theme seed"),
    preview: bool = typer.Option(False, "--preview", help="Render lower-res fast preview"),
    offline_demo: bool = typer.Option(False, "--offline", help="Use offline fallback without LLM"),
    preset: str = typer.Option("", "--preset", help="Render quality preset (preview|balanced|high|ultra)"),
    duration: str = typer.Option("", "--duration", help="Duration preset (micro|standard|extended)"),
    revision_gate: bool = typer.Option(False, "--revision-gate", help="Run preview visual inspection and targeted revision before final render"),
) -> None:
    """Run the full autonomous episode generation pipeline once."""
    from voxelriot.core.orchestrator import ProductionOrchestrator

    cfg, db, repo = _bootstrap()
    orch = ProductionOrchestrator(cfg, repo)
    result = orch.run_full_episode(
        theme_hint=theme or None,
        preview=preview,
        offline=offline_demo,
        preset_override=preset or None,
        duration_preset=duration or None,
        preview_revision_gate=revision_gate,
    )
    db.dispose()
    console.print_json(json.dumps(result, default=str))


@app.command()
def render(
    timeline: Path = typer.Option(..., "--timeline", "-t", help="Path to draft timeline or manifest JSON"),
    preview: bool = typer.Option(False, "--preview", help="Render at 540x960 preview resolution"),
    skip_post: bool = typer.Option(False, "--skip-post", help="Only run Godot rendering without FFmpeg post-production"),
) -> None:
    """Compile and render an episode from a JSON timeline file."""
    from voxelriot.core.orchestrator import ProductionOrchestrator

    cfg, db, repo = _bootstrap()
    orch = ProductionOrchestrator(cfg, repo)
    result = orch.render_from_timeline_file(timeline, preview=preview, skip_post=skip_post)
    db.dispose()
    console.print_json(json.dumps(result, default=str))


@app.command()
def preview(
    timeline: Path = typer.Option(
        Path("examples/classroom_chaos.json"),
        "--timeline",
        "-t",
        help="Path to timeline JSON for preview render",
    ),
) -> None:
    """Render a fast low-resolution vertical preview."""
    from voxelriot.core.orchestrator import ProductionOrchestrator

    cfg, db, repo = _bootstrap()
    orch = ProductionOrchestrator(cfg, repo)
    result = orch.render_from_timeline_file(timeline, preview=True, skip_post=False)
    db.dispose()
    console.print_json(json.dumps(result, default=str))


@app.command()
def publish(
    episode_id: str = typer.Argument(..., help="Episode ID to publish or dry-run"),
    live: bool = typer.Option(False, "--live", help="Attempt real YouTube upload if policy permits"),
) -> None:
    """Publish a QA-passed episode to YouTube (dry-run by default)."""
    from voxelriot.publishing.youtube import YouTubePublisher

    cfg, db, repo = _bootstrap()
    pub = YouTubePublisher(cfg, repo)
    result = pub.publish_episode(episode_id, force_dry_run=not live)
    db.dispose()
    console.print_json(json.dumps(result, default=str))


@app.command()
def authenticate() -> None:
    """Run interactive Google OAuth 2.0 flow to authorize YouTube Data & Analytics APIs."""
    from voxelriot.publishing.youtube import YouTubePublisher

    cfg, db, repo = _bootstrap()
    pub = YouTubePublisher(cfg, repo)
    ok, msg = pub.authenticate_interactive()
    db.dispose()
    if ok:
        console.print(f"[green]{msg}[/green]")
    else:
        console.print(f"[red]{msg}[/red]")
        raise typer.Exit(code=1)


@app.command()
def analytics(
    refresh: bool = typer.Option(False, "--refresh", help="Fetch fresh metrics from YouTube Analytics API"),
) -> None:
    """Inspect historical performance metrics and creative insights."""
    from voxelriot.analytics.tracker import AnalyticsEngine

    cfg, db, repo = _bootstrap()
    engine = AnalyticsEngine(cfg, repo)
    if refresh:
        engine.sync_all_published()
    summary = engine.get_insights_summary()
    db.dispose()
    console.print_json(json.dumps(summary, default=str))


@app.command()
def start(
    daemon: bool = typer.Option(False, "--daemon", help="Run scheduler + API together"),
) -> None:
    """Start the persistent autonomous production scheduler."""
    from voxelriot.scheduler.runner import AutonomousScheduler

    cfg, db, repo = _bootstrap()
    logger = get_logger("voxelriot.cli")
    pid_file = cfg.resolve_path(cfg.paths.data_dir) / "scheduler.pid"
    pid_file.write_text(str(os.getpid()), encoding="utf-8")

    scheduler = AutonomousScheduler(cfg, repo)
    scheduler.start()
    logger.info("scheduler_running", pid=os.getpid(), daemon=daemon)

    def _handle_signal(_sig: int, _frame: object) -> None:
        scheduler.shutdown()
        if pid_file.exists():
            pid_file.unlink(missing_ok=True)
        db.dispose()
        sys.exit(0)

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    console.print(
        f"[green]VoxelRiot autonomous scheduler started[/green] (timezone={cfg.scheduler.timezone}, times={cfg.scheduler.publish_times}). Press Ctrl+C to stop."
    )
    if daemon:
        import uvicorn
        from voxelriot.api.app import create_app

        api_app = create_app(cfg=cfg, repo=repo, scheduler=scheduler)
        uvicorn.run(api_app, host=cfg.api.host, port=cfg.api.port, log_level="warning")
    else:
        scheduler.block_forever()


@app.command()
def stop() -> None:
    """Stop a running local scheduler process gracefully."""
    cfg = load_config()
    pid_file = cfg.resolve_path(cfg.paths.data_dir) / "scheduler.pid"
    if not pid_file.exists():
        console.print("[yellow]No running scheduler PID file found.[/yellow]")
        return
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
        os.kill(pid, signal.SIGTERM)
        pid_file.unlink(missing_ok=True)
        console.print(f"[green]Sent SIGTERM to scheduler process {pid}.[/green]")
    except Exception as exc:
        console.print(f"[red]Failed to stop scheduler: {exc}[/red]")


@app.command()
def dashboard(
    port: int = typer.Option(8420, "--port", "-p", help="Localhost port for API + Dashboard"),
) -> None:
    """Launch the VoxelRiot FastAPI backend and built web dashboard."""
    import uvicorn
    from voxelriot.api.app import create_app

    cfg, db, repo = _bootstrap()
    api_app = create_app(cfg=cfg, repo=repo)
    console.print(
        f"[bold magenta]VoxelRiot Studio Dashboard[/bold magenta] -> http://{cfg.api.host}:{port}"
    )
    try:
        uvicorn.run(api_app, host=cfg.api.host, port=port, log_level="info")
    finally:
        db.dispose()


@app.command()
def benchmark(
    presets: str = typer.Option("preview,balanced,high", "--presets", help="Comma-separated presets to benchmark"),
) -> None:
    """Benchmark AI, TTS, Godot rendering FPS, RAM, disk, and FFmpeg encode latency."""
    from voxelriot.utils.benchmark import run_benchmark

    cfg, db, repo = _bootstrap()
    preset_list = [p.strip() for p in presets.split(",") if p.strip()]
    results = run_benchmark(cfg, repo, presets=preset_list)
    db.dispose()
    console.print_json(json.dumps(results, indent=2, default=str))


@app.command(name="ai-status")
def ai_status() -> None:
    """Display configured AI providers, zero-cost policy status, and fallback health."""
    from voxelriot.ai.router import build_ai_router

    cfg, db, repo = _bootstrap()
    router = build_ai_router(cfg, repo=repo)
    health = [h.model_dump(mode="json") for h in router.provider_health_list(refresh_models=False)]
    usage = router.usage_tracker.summary()
    db.dispose()
    console.print_json(
        json.dumps(
            {
                "mode": cfg.ai.mode,
                "zero_cost_mode": cfg.ai.zero_cost_mode,
                "allow_paid_models": cfg.ai.allow_paid_models,
                "fallback_order": cfg.ai.fallback_order,
                "providers": health,
                "usage": usage,
            },
            indent=2,
            default=str,
        )
    )


@app.command(name="build-assets")
def build_assets(overwrite: bool = typer.Option(False, "--overwrite", help="Regenerate cached PNG textures")) -> None:
    """Build procedural PNG clothing, 2D face decals, environment textures & asset manifest."""
    from voxelriot.assets.factory import ProceduralAssetFactory

    cfg = load_config()
    fac = ProceduralAssetFactory(cfg.resolve_path(cfg.paths.assets_dir))
    fac.build_all(overwrite=overwrite)
    console.print_json(json.dumps(fac.stats(), indent=2))


@app.command(name="produce-v3")
def produce_v3(
    theme: str = typer.Option("The Kid Who Accidentally Became a Human Wi-Fi Router", "--theme", help="Machinima concept or topic"),
    preset: str = typer.Option("reference", "--preset", help="reference (720x960 3:4), reference_60, shorts_30, high"),
    offline: bool = typer.Option(True, "--offline/--ai", help="Use deterministic screenplay or configured AI router"),
    episode_id: str = typer.Option("ep_v3_custom", "--id", help="Output episode ID"),
) -> None:
    """Produce a multi-location VoxelRiot 3.0 machinima episode with shot caching & visual QA."""
    from voxelriot.core.v3_pipeline import produce_v3_episode

    cfg, db, repo = _bootstrap()
    try:
        res = produce_v3_episode(
            cfg=cfg,
            repo=repo,
            episode_id=episode_id,
            theme_hint=theme,
            preset=preset,
            offline=offline,
        )
        console.print_json(json.dumps(res, indent=2, default=str))
    finally:
        db.dispose()


@app.command()
def test(
    pytest_args: str = typer.Option("-q", "--args", help="Arguments forwarded to pytest"),
) -> None:
    """Run the VoxelRiot automated test suite."""
    cfg = load_config()
    cmd = [sys.executable, "-m", "pytest", *pytest_args.split()]
    proc = subprocess.run(cmd, cwd=cfg.root_dir, check=False)
    raise typer.Exit(code=proc.returncode)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
