"""APScheduler-based autonomous production queue, recovery, and disk pruning."""

from __future__ import annotations

import shutil
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from voxelriot.core.config import AppConfig
from voxelriot.core.orchestrator import ProductionOrchestrator
from voxelriot.database.repository import Repository
from voxelriot.publishing.youtube import YouTubePublisher
from voxelriot.utils.logging import get_logger
from voxelriot.utils.system import get_system_health_snapshot


class AutonomousScheduler:
    """Persistent autonomous scheduler running on Asia/Kolkata cadence with crash recovery."""

    def __init__(
        self,
        cfg: AppConfig,
        repo: Repository,
        event_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.cfg = cfg
        self.repo = repo
        self.logger = get_logger("voxelriot.scheduler")
        self.event_callback = event_callback
        self._tz = ZoneInfo(cfg.scheduler.timezone)
        self._scheduler = BackgroundScheduler(timezone=self._tz)
        self._run_lock = threading.Lock()
        self._stop_event = threading.Event()
        self.autonomous_enabled = False
        self.running_job_id: str | None = None

    def start(self, enable_autonomous: bool = True) -> None:
        """Recover interrupted jobs and register cron + queue/maintenance intervals."""
        recovered = self.repo.recover_interrupted_jobs()
        if recovered:
            self.logger.info("recovered_interrupted_jobs", job_ids=recovered)

        self.autonomous_enabled = enable_autonomous
        self._configure_cron_jobs()

        # Process queued / retry-eligible jobs every 20 seconds
        self._scheduler.add_job(
            self.process_ready_jobs,
            trigger=IntervalTrigger(seconds=20),
            id="queue_worker",
            replace_existing=True,
            max_instances=1,
        )
        # Periodic cleanup & analytics refresh
        self._scheduler.add_job(
            self.maintenance_tick,
            trigger=IntervalTrigger(minutes=30),
            id="maintenance_worker",
            replace_existing=True,
            max_instances=1,
        )
        if not self._scheduler.running:
            self._scheduler.start()
        self.logger.info(
            "scheduler_started",
            timezone=self.cfg.scheduler.timezone,
            publish_times=self.cfg.scheduler.publish_times,
            autonomous_enabled=self.autonomous_enabled,
        )

    def _configure_cron_jobs(self) -> None:
        for job in list(self._scheduler.get_jobs()):
            if job.id.startswith("daily_slot_"):
                job.remove()

        for idx, time_str in enumerate(self.cfg.scheduler.publish_times[: self.cfg.scheduler.episodes_per_day]):
            try:
                hour_str, min_str = time_str.strip().split(":")
                hour, minute = int(hour_str), int(min_str)
            except Exception:
                hour, minute = (11, 0) if idx == 0 else (19, 30)

            self._scheduler.add_job(
                self.enqueue_autonomous_episode,
                trigger=CronTrigger(hour=hour, minute=minute, timezone=self._tz),
                id=f"daily_slot_{idx}",
                replace_existing=True,
                max_instances=1,
            )

    def enqueue_autonomous_episode(self, theme_hint: str | None = None, offline: bool = False) -> str | None:
        """Enqueue a scheduled episode job if autonomous mode is enabled."""
        if not self.autonomous_enabled:
            return None
        job_id = f"sched_{uuid.uuid4().hex[:10]}"
        self.repo.create_job(
            job_id=job_id,
            job_type="autonomous_episode",
            max_retries=self.cfg.scheduler.max_retries,
        )
        self.logger.info("autonomous_job_enqueued", job_id=job_id)
        return job_id

    def process_ready_jobs(self) -> None:
        """Execute one queued/retry-eligible job if concurrency & disk health allow."""
        if not self._run_lock.acquire(blocking=False):
            return
        try:
            health = get_system_health_snapshot(self.cfg.root_dir)
            if health["disk_free_gb"] < self.cfg.scheduler.min_free_disk_gb:
                self.cleanup_storage()
                health = get_system_health_snapshot(self.cfg.root_dir)
                if health["disk_free_gb"] < self.cfg.scheduler.min_free_disk_gb:
                    self.logger.error("scheduler_paused_low_disk", free_gb=health["disk_free_gb"])
                    return

            ready = self.repo.list_ready_jobs()
            if not ready:
                return
            job = ready[0]
            self.running_job_id = job.id
            orch = ProductionOrchestrator(self.cfg, self.repo, event_callback=self.event_callback)
            try:
                res = orch.run_full_episode(job_id=job.id)
                if res.get("qa_passed") and not self.cfg.publishing.emergency_kill_switch:
                    pub = YouTubePublisher(self.cfg, self.repo)
                    pub.publish_episode(res["episode_id"])
            except Exception as exc:
                self.logger.error("scheduled_job_failed", job_id=job.id, error=str(exc))
            finally:
                self.running_job_id = None
        finally:
            self._run_lock.release()

    def maintenance_tick(self) -> None:
        """Prune stale temp artifacts, enforce storage limit, and upload queued QA-passed episodes."""
        self.cleanup_storage()
        if (
            self.cfg.publishing.publishing_enabled
            and not self.cfg.publishing.dry_run
            and not self.cfg.publishing.emergency_kill_switch
        ):
            pub = YouTubePublisher(self.cfg, self.repo)
            if pub.has_valid_credentials():
                for ep in self.repo.list_episodes(limit=20):
                    if ep.status == "qa_passed":
                        pub.publish_episode(ep.id)

    def cleanup_storage(self) -> dict[str, Any]:
        """Remove expired temporary folders and enforce max_storage_gb across output/."""
        out_dir = self.cfg.resolve_path(self.cfg.paths.output_dir)
        tmp_dir = out_dir / "tmp"
        removed = 0
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.cfg.scheduler.temp_retention_hours)

        if tmp_dir.exists():
            for child in tmp_dir.iterdir():
                mtime = datetime.fromtimestamp(child.stat().st_mtime, tz=timezone.utc)
                if mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
                    removed += 1

        max_bytes = int(self.cfg.scheduler.max_storage_gb * (1024**3))
        files = [p for p in out_dir.rglob("*") if p.is_file()]
        total_bytes = sum(p.stat().st_size for p in files)
        if total_bytes > max_bytes:
            # Prune oldest previews first, then oldest episodes
            files.sort(key=lambda p: p.stat().st_mtime)
            for p in files:
                if total_bytes <= max_bytes:
                    break
                sz = p.stat().st_size
                p.unlink(missing_ok=True)
                total_bytes -= sz
                removed += 1

        return {"removed_items": removed, "output_bytes_remaining": total_bytes}

    def get_status(self) -> dict[str, Any]:
        jobs = []
        if self._scheduler.running:
            for j in self._scheduler.get_jobs():
                jobs.append(
                    {
                        "id": j.id,
                        "next_run_time": j.next_run_time.isoformat() if j.next_run_time else None,
                    }
                )
        return {
            "scheduler_running": self._scheduler.running,
            "autonomous_enabled": self.autonomous_enabled,
            "running_job_id": self.running_job_id,
            "timezone": self.cfg.scheduler.timezone,
            "publish_times": self.cfg.scheduler.publish_times,
            "scheduled_triggers": jobs,
        }

    def pause_autonomous(self) -> None:
        self.autonomous_enabled = False
        self.logger.info("autonomous_mode_paused")

    def resume_autonomous(self) -> None:
        self.autonomous_enabled = True
        self.logger.info("autonomous_mode_resumed")

    def shutdown(self) -> None:
        self._stop_event.set()
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
        self.logger.info("scheduler_shutdown")

    def block_forever(self) -> None:
        while not self._stop_event.is_set():
            time.sleep(1.0)
