"""FastAPI REST & WebSocket server for the VoxelRiot Studio Dashboard."""

from __future__ import annotations

import asyncio
import threading
import uuid
from pathlib import Path
from typing import Any

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from voxelriot import __version__
from voxelriot.ai.router import build_ai_router
from voxelriot.analytics.tracker import AnalyticsEngine
from voxelriot.assets.factory import ProceduralAssetFactory
from voxelriot.audio.tts import TTSEngine
from voxelriot.core.config import (
    AppConfig,
    ensure_within,
    save_runtime_overrides,
)
from voxelriot.core.orchestrator import ProductionOrchestrator
from voxelriot.database.repository import Repository
from voxelriot.publishing.youtube import YouTubePublisher
from voxelriot.rendering.backend import list_backend_capabilities
from voxelriot.scheduler.runner import AutonomousScheduler
from voxelriot.story.machinima_generator import build_human_wifi_router_screenplay
from voxelriot.story.story_bible import StoryBible
from voxelriot.timeline.schema import EpisodeManifestV3
from voxelriot.utils.benchmark import run_benchmark
from voxelriot.utils.logging import (
    get_recent_logs,
    register_log_listener,
    unregister_log_listener,
)
from voxelriot.utils.system import detect_hardware, get_system_health_snapshot


class GenerateRequest(BaseModel):
    theme_hint: str | None = None
    preview: bool = False
    offline: bool = False
    preset: str | None = None
    duration_preset: str | None = None
    revision_gate: bool = False


class ProviderKeyRequest(BaseModel):
    api_key: str


class AIConfigPatchRequest(BaseModel):
    mode: str | None = None
    zero_cost_mode: bool | None = None
    allow_paid_models: bool | None = None
    fallback_order: list[str] | None = None
    providers: dict[str, Any] | None = None
    agents: dict[str, Any] | None = None


class BenchmarkRequest(BaseModel):
    presets: list[str] = ["preview", "balanced"]


class PublishRequest(BaseModel):
    live: bool = False


class KillSwitchRequest(BaseModel):
    enabled: bool


class SettingsPatchRequest(BaseModel):
    ollama: dict[str, Any] | None = None
    ai: dict[str, Any] | None = None
    render: dict[str, Any] | None = None
    video: dict[str, Any] | None = None
    tts: dict[str, Any] | None = None
    scheduler: dict[str, Any] | None = None
    quality: dict[str, Any] | None = None
    publishing: dict[str, Any] | None = None


class _EventHub:
    """Thread-safe fanout hub bridging background worker events & logs to WebSockets."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    def publish_sync(self, payload: dict[str, Any]) -> None:
        if self._loop is None or not self._clients:
            return
        for ws in list(self._clients):
            try:
                asyncio.run_coroutine_threadsafe(ws.send_json(payload), self._loop)
            except Exception:
                self._clients.discard(ws)


def create_app(
    cfg: AppConfig,
    repo: Repository,
    scheduler: AutonomousScheduler | None = None,
) -> FastAPI:
    hub = _EventHub()
    ai_router = build_ai_router(cfg, repo=repo)
    active_scheduler = scheduler or AutonomousScheduler(cfg, repo, event_callback=hub.publish_sync)
    if scheduler is None:
        active_scheduler.start(enable_autonomous=False)

    def _on_log(entry: dict[str, Any]) -> None:
        hub.publish_sync({"type": "log", "data": entry})

    @asynccontextmanager
    async def _lifespan(_app: FastAPI):
        hub.bind_loop(asyncio.get_running_loop())
        register_log_listener(_on_log)
        try:
            yield
        finally:
            unregister_log_listener(_on_log)
            if scheduler is None:
                active_scheduler.shutdown()

    app = FastAPI(
        title="VoxelRiot Studio API",
        version=__version__,
        docs_url="/api/docs",
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8420"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/overview")
    def get_overview() -> dict[str, Any]:
        episodes = repo.list_episodes(limit=200)
        jobs = repo.list_jobs(limit=30)
        pub_records = repo.list_publishing_records(limit=100)
        health = get_system_health_snapshot(cfg.root_dir)
        hw = detect_hardware(
            workspace=cfg.root_dir,
            godot_bin=cfg.env_settings.godot_bin,
            ollama_host=cfg.ollama.host,
            preferred_model=cfg.ollama.model,
            low_memory_models=cfg.ollama.low_memory_models,
        )
        analytics = AnalyticsEngine(cfg, repo).get_insights_summary()
        active_job = next((j for j in jobs if j.status == "running"), None)

        return {
            "studio": cfg.studio.model_dump(),
            "version": __version__,
            "system_health": health,
            "hardware": {
                "os": f"{hw.os_name} {hw.os_version} ({hw.arch})",
                "cpu": hw.cpu_brand,
                "ram_total_gb": hw.ram_total_gb,
                "godot_version": hw.godot_version,
                "ollama_reachable": hw.ollama_reachable,
                "ollama_models": hw.ollama_models,
                "recommended_model": hw.recommended_model,
                "tts_backends": hw.tts_backends,
            },
            "scheduler": active_scheduler.get_status(),
            "active_job": (
                {
                    "id": active_job.id,
                    "episode_id": active_job.episode_id,
                    "stage": active_job.current_stage,
                    "active_agent": active_job.active_agent,
                    "progress_pct": active_job.progress_pct,
                }
                if active_job
                else None
            ),
            "counts": {
                "total_episodes": len(episodes),
                "qa_passed": sum(1 for e in episodes if e.status == "qa_passed"),
                "published": sum(1 for e in episodes if e.status == "published"),
                "failed": sum(1 for e in episodes if e.status in {"qa_failed", "discarded"}),
                "dry_runs": sum(1 for p in pub_records if p.dry_run),
            },
            "analytics": analytics,
            "ai": {
                "mode": cfg.ai.mode,
                "zero_cost_mode": cfg.ai.zero_cost_mode,
                "allow_paid_models": cfg.ai.allow_paid_models,
                "usage": ai_router.usage_tracker.summary(),
            },
            "render": cfg.render.model_dump(),
            "publishing_policy": {
                "publishing_enabled": cfg.publishing.publishing_enabled,
                "dry_run": cfg.publishing.dry_run,
                "emergency_kill_switch": cfg.publishing.emergency_kill_switch,
                "default_privacy_status": cfg.publishing.default_privacy_status,
                "youtube_configured": YouTubePublisher(cfg, repo).has_valid_credentials(),
            },
        }

    @app.get("/api/episodes")
    def list_episodes() -> list[dict[str, Any]]:
        eps = repo.list_episodes(limit=100)
        out: list[dict[str, Any]] = []
        for ep in eps:
            qa = repo.get_latest_quality_report(ep.id)
            video_url = None
            if ep.final_video_path and Path(ep.final_video_path).exists():
                rel = "previews" if "previews" in Path(ep.final_video_path).parts else "episodes"
                video_url = f"/api/media/{rel}/{Path(ep.final_video_path).name}"
            thumb_url = None
            if ep.thumbnail_path and Path(ep.thumbnail_path).exists():
                thumb_url = f"/api/media/thumbnails/{ep.id}/{Path(ep.thumbnail_path).name}"
            out.append(
                {
                    "id": ep.id,
                    "title": ep.title,
                    "category": ep.category,
                    "environment": ep.environment_id,
                    "characters": ep.characters_json,
                    "hook_text": ep.hook_text,
                    "duration_sec": ep.duration_sec,
                    "status": ep.status,
                    "compute_cost_sec": ep.compute_cost_sec,
                    "created_at": ep.created_at.isoformat() if ep.created_at else None,
                    "video_url": video_url,
                    "thumbnail_url": thumb_url,
                    "qa_passed": qa.passed if qa else None,
                    "qa_failures": qa.failures_json if qa else [],
                }
            )
        return out

    @app.get("/api/episodes/{episode_id}")
    def get_episode_detail(episode_id: str) -> dict[str, Any]:
        ep = repo.get_episode(episode_id)
        if ep is None:
            raise HTTPException(status_code=404, detail="Episode not found")
        manifest_rec = repo.get_latest_manifest(episode_id)
        qa = repo.get_latest_quality_report(episode_id)
        pubs = [p for p in repo.list_publishing_records(limit=50) if p.episode_id == episode_id]
        script_data = None
        if ep.script_id:
            for s in repo.list_recent_scripts(limit=100):
                if s.id == ep.script_id:
                    script_data = s.script_json
                    break
        video_url = None
        if ep.final_video_path and Path(ep.final_video_path).exists():
            rel = "previews" if "previews" in Path(ep.final_video_path).parts else "episodes"
            video_url = f"/api/media/{rel}/{Path(ep.final_video_path).name}"
        thumb_url = None
        if ep.thumbnail_path and Path(ep.thumbnail_path).exists():
            thumb_url = f"/api/media/thumbnails/{ep.id}/{Path(ep.thumbnail_path).name}"
        return {
            "id": ep.id,
            "title": ep.title,
            "category": ep.category,
            "environment": ep.environment_id,
            "characters": ep.characters_json,
            "hook_text": ep.hook_text,
            "duration_sec": ep.duration_sec,
            "status": ep.status,
            "metadata": ep.metadata_json,
            "video_url": video_url,
            "thumbnail_url": thumb_url,
            "script": script_data,
            "manifest": manifest_rec.manifest_json if manifest_rec else None,
            "quality_report": (
                {
                    "passed": qa.passed,
                    "checks": qa.checks_json,
                    "failures": qa.failures_json,
                    "warnings": qa.warnings_json,
                }
                if qa
                else None
            ),
            "publishing": [
                {
                    "id": p.id,
                    "youtube_video_id": p.youtube_video_id,
                    "privacy_status": p.privacy_status,
                    "dry_run": p.dry_run,
                    "status": p.status,
                    "published_at": p.published_at.isoformat() if p.published_at else None,
                }
                for p in pubs
            ],
        }

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        return [
            {
                "id": j.id,
                "episode_id": j.episode_id,
                "job_type": j.job_type,
                "status": j.status,
                "stage": j.current_stage,
                "active_agent": j.active_agent,
                "progress_pct": j.progress_pct,
                "retry_count": j.retry_count,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat() if j.created_at else None,
            }
            for j in repo.list_jobs(limit=50)
        ]

    @app.post("/api/jobs/generate")
    def trigger_generate(req: GenerateRequest) -> dict[str, Any]:
        job_id = f"ui_{uuid.uuid4().hex[:10]}"
        repo.create_job(job_id=job_id, job_type="manual_generate", max_retries=cfg.scheduler.max_retries)

        def _worker() -> None:
            orch = ProductionOrchestrator(cfg, repo, event_callback=hub.publish_sync)
            try:
                orch.run_full_episode(
                    theme_hint=req.theme_hint,
                    preview=req.preview,
                    offline=req.offline,
                    job_id=job_id,
                    preset_override=req.preset,
                    duration_preset=req.duration_preset,
                    preview_revision_gate=req.revision_gate,
                )
            except Exception as exc:
                hub.publish_sync({"type": "job_error", "job_id": job_id, "error": str(exc)})

        threading.Thread(target=_worker, daemon=True).start()
        return {"queued": True, "job_id": job_id}

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, Any]:
        ok = repo.cancel_job(job_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Job not found")
        return {"cancelled": True, "job_id": job_id}

    @app.post("/api/jobs/{job_id}/retry")
    def retry_job(job_id: str) -> dict[str, Any]:
        job = repo.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")

        def _worker() -> None:
            orch = ProductionOrchestrator(cfg, repo, event_callback=hub.publish_sync)
            try:
                orch.run_full_episode(job_id=job_id)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()
        return {"retried": True, "job_id": job_id}

    @app.post("/api/episodes/{episode_id}/publish")
    def publish_episode(episode_id: str, req: PublishRequest) -> dict[str, Any]:
        pub = YouTubePublisher(cfg, repo)
        return pub.publish_episode(episode_id, force_dry_run=not req.live)

    @app.post("/api/episodes/{episode_id}/preview")
    def preview_episode(episode_id: str) -> dict[str, Any]:
        ep = repo.get_episode(episode_id)
        if ep is None or not ep.manifest_path or not Path(ep.manifest_path).exists():
            raise HTTPException(status_code=404, detail="Compiled manifest not found for episode")

        def _worker() -> None:
            orch = ProductionOrchestrator(cfg, repo, event_callback=hub.publish_sync)
            try:
                orch.render_from_timeline_file(Path(ep.manifest_path), preview=True)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()
        return {"started": True, "episode_id": episode_id}

    @app.post("/api/scheduler/start")
    def start_autonomous() -> dict[str, Any]:
        active_scheduler.resume_autonomous()
        return active_scheduler.get_status()

    @app.post("/api/scheduler/pause")
    def pause_autonomous() -> dict[str, Any]:
        active_scheduler.pause_autonomous()
        return active_scheduler.get_status()

    @app.post("/api/scheduler/kill-switch")
    def toggle_kill_switch(req: KillSwitchRequest) -> dict[str, Any]:
        save_runtime_overrides(cfg, {"publishing": {"emergency_kill_switch": req.enabled}})
        return {"emergency_kill_switch": cfg.publishing.emergency_kill_switch}

    @app.get("/api/characters")
    def list_characters() -> list[dict[str, Any]]:
        return [c.model_dump() for c in cfg.characters.values()]

    @app.get("/api/environments")
    def list_environments() -> list[dict[str, Any]]:
        return [e.model_dump() for e in cfg.environments.values()]

    @app.get("/api/analytics")
    def get_analytics() -> dict[str, Any]:
        return AnalyticsEngine(cfg, repo).get_insights_summary()

    @app.post("/api/analytics/refresh")
    def refresh_analytics() -> dict[str, Any]:
        engine = AnalyticsEngine(cfg, repo)
        synced = engine.sync_all_published()
        return {"synced": synced, "summary": engine.get_insights_summary()}

    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        # Strictly return non-secret settings + boolean OAuth readiness
        pub = YouTubePublisher(cfg, repo)
        return {
            "ollama": cfg.ollama.model_dump(),
            "ai": cfg.ai.model_dump(),
            "render": cfg.render.model_dump(),
            "video": cfg.video.model_dump(),
            "tts": cfg.tts.model_dump(),
            "scheduler": cfg.scheduler.model_dump(),
            "quality": cfg.quality.model_dump(),
            "publishing": cfg.publishing.model_dump(),
            "credentials_status": {
                "client_secrets_present": pub.client_secrets_path.exists(),
                "oauth_token_present": pub.token_path.exists(),
                "youtube_api_key_configured": bool(cfg.env_settings.youtube_api_key),
                "groq_key": ai_router.secrets.status_summary("groq"),
                "openrouter_key": ai_router.secrets.status_summary("openrouter"),
                "openai_compatible_key": ai_router.secrets.status_summary("openai_compatible"),
            },
        }

    # --- VoxelRiot 2.0 AI Control Center, Render Studio, Voice Preview & Quality Center ---

    def _serialize_ai_state(refresh_models: bool = False) -> dict[str, Any]:
        health_map = {
            h.provider: h.model_dump(mode="json")
            for h in ai_router.provider_health_list(refresh_models=refresh_models)
        }
        providers_out: list[dict[str, Any]] = []
        for pname, pcfg in cfg.ai.providers.items():
            prov_obj = ai_router.providers.get(pname)
            cached = ai_router.registry.cached_models(pname) if prov_obj else []
            providers_out.append(
                {
                    "name": pname,
                    "config": pcfg.model_dump(),
                    "capabilities": prov_obj.capabilities().model_dump() if prov_obj else {},
                    "secret": ai_router.secrets.status_summary(pname)
                    if pname != "ollama"
                    else {"configured": True, "source": "local", "masked_preview": ""},
                    "health": health_map.get(pname, {}),
                    "daily_requests_used": ai_router.usage_tracker.get_daily_requests(pname),
                    "models": [m.model_dump(exclude={"raw_metadata"}) for m in cached],
                }
            )
        return {
            "mode": cfg.ai.mode,
            "zero_cost_mode": cfg.ai.zero_cost_mode,
            "allow_paid_models": cfg.ai.allow_paid_models,
            "fallback_order": cfg.ai.fallback_order,
            "providers": providers_out,
            "agents": {k: v.model_dump() for k, v in cfg.ai.agents.items()},
            "usage": ai_router.usage_tracker.summary(),
        }

    @app.get("/api/ai/providers")
    def get_ai_providers(refresh: bool = False) -> dict[str, Any]:
        return _serialize_ai_state(refresh_models=refresh)

    @app.post("/api/ai/providers/{provider}/key")
    def update_ai_provider_key(provider: str, req: ProviderKeyRequest) -> dict[str, Any]:
        if provider not in cfg.ai.providers:
            raise HTTPException(status_code=404, detail=f"Unknown provider '{provider}'")
        backend_used = ai_router.secrets.set_key(provider, req.api_key)
        ai_router.guards[provider].reset_circuit()
        return {
            "provider": provider,
            "storage_backend": backend_used,
            "secret": ai_router.secrets.status_summary(provider),
        }

    @app.post("/api/ai/providers/{provider}/test")
    def test_ai_provider(provider: str) -> dict[str, Any]:
        return ai_router.test_provider(provider)

    @app.post("/api/ai/providers/{provider}/models/refresh")
    def refresh_ai_provider_models(provider: str) -> dict[str, Any]:
        prov = ai_router.providers.get(provider)
        if prov is None:
            raise HTTPException(status_code=404, detail=f"Unknown provider '{provider}'")
        try:
            models = ai_router.registry.refresh(prov)
            return {
                "ok": True,
                "provider": provider,
                "models": [m.model_dump(exclude={"raw_metadata"}) for m in models],
            }
        except Exception as exc:
            return {"ok": False, "provider": provider, "error": str(exc), "models": []}

    @app.patch("/api/ai/config")
    def patch_ai_config(req: AIConfigPatchRequest) -> dict[str, Any]:
        patch = {k: v for k, v in req.model_dump().items() if v is not None}
        if patch:
            save_runtime_overrides(cfg, {"ai": patch})
            ai_router.sync_provider_configs()
        return _serialize_ai_state(refresh_models=False)

    @app.get("/api/render/studio")
    def get_render_studio() -> dict[str, Any]:
        caps = list_backend_capabilities(cfg)
        runs = [
            {
                "id": b.id,
                "preset": b.preset,
                "backend": b.backend,
                "resolution": b.resolution,
                "fps": b.fps,
                "tts_ms": b.tts_ms,
                "render_ms": b.render_ms,
                "render_fps": b.render_fps,
                "encode_ms": b.encode_ms,
                "total_ms": b.total_ms,
                "peak_ram_mb": b.peak_ram_mb,
                "free_disk_gb": b.free_disk_gb,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in repo.list_benchmark_runs(limit=20)
        ]
        return {"config": cfg.render.model_dump(), "capabilities": caps, "benchmarks": runs}

    @app.post("/api/render/benchmark")
    def trigger_render_benchmark(req: BenchmarkRequest) -> dict[str, Any]:
        rows = run_benchmark(cfg, repo, presets=req.presets, trim_duration_sec=3.0)
        return {"completed": True, "results": rows}

    @app.post("/api/characters/{character_id}/voice-preview")
    def preview_character_voice(character_id: str) -> dict[str, Any]:
        if character_id not in cfg.characters:
            raise HTTPException(status_code=404, detail="Unknown character")
        tts = TTSEngine(cfg, repo=repo)
        cdef = cfg.characters[character_id]
        res = tts.synthesize(
            character_id,
            f"Hi! I am {cdef.display_name} from Blockheads.exe!",
        )
        prev_dir = cfg.resolve_path(cfg.paths.output_dir) / "previews"
        prev_dir.mkdir(parents=True, exist_ok=True)
        out_wav = prev_dir / f"voice_{character_id}.wav"
        out_wav.write_bytes(res.audio_path.read_bytes())
        return {
            "character_id": character_id,
            "provider": res.provider,
            "duration_sec": res.duration_sec,
            "audio_url": f"/api/media/previews/{out_wav.name}",
        }

    @app.get("/api/quality/inspections")
    def list_quality_inspections(limit: int = 30) -> list[dict[str, Any]]:
        out_root = cfg.resolve_path(cfg.paths.output_dir).resolve()
        rows = repo.list_visual_inspections(limit=limit)
        out: list[dict[str, Any]] = []
        for r in rows:
            frame_urls: list[str] = []
            for fp_str in r.frame_paths_json:
                try:
                    fp = Path(fp_str).resolve()
                    if fp.exists() and out_root in fp.parents:
                        rel = fp.relative_to(out_root).as_posix()
                        frame_urls.append(f"/api/media/{rel}")
                except Exception:
                    pass
            out.append(
                {
                    "id": r.id,
                    "episode_id": r.episode_id,
                    "revision_attempt": r.revision_attempt,
                    "total_score": r.total_score,
                    "verdict": r.verdict,
                    "category_scores": r.category_scores_json,
                    "defects": r.defects_json,
                    "repair_actions": r.repair_actions_json,
                    "frame_urls": frame_urls,
                    "vision_provider": r.vision_provider,
                    "vision_model": r.vision_model,
                    "vision_notes": r.vision_notes,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
            )
        return out

    @app.patch("/api/settings")
    def patch_settings(req: SettingsPatchRequest) -> dict[str, Any]:
        patch = {
            k: v
            for k, v in req.model_dump().items()
            if v is not None
        }
        save_runtime_overrides(cfg, patch)
        return get_settings()

    @app.get("/api/logs")
    def list_logs(limit: int = 100) -> dict[str, Any]:
        agent_rows = [
            {
                "id": a.id,
                "episode_id": a.episode_id,
                "agent_name": a.agent_name,
                "stage": a.stage,
                "model_name": a.model_name,
                "duration_ms": a.duration_ms,
                "success": a.success,
                "summary": a.summary,
                "error": a.error,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in repo.list_agent_logs(limit=limit)
        ]
        return {"logs": get_recent_logs(limit=limit), "agent_logs": agent_rows}

    @app.get("/api/media/{subpath:path}")
    def serve_media(subpath: str) -> FileResponse:
        out_root = cfg.resolve_path(cfg.paths.output_dir)
        target = ensure_within(out_root / subpath, out_root)
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="Media file not found")
        return FileResponse(target)

    @app.get("/api/assets-media/{subpath:path}")
    def serve_asset_media(subpath: str) -> FileResponse:
        assets_root = cfg.resolve_path(cfg.paths.assets_dir)
        target = ensure_within(assets_root / subpath, assets_root)
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="Asset file not found")
        return FileResponse(target)

    @app.get("/api/v3/reference-analysis")
    def get_v3_reference_analysis() -> dict[str, Any]:
        out_root = cfg.resolve_path(cfg.paths.output_dir)
        frames_dir = out_root / "reference_analysis" / "frames"
        sample_frames = []
        if frames_dir.exists():
            for p in sorted(frames_dir.glob("ref_*.jpg"))[:12]:
                sample_frames.append(f"/api/media/reference_analysis/frames/{p.name}")
        demo_frames: list[str] = []
        demos_dir = out_root / "demos"
        if demos_dir.exists():
            for p in sorted(demos_dir.glob("v3_*.png"))[:8]:
                demo_frames.append(f"/api/media/demos/{p.name}")
        return {
            "reference_metrics": {
                "resolution": "720x960",
                "aspect_ratio": "3:4",
                "fps": 60,
                "duration_sec": 142.13,
                "cuts_detected": 124,
                "median_shot_sec": 1.03,
                "mean_luma": 93.3,
                "mean_contrast_std": 54.8,
                "mean_hsv_saturation": 113.8,
                "audio_mean_db": -17.1,
                "audio_max_db": -3.6,
            },
            "reference_frames": sample_frames,
            "v3_demo_frames": demo_frames,
            "v3_demo_video": "/api/media/demos/wifi_router_v3_demo.mp4" if (demos_dir / "wifi_router_v3_demo.mp4").exists() else None,
        }

    @app.get("/api/v3/assets")
    def get_v3_assets() -> dict[str, Any]:
        fac = ProceduralAssetFactory(cfg.resolve_path(cfg.paths.assets_dir))
        if not fac.manifest_path.exists():
            fac.build_all()
        reg = fac.registry()
        sample_textures = [
            {
                "id": e.asset_id,
                "name": e.display_name,
                "category": e.category,
                "url": f"/api/assets-media/{e.relative_path}",
            }
            for e in fac.manifest.entries.values()
            if e.asset_type in {"texture", "face_decal"} and e.relative_path
        ][:36]
        return {
            "stats": fac.stats(),
            "capabilities": reg.catalog_summary(),
            "sample_textures": sample_textures,
        }

    @app.get("/api/v3/story-bible")
    def get_v3_story_bible() -> dict[str, Any]:
        bible = StoryBible.load(cfg.resolve_path(cfg.paths.data_dir) / "story_bible.json")
        return bible.model_dump()

    @app.get("/api/v3/storyboard")
    def get_v3_storyboard() -> dict[str, Any]:
        demos_dir = cfg.resolve_path(cfg.paths.output_dir) / "demos"
        manifest_file = demos_dir / "wifi_router_v3_manifest.json"
        if manifest_file.exists():
            m = EpisodeManifestV3.model_validate_json(manifest_file.read_text(encoding="utf-8"))
            return m.model_dump()
        return build_human_wifi_router_screenplay()

    @app.post("/api/v3/shots/{shot_id}/invalidate")
    def invalidate_cached_shot(shot_id: str) -> dict[str, Any]:
        cache_dir = cfg.resolve_path(cfg.paths.data_dir) / "shot_cache"
        removed = 0
        if cache_dir.exists():
            for fp in cache_dir.glob(f"{shot_id}_*.mp4"):
                fp.unlink(missing_ok=True)
                removed += 1
        return {"shot_id": shot_id, "invalidated_files": removed}

    @app.websocket("/ws/events")
    async def ws_events(ws: WebSocket) -> None:
        await hub.connect(ws)
        try:
            await ws.send_json({"type": "snapshot", "logs": get_recent_logs(limit=40)})
            while True:
                # Keep socket open; echo pings cleanly
                msg = await ws.receive_text()
                if msg == "ping":
                    await ws.send_text("pong")
        except WebSocketDisconnect:
            hub.disconnect(ws)
        except Exception:
            hub.disconnect(ws)

    # Serve built Vite React dashboard if compiled
    dist_dir = cfg.root_dir / "dashboard" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="dashboard")

    return app
