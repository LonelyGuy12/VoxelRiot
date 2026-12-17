"""Official YouTube Data API v3 publishing, OAuth 2.0, dry-run, and safety guardrails."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.utils.logging import get_logger

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


class YouTubePublisher:
    """Manages OAuth 2.0 credentials and safe resumable YouTube uploads."""

    def __init__(self, cfg: AppConfig, repo: Repository) -> None:
        self.cfg = cfg
        self.repo = repo
        self.logger = get_logger("voxelriot.publishing.youtube")

    @property
    def client_secrets_path(self) -> Path:
        return self.cfg.resolve_path(self.cfg.env_settings.youtube_client_secrets)

    @property
    def token_path(self) -> Path:
        return self.cfg.resolve_path(self.cfg.env_settings.youtube_token_path)

    def has_valid_credentials(self) -> bool:
        return self.client_secrets_path.exists() and self.token_path.exists()

    def load_credentials(self) -> Any:
        """Load and refresh Google OAuth2 credentials without ever logging secrets."""
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        if not self.token_path.exists():
            return None
        creds = Credentials.from_authorized_user_file(str(self.token_path), YOUTUBE_SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
        return creds if creds and creds.valid else None

    def authenticate_interactive(self) -> tuple[bool, str]:
        """Run InstalledAppFlow in a local browser to store refreshable OAuth credentials."""
        if not self.client_secrets_path.exists():
            return (
                False,
                f"Missing OAuth client secrets file at {self.client_secrets_path}. "
                "Download OAuth Desktop Client JSON from Google Cloud Console and place it there.",
            )
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow

            flow = InstalledAppFlow.from_client_secrets_file(
                str(self.client_secrets_path), YOUTUBE_SCOPES
            )
            creds = flow.run_local_server(port=0)
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
            self.logger.info("youtube_oauth_authenticated", token_path=str(self.token_path))
            return True, f"YouTube OAuth 2.0 credentials saved securely to {self.token_path}"
        except Exception as exc:
            self.logger.error("youtube_oauth_failed", error=str(exc))
            return False, f"Authentication failed: {exc}"

    def publish_episode(
        self,
        episode_id: str,
        force_dry_run: bool | None = None,
        scheduled_publish_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Upload or dry-run an episode with strict kill-switch, QA, quota, and duplicate checks."""
        if self.cfg.publishing.emergency_kill_switch:
            return {
                "success": False,
                "status": "blocked_kill_switch",
                "message": "Emergency publishing kill switch is ACTIVE.",
            }

        ep = self.repo.get_episode(episode_id)
        if ep is None:
            return {"success": False, "status": "not_found", "message": f"Episode '{episode_id}' not found"}

        if not ep.final_video_path or not Path(ep.final_video_path).exists():
            return {"success": False, "status": "missing_video", "message": "Rendered MP4 video file is missing"}

        if self.cfg.safety.require_qa_pass_before_upload:
            qa = self.repo.get_latest_quality_report(episode_id)
            if qa is None or not qa.passed:
                return {
                    "success": False,
                    "status": "qa_required",
                    "message": "Episode has not passed automated QA checks.",
                }

        is_dry_run = (
            force_dry_run
            if force_dry_run is not None
            else (self.cfg.publishing.dry_run or not self.cfg.publishing.publishing_enabled)
        )

        # Enforce owner-configured audience & privacy policy (never LLM-decided).
        privacy = self.cfg.publishing.default_privacy_status
        if privacy == "public" and not (
            self.cfg.publishing.allow_public_publishing
            and self.cfg.publishing.policy_acknowledged_by_owner
        ):
            privacy = "private"

        if scheduled_publish_at is not None and privacy != "private":
            privacy = "private"

        meta = ep.metadata_json or {}
        title = str(meta.get("publish_title") or ep.title)[:100]
        description = str(
            meta.get("publish_description")
            or f"{ep.hook_text}\n\nChannel: {self.cfg.studio.default_channel}"
        )[:5000]
        hashtags = [str(h).lstrip("#") for h in meta.get("hashtags", ["Shorts", "Animation", "Comedy"])]

        body: dict[str, Any] = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": hashtags[:15],
                "categoryId": self.cfg.publishing.category_id,
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": self.cfg.publishing.made_for_kids,
                "containsSyntheticMedia": self.cfg.publishing.contains_synthetic_media,
            },
        }
        if scheduled_publish_at is not None:
            body["status"]["publishAt"] = scheduled_publish_at.astimezone(timezone.utc).isoformat()

        if is_dry_run:
            rec_id = self.repo.save_publishing_record(
                episode_id=episode_id,
                platform="youtube",
                youtube_video_id=f"dryrun_{episode_id}",
                title=title,
                privacy_status=privacy,
                dry_run=True,
                status="dry_run",
                content_hash=ep.content_hash,
                quota_used=0,
                response_json={"simulated_request": body},
                published_at=datetime.now(timezone.utc),
            )
            self.logger.info("youtube_dry_run_ok", episode_id=episode_id, privacy=privacy)
            return {
                "success": True,
                "dry_run": True,
                "record_id": rec_id,
                "status": "dry_run",
                "privacy_status": privacy,
                "payload": body,
            }

        # Live upload guards
        if self.repo.has_published_content_hash(ep.content_hash):
            return {
                "success": False,
                "status": "duplicate_blocked",
                "message": "Duplicate content hash already published; upload aborted.",
            }

        daily_uploads = self.repo.get_daily_upload_count()
        if daily_uploads >= self.cfg.publishing.max_uploads_per_day:
            return {
                "success": False,
                "status": "daily_limit_reached",
                "message": f"Daily upload cap ({self.cfg.publishing.max_uploads_per_day}) reached.",
            }

        quota_used = self.repo.get_daily_quota_used()
        if quota_used + self.cfg.publishing.upload_quota_cost > self.cfg.publishing.youtube_daily_quota_limit:
            return {
                "success": False,
                "status": "quota_exhausted",
                "message": "YouTube daily API quota safeguard reached.",
            }

        creds = self.load_credentials()
        if creds is None:
            return {
                "success": False,
                "status": "auth_required",
                "message": "YouTube OAuth credentials missing or expired. Run `voxelriot authenticate`.",
            }

        try:
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload

            youtube = build("youtube", "v3", credentials=creds)
            media = MediaFileUpload(
                str(ep.final_video_path),
                mimetype="video/mp4",
                chunksize=4 * 1024 * 1024,
                resumable=True,
            )
            request = youtube.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media,
            )
            response = None
            retries = 0
            while response is None:
                status, response = request.next_chunk()
                if status:
                    self.logger.info("youtube_upload_progress", episode_id=episode_id, pct=round(status.progress() * 100, 1))
                if response is None and retries > 5:
                    raise RuntimeError("Exceeded resumable upload chunk retries")
                retries += 1

            video_id = response.get("id")
            self.repo.save_publishing_record(
                episode_id=episode_id,
                platform="youtube",
                youtube_video_id=video_id,
                title=title,
                privacy_status=privacy,
                dry_run=False,
                status="uploaded",
                content_hash=ep.content_hash,
                quota_used=self.cfg.publishing.upload_quota_cost,
                response_json=response,
                published_at=datetime.now(timezone.utc),
            )
            self.repo.upsert_episode(episode_id, status="published")
            self.logger.info("youtube_upload_complete", episode_id=episode_id, video_id=video_id, privacy=privacy)
            # Note: Vertical 9:16 Shorts do not reliably support custom thumbnail uploads via API;
            # generated thumbnail stays retained locally for dashboard preview & inspection.
            return {
                "success": True,
                "dry_run": False,
                "status": "uploaded",
                "youtube_video_id": video_id,
                "privacy_status": privacy,
                "thumbnail_retained_locally": bool(ep.thumbnail_path),
            }
        except Exception as exc:
            self.logger.error("youtube_upload_error", episode_id=episode_id, error=str(exc))
            time.sleep(0.2)
            self.repo.save_publishing_record(
                episode_id=episode_id,
                platform="youtube",
                youtube_video_id=None,
                title=title,
                privacy_status=privacy,
                dry_run=False,
                status="failed",
                content_hash=ep.content_hash,
                quota_used=0,
                response_json={"error": str(exc)},
            )
            return {"success": False, "status": "upload_failed", "message": str(exc)}
