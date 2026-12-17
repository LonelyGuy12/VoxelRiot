"""Transactional data access repository for VoxelRiot."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, select

from voxelriot.core.config import AppConfig
from voxelriot.database.models import (
    AgentLogRecord,
    AIProviderStateRecord,
    AIUsageLogRecord,
    AnalyticsRecord,
    AppSettingRecord,
    AssetRecord,
    AudioFileRecord,
    BenchmarkRunRecord,
    CharacterRecord,
    EnvironmentRecord,
    EpisodeRecord,
    IdeaRecord,
    ProductionJobRecord,
    PublishingRecord,
    QualityReportRecord,
    RenderManifestRecord,
    ScriptRecord,
    VisualInspectionRecord,
)
from voxelriot.database.session import DatabaseManager


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Repository:
    """High-level transactional repository wrapping DatabaseManager."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def sync_registries(self, cfg: AppConfig) -> None:
        """Upsert configured characters and environments into SQLite."""
        with self.db.session() as s:
            for char_id, char_def in cfg.characters.items():
                existing = s.get(CharacterRecord, char_id)
                payload = char_def.model_dump()
                if existing is None:
                    s.add(
                        CharacterRecord(
                            id=char_id,
                            display_name=char_def.display_name,
                            role=char_def.role,
                            personality=char_def.personality,
                            caption_color=char_def.caption_color,
                            config_json=payload,
                        )
                    )
                else:
                    existing.display_name = char_def.display_name
                    existing.role = char_def.role
                    existing.personality = char_def.personality
                    existing.caption_color = char_def.caption_color
                    existing.config_json = payload

            for env_id, env_def in cfg.environments.items():
                existing_env = s.get(EnvironmentRecord, env_id)
                payload = env_def.model_dump()
                if existing_env is None:
                    s.add(
                        EnvironmentRecord(
                            id=env_id,
                            display_name=env_def.display_name,
                            theme=env_def.theme,
                            config_json=payload,
                        )
                    )
                else:
                    existing_env.display_name = env_def.display_name
                    existing_env.theme = env_def.theme
                    existing_env.config_json = payload

    def register_asset(
        self,
        asset_id: str,
        asset_type: str,
        name: str,
        file_path: str,
        license_name: str = "Procedural-Original-MIT",
        source: str = "internal",
        commercial_allowed: bool = True,
        metadata: dict[str, Any] | None = None,
    ) -> AssetRecord:
        with self.db.session() as s:
            rec = s.get(AssetRecord, asset_id)
            if rec is None:
                rec = AssetRecord(
                    id=asset_id,
                    asset_type=asset_type,
                    name=name,
                    file_path=file_path,
                    license_name=license_name,
                    source=source,
                    commercial_allowed=commercial_allowed,
                    metadata_json=metadata or {},
                )
                s.add(rec)
            else:
                rec.file_path = file_path
                rec.license_name = license_name
                rec.commercial_allowed = commercial_allowed
                rec.metadata_json = metadata or {}
            s.flush()
            return rec

    def list_assets(self, asset_type: str | None = None) -> list[AssetRecord]:
        with self.db.session() as s:
            stmt = select(AssetRecord)
            if asset_type:
                stmt = stmt.where(AssetRecord.asset_type == asset_type)
            return list(s.scalars(stmt.order_by(AssetRecord.id)))

    # --- Ideas & Scripts ---

    def save_idea(self, **kwargs: Any) -> int:
        with self.db.session() as s:
            rec = IdeaRecord(**kwargs)
            s.add(rec)
            s.flush()
            return rec.id

    def mark_idea_selected(self, idea_id: int) -> None:
        with self.db.session() as s:
            rec = s.get(IdeaRecord, idea_id)
            if rec is not None:
                rec.selected = True

    def save_script(self, **kwargs: Any) -> int:
        with self.db.session() as s:
            rec = ScriptRecord(**kwargs)
            s.add(rec)
            s.flush()
            return rec.id

    def list_recent_scripts(self, limit: int = 25) -> list[ScriptRecord]:
        with self.db.session() as s:
            stmt = select(ScriptRecord).order_by(desc(ScriptRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    # --- Episodes & Manifests ---

    def upsert_episode(self, episode_id: str, **fields: Any) -> EpisodeRecord:
        with self.db.session() as s:
            rec = s.get(EpisodeRecord, episode_id)
            if rec is None:
                rec = EpisodeRecord(id=episode_id, **fields)
                s.add(rec)
            else:
                for k, v in fields.items():
                    if hasattr(rec, k):
                        setattr(rec, k, v)
            s.flush()
            return rec

    def get_episode(self, episode_id: str) -> EpisodeRecord | None:
        with self.db.session() as s:
            return s.get(EpisodeRecord, episode_id)

    def list_episodes(self, limit: int = 100) -> list[EpisodeRecord]:
        with self.db.session() as s:
            stmt = select(EpisodeRecord).order_by(desc(EpisodeRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    def save_manifest(
        self,
        episode_id: str,
        manifest_json: dict[str, Any],
        manifest_hash: str,
        total_duration_sec: float,
        schema_version: str = "1.0",
    ) -> int:
        with self.db.session() as s:
            rec = RenderManifestRecord(
                episode_id=episode_id,
                schema_version=schema_version,
                manifest_json=manifest_json,
                manifest_hash=manifest_hash,
                total_duration_sec=total_duration_sec,
            )
            s.add(rec)
            s.flush()
            return rec.id

    def get_latest_manifest(self, episode_id: str) -> RenderManifestRecord | None:
        with self.db.session() as s:
            stmt = (
                select(RenderManifestRecord)
                .where(RenderManifestRecord.episode_id == episode_id)
                .order_by(desc(RenderManifestRecord.id))
                .limit(1)
            )
            return s.scalars(stmt).first()

    # --- Audio cache ---

    def get_cached_audio(self, cache_key: str) -> AudioFileRecord | None:
        with self.db.session() as s:
            return s.get(AudioFileRecord, cache_key)

    def save_audio_cache(
        self,
        cache_key: str,
        character_id: str,
        provider: str,
        text_hash: str,
        file_path: str,
        duration_sec: float,
        sample_rate: int,
    ) -> None:
        with self.db.session() as s:
            rec = s.get(AudioFileRecord, cache_key)
            if rec is None:
                s.add(
                    AudioFileRecord(
                        cache_key=cache_key,
                        character_id=character_id,
                        provider=provider,
                        text_hash=text_hash,
                        file_path=file_path,
                        duration_sec=duration_sec,
                        sample_rate=sample_rate,
                    )
                )
            else:
                rec.file_path = file_path
                rec.duration_sec = duration_sec

    # --- Production Jobs & Crash Recovery ---

    def create_job(
        self,
        job_id: str,
        job_type: str = "full_episode",
        episode_id: str | None = None,
        max_retries: int = 3,
    ) -> ProductionJobRecord:
        with self.db.session() as s:
            rec = ProductionJobRecord(
                id=job_id,
                job_type=job_type,
                episode_id=episode_id,
                status="queued",
                current_stage="queued",
                max_retries=max_retries,
            )
            s.add(rec)
            s.flush()
            return rec

    def get_job(self, job_id: str) -> ProductionJobRecord | None:
        with self.db.session() as s:
            return s.get(ProductionJobRecord, job_id)

    def list_jobs(self, limit: int = 50) -> list[ProductionJobRecord]:
        with self.db.session() as s:
            stmt = select(ProductionJobRecord).order_by(desc(ProductionJobRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    def acquire_job_lock(self, job_id: str, owner: str) -> bool:
        """Atomically lock a queued/pending_resume job for execution."""
        with self.db.session() as s:
            rec = s.get(ProductionJobRecord, job_id)
            if rec is None:
                return False
            if rec.status in {"completed", "cancelled"}:
                return False
            if rec.lock_owner and rec.lock_owner != owner and rec.status == "running":
                return False
            now = _utcnow()
            rec.lock_owner = owner
            rec.locked_at = now
            rec.status = "running"
            if rec.started_at is None:
                rec.started_at = now
            return True

    def update_job_checkpoint(
        self,
        job_id: str,
        stage: str,
        progress_pct: float,
        checkpoint: dict[str, Any] | None = None,
        active_agent: str | None = None,
        episode_id: str | None = None,
    ) -> None:
        with self.db.session() as s:
            rec = s.get(ProductionJobRecord, job_id)
            if rec is None:
                return
            rec.current_stage = stage
            rec.progress_pct = progress_pct
            rec.active_agent = active_agent
            if episode_id:
                rec.episode_id = episode_id
            if checkpoint is not None:
                merged = dict(rec.checkpoint_json or {})
                merged.update(checkpoint)
                rec.checkpoint_json = merged

    def complete_job(self, job_id: str, episode_id: str | None = None) -> None:
        with self.db.session() as s:
            rec = s.get(ProductionJobRecord, job_id)
            if rec is None:
                return
            rec.status = "completed"
            rec.current_stage = "completed"
            rec.progress_pct = 100.0
            rec.active_agent = None
            rec.lock_owner = None
            rec.finished_at = _utcnow()
            if episode_id:
                rec.episode_id = episode_id

    def fail_job(
        self,
        job_id: str,
        error_message: str,
        base_backoff_seconds: int = 30,
    ) -> ProductionJobRecord | None:
        with self.db.session() as s:
            rec = s.get(ProductionJobRecord, job_id)
            if rec is None:
                return None
            rec.retry_count += 1
            rec.error_message = error_message
            rec.active_agent = None
            rec.lock_owner = None
            if rec.retry_count <= rec.max_retries:
                delay = base_backoff_seconds * (2 ** (rec.retry_count - 1))
                rec.status = "pending_resume"
                rec.next_retry_at = _utcnow() + timedelta(seconds=delay)
            else:
                rec.status = "failed"
                rec.finished_at = _utcnow()
            s.flush()
            return rec

    def cancel_job(self, job_id: str) -> bool:
        with self.db.session() as s:
            rec = s.get(ProductionJobRecord, job_id)
            if rec is None:
                return False
            rec.status = "cancelled"
            rec.active_agent = None
            rec.lock_owner = None
            rec.finished_at = _utcnow()
            return True

    def recover_interrupted_jobs(self) -> list[str]:
        """Convert jobs left in 'running' state after a crash back to 'pending_resume'."""
        recovered: list[str] = []
        with self.db.session() as s:
            stmt = select(ProductionJobRecord).where(ProductionJobRecord.status == "running")
            for rec in s.scalars(stmt):
                # Skip jobs owned by a currently alive local PID
                if rec.lock_owner and rec.lock_owner.startswith("pid:"):
                    try:
                        owner_pid = int(rec.lock_owner.split(":", 1)[1])
                        os.kill(owner_pid, 0)
                        continue
                    except (OSError, ValueError):
                        pass
                rec.status = "pending_resume"
                rec.lock_owner = None
                rec.active_agent = None
                rec.next_retry_at = _utcnow()
                recovered.append(rec.id)
        return recovered

    def list_ready_jobs(self) -> list[ProductionJobRecord]:
        """Return queued or retry-eligible jobs ready to run right now."""
        now = _utcnow()
        with self.db.session() as s:
            stmt = (
                select(ProductionJobRecord)
                .where(ProductionJobRecord.status.in_(["queued", "pending_resume"]))
                .order_by(ProductionJobRecord.created_at)
            )
            ready: list[ProductionJobRecord] = []
            for rec in s.scalars(stmt):
                if rec.next_retry_at is None or rec.next_retry_at.replace(tzinfo=timezone.utc) <= now:
                    ready.append(rec)
            return ready

    # --- Quality, Publishing, Analytics, Agent Logs, Settings ---

    def save_quality_report(
        self,
        episode_id: str,
        passed: bool,
        checks: dict[str, Any],
        failures: list[str],
        warnings: list[str],
        frame_hashes: list[str],
    ) -> int:
        with self.db.session() as s:
            rec = QualityReportRecord(
                episode_id=episode_id,
                passed=passed,
                checks_json=checks,
                failures_json=failures,
                warnings_json=warnings,
                frame_hashes_json=frame_hashes,
            )
            s.add(rec)
            s.flush()
            return rec.id

    def get_latest_quality_report(self, episode_id: str) -> QualityReportRecord | None:
        with self.db.session() as s:
            stmt = (
                select(QualityReportRecord)
                .where(QualityReportRecord.episode_id == episode_id)
                .order_by(desc(QualityReportRecord.id))
                .limit(1)
            )
            return s.scalars(stmt).first()

    def list_recent_frame_hashes(self, exclude_episode_id: str | None = None, limit: int = 30) -> list[list[str]]:
        with self.db.session() as s:
            stmt = select(QualityReportRecord).order_by(desc(QualityReportRecord.id)).limit(limit)
            results: list[list[str]] = []
            for rec in s.scalars(stmt):
                if exclude_episode_id and rec.episode_id == exclude_episode_id:
                    continue
                if rec.frame_hashes_json:
                    results.append(rec.frame_hashes_json)
            return results

    def has_published_content_hash(self, content_hash: str) -> bool:
        if not content_hash:
            return False
        with self.db.session() as s:
            stmt = select(PublishingRecord).where(
                PublishingRecord.content_hash == content_hash,
                PublishingRecord.dry_run.is_(False),
                PublishingRecord.status.in_(["uploaded", "published"]),
            )
            return s.scalars(stmt).first() is not None

    def save_publishing_record(self, **kwargs: Any) -> int:
        with self.db.session() as s:
            rec = PublishingRecord(**kwargs)
            s.add(rec)
            s.flush()
            return rec.id

    def list_publishing_records(self, limit: int = 100) -> list[PublishingRecord]:
        with self.db.session() as s:
            stmt = select(PublishingRecord).order_by(desc(PublishingRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    def get_daily_quota_used(self) -> int:
        since = _utcnow() - timedelta(hours=24)
        with self.db.session() as s:
            stmt = select(PublishingRecord).where(
                PublishingRecord.created_at >= since,
                PublishingRecord.dry_run.is_(False),
            )
            return sum(r.quota_used for r in s.scalars(stmt))

    def get_daily_upload_count(self) -> int:
        since = _utcnow() - timedelta(hours=24)
        with self.db.session() as s:
            stmt = select(PublishingRecord).where(
                PublishingRecord.created_at >= since,
                PublishingRecord.dry_run.is_(False),
                PublishingRecord.status.in_(["uploaded", "published"]),
            )
            return len(list(s.scalars(stmt)))

    def save_analytics(self, **kwargs: Any) -> int:
        with self.db.session() as s:
            rec = AnalyticsRecord(**kwargs)
            s.add(rec)
            s.flush()
            return rec.id

    def list_analytics(self, limit: int = 100) -> list[AnalyticsRecord]:
        with self.db.session() as s:
            stmt = select(AnalyticsRecord).order_by(desc(AnalyticsRecord.fetched_at)).limit(limit)
            return list(s.scalars(stmt))

    def log_agent_execution(
        self,
        agent_name: str,
        stage: str,
        duration_ms: int,
        success: bool = True,
        summary: str = "",
        error: str | None = None,
        episode_id: str | None = None,
        job_id: str | None = None,
        model_name: str = "",
    ) -> None:
        with self.db.session() as s:
            s.add(
                AgentLogRecord(
                    episode_id=episode_id,
                    job_id=job_id,
                    agent_name=agent_name,
                    stage=stage,
                    model_name=model_name,
                    duration_ms=duration_ms,
                    success=success,
                    summary=summary,
                    error=error,
                )
            )

    def list_agent_logs(self, limit: int = 100) -> list[AgentLogRecord]:
        with self.db.session() as s:
            stmt = select(AgentLogRecord).order_by(desc(AgentLogRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    def set_setting(self, key: str, value: dict[str, Any]) -> None:
        with self.db.session() as s:
            rec = s.get(AppSettingRecord, key)
            if rec is None:
                s.add(AppSettingRecord(key=key, value_json=value))
            else:
                rec.value_json = value

    def get_setting(self, key: str) -> dict[str, Any] | None:
        with self.db.session() as s:
            rec = s.get(AppSettingRecord, key)
            return rec.value_json if rec is not None else None

    # --- VoxelRiot 2.0 AI usage, inspection, and benchmark persistence ---

    def log_ai_usage(
        self,
        agent_name: str,
        provider: str,
        model_id: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        estimated_cost_usd: float = 0.0,
        latency_ms: int = 0,
        cached: bool = False,
        fallback_from: str | None = None,
        success: bool = True,
        error: str | None = None,
        episode_id: str | None = None,
    ) -> int:
        with self.db.session() as s:
            rec = AIUsageLogRecord(
                episode_id=episode_id,
                agent_name=agent_name,
                provider=provider,
                model_id=model_id,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                estimated_cost_usd=estimated_cost_usd,
                latency_ms=latency_ms,
                cached=cached,
                fallback_from=fallback_from,
                success=success,
                error=error,
            )
            s.add(rec)
            s.flush()
            return rec.id

    def get_daily_ai_requests(self, provider: str) -> int:
        since = _utcnow() - timedelta(hours=24)
        with self.db.session() as s:
            stmt = select(AIUsageLogRecord).where(
                AIUsageLogRecord.provider == provider,
                AIUsageLogRecord.created_at >= since,
                AIUsageLogRecord.cached.is_(False),
            )
            return len(list(s.scalars(stmt)))

    def list_ai_usage(self, limit: int = 100) -> list[AIUsageLogRecord]:
        with self.db.session() as s:
            stmt = select(AIUsageLogRecord).order_by(desc(AIUsageLogRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    def get_ai_usage_summary(self) -> dict[str, Any]:
        with self.db.session() as s:
            rows = list(s.scalars(select(AIUsageLogRecord)))
            by_provider: dict[str, dict[str, Any]] = {}
            total_cost = 0.0
            total_tokens = 0
            fallback_count = 0
            for r in rows:
                entry = by_provider.setdefault(
                    r.provider,
                    {
                        "requests": 0,
                        "successes": 0,
                        "errors": 0,
                        "cached_hits": 0,
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                        "estimated_cost_usd": 0.0,
                        "avg_latency_ms": 0.0,
                        "_latency_sum": 0,
                    },
                )
                entry["requests"] += 1
                if r.success:
                    entry["successes"] += 1
                else:
                    entry["errors"] += 1
                if r.cached:
                    entry["cached_hits"] += 1
                if r.fallback_from:
                    fallback_count += 1
                entry["prompt_tokens"] += r.prompt_tokens
                entry["completion_tokens"] += r.completion_tokens
                entry["total_tokens"] += r.total_tokens
                entry["estimated_cost_usd"] += r.estimated_cost_usd
                entry["_latency_sum"] += r.latency_ms
                total_cost += r.estimated_cost_usd
                total_tokens += r.total_tokens

            for entry in by_provider.values():
                req = max(1, entry["requests"] - entry["cached_hits"])
                entry["avg_latency_ms"] = round(entry.pop("_latency_sum") / req, 1)
                entry["estimated_cost_usd"] = round(entry["estimated_cost_usd"], 6)

            return {
                "total_requests": len(rows),
                "total_tokens": total_tokens,
                "estimated_cost_usd": round(total_cost, 6),
                "fallback_events": fallback_count,
                "by_provider": by_provider,
            }

    def upsert_provider_state(
        self,
        provider: str,
        healthy: bool,
        circuit_open: bool,
        cooldown_until: datetime | None,
        avg_latency_ms: float,
        success_count: int,
        error_count: int,
        last_error: str | None,
        recent_errors: list[dict[str, Any]],
        rate_limit: dict[str, Any],
    ) -> None:
        with self.db.session() as s:
            rec = s.get(AIProviderStateRecord, provider)
            if rec is None:
                rec = AIProviderStateRecord(
                    provider=provider,
                    healthy=healthy,
                    circuit_open=circuit_open,
                    cooldown_until=cooldown_until,
                    avg_latency_ms=avg_latency_ms,
                    success_count=success_count,
                    error_count=error_count,
                    last_error=last_error,
                    recent_errors_json=recent_errors,
                    rate_limit_json=rate_limit,
                )
                s.add(rec)
            else:
                rec.healthy = healthy
                rec.circuit_open = circuit_open
                rec.cooldown_until = cooldown_until
                rec.avg_latency_ms = avg_latency_ms
                rec.success_count = success_count
                rec.error_count = error_count
                rec.last_error = last_error
                rec.recent_errors_json = recent_errors
                rec.rate_limit_json = rate_limit

    def list_provider_states(self) -> list[AIProviderStateRecord]:
        with self.db.session() as s:
            return list(s.scalars(select(AIProviderStateRecord)))

    def save_visual_inspection(
        self,
        episode_id: str,
        revision_attempt: int,
        total_score: float,
        verdict: str,
        category_scores: dict[str, float],
        defects: list[dict[str, Any]],
        repair_actions: list[dict[str, Any]],
        frame_paths: list[str],
        vision_provider: str | None = None,
        vision_model: str | None = None,
        vision_notes: str = "",
    ) -> int:
        with self.db.session() as s:
            rec = VisualInspectionRecord(
                episode_id=episode_id,
                revision_attempt=revision_attempt,
                total_score=total_score,
                verdict=verdict,
                category_scores_json=category_scores,
                defects_json=defects,
                repair_actions_json=repair_actions,
                frame_paths_json=frame_paths,
                vision_provider=vision_provider,
                vision_model=vision_model,
                vision_notes=vision_notes,
            )
            s.add(rec)
            s.flush()
            return rec.id

    def list_visual_inspections(
        self, episode_id: str | None = None, limit: int = 50
    ) -> list[VisualInspectionRecord]:
        with self.db.session() as s:
            stmt = select(VisualInspectionRecord)
            if episode_id:
                stmt = stmt.where(VisualInspectionRecord.episode_id == episode_id)
            stmt = stmt.order_by(desc(VisualInspectionRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))

    def save_benchmark_run(
        self,
        preset: str,
        backend: str,
        resolution: str,
        fps: int,
        ai_latency_ms: int,
        tts_ms: int,
        render_ms: int,
        render_fps: float,
        encode_ms: int,
        total_ms: int,
        peak_ram_mb: float,
        free_disk_gb: float,
        metrics: dict[str, Any],
    ) -> int:
        with self.db.session() as s:
            rec = BenchmarkRunRecord(
                preset=preset,
                backend=backend,
                resolution=resolution,
                fps=fps,
                ai_latency_ms=ai_latency_ms,
                tts_ms=tts_ms,
                render_ms=render_ms,
                render_fps=render_fps,
                encode_ms=encode_ms,
                total_ms=total_ms,
                peak_ram_mb=peak_ram_mb,
                free_disk_gb=free_disk_gb,
                metrics_json=metrics,
            )
            s.add(rec)
            s.flush()
            return rec.id

    def list_benchmark_runs(self, limit: int = 30) -> list[BenchmarkRunRecord]:
        with self.db.session() as s:
            stmt = select(BenchmarkRunRecord).order_by(desc(BenchmarkRunRecord.created_at)).limit(limit)
            return list(s.scalars(stmt))
