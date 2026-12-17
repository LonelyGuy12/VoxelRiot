"""YouTube performance tracking, correlation analysis, and creative feedback."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.publishing.youtube import YouTubePublisher
from voxelriot.utils.logging import get_logger


class AnalyticsEngine:
    """Retrieves permitted YouTube analytics and extracts non-causal creative signals."""

    def __init__(self, cfg: AppConfig, repo: Repository) -> None:
        self.cfg = cfg
        self.repo = repo
        self.logger = get_logger("voxelriot.analytics")

    def sync_all_published(self) -> int:
        """Fetch latest metrics for live uploaded YouTube videos."""
        pub = YouTubePublisher(self.cfg, self.repo)
        creds = pub.load_credentials()
        if creds is None:
            self.logger.info("analytics_sync_skipped", reason="no_oauth_credentials")
            return 0

        records = [
            r
            for r in self.repo.list_publishing_records(limit=100)
            if not r.dry_run and r.youtube_video_id
        ]
        if not records:
            return 0

        synced = 0
        try:
            from googleapiclient.discovery import build

            yt_data = build("youtube", "v3", credentials=creds)
            yt_analytics = build("youtubeAnalytics", "v2", credentials=creds)

            end_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            start_date = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%d")

            for rec in records:
                vid = rec.youtube_video_id
                if not vid:
                    continue
                v_resp = yt_data.videos().list(part="statistics", id=vid).execute()
                items = v_resp.get("items", [])
                stats = items[0].get("statistics", {}) if items else {}

                views = int(stats.get("viewCount", 0))
                likes = int(stats.get("likeCount", 0))
                engaged_views = views
                avg_dur = 0.0
                avg_pct = 0.0
                shares = 0
                subs = 0

                try:
                    a_resp = yt_analytics.reports().query(
                        ids="channel==MINE",
                        startDate=start_date,
                        endDate=end_date,
                        metrics="views,averageViewDuration,averageViewPercentage,likes,shares,subscribersGained",
                        filters=f"video=={vid}",
                    ).execute()
                    rows = a_resp.get("rows", [])
                    if rows:
                        row = rows[0]
                        views = int(row[0])
                        avg_dur = float(row[1])
                        avg_pct = float(row[2])
                        likes = int(row[3])
                        shares = int(row[4])
                        subs = int(row[5])
                except Exception:
                    pass

                self.repo.save_analytics(
                    episode_id=rec.episode_id,
                    youtube_video_id=vid,
                    views=views,
                    engaged_views=engaged_views,
                    avg_view_duration_sec=avg_dur,
                    avg_percentage_viewed=avg_pct,
                    likes=likes,
                    shares=shares,
                    subscribers_gained=subs,
                    raw_metrics_json={"statistics": stats},
                )
                synced += 1
        except Exception as exc:
            self.logger.warning("analytics_sync_error", error=str(exc))
        return synced

    def get_insights_summary(self) -> dict[str, Any]:
        """Compute historical episode stats and correlations without claiming causation."""
        episodes = self.repo.list_episodes(limit=200)
        analytics_rows = self.repo.list_analytics(limit=400)
        latest_by_ep: dict[str, Any] = {}
        for row in analytics_rows:
            if row.episode_id not in latest_by_ep:
                latest_by_ep[row.episode_id] = row

        cat_scores: dict[str, list[float]] = defaultdict(list)
        char_scores: dict[str, list[float]] = defaultdict(list)
        dur_scores: dict[str, list[float]] = defaultdict(list)

        total_views = 0
        total_likes = 0
        total_subs = 0
        pct_values: list[float] = []

        for ep in episodes:
            metric = latest_by_ep.get(ep.id)
            if metric is None:
                continue
            total_views += metric.views
            total_likes += metric.likes
            total_subs += metric.subscribers_gained
            pct_values.append(metric.avg_percentage_viewed)
            score = metric.avg_percentage_viewed + (metric.likes * 0.5)
            cat_scores[ep.category].append(score)
            combo = "+".join(sorted(ep.characters_json or []))
            if combo:
                char_scores[combo].append(score)
            bucket = "<25s" if ep.duration_sec < 25 else ("25-35s" if ep.duration_sec <= 35 else ">35s")
            dur_scores[bucket].append(score)

        def _rank(mapping: dict[str, list[float]]) -> list[dict[str, Any]]:
            ranked = [
                {
                    "name": k,
                    "sample_count": len(v),
                    "avg_score": round(sum(v) / len(v), 2),
                }
                for k, v in mapping.items()
                if v
            ]
            ranked.sort(key=lambda item: item["avg_score"], reverse=True)
            return ranked

        return {
            "total_episodes": len(episodes),
            "episodes_with_analytics": len(latest_by_ep),
            "total_views": total_views,
            "total_likes": total_likes,
            "total_subscribers_gained": total_subs,
            "avg_percentage_viewed": round(sum(pct_values) / len(pct_values), 2) if pct_values else 0.0,
            "category_correlations": _rank(cat_scores),
            "character_combo_correlations": _rank(char_scores),
            "duration_bucket_correlations": _rank(dur_scores),
            "note": (
                "Metrics reflect observed correlations across available channel samples; "
                "correlations do not guarantee future performance or imply causation."
            ),
        }

    def build_creative_guidance(self) -> str:
        """Produce structured, non-repetitive guidance for CreativeWriterAgent."""
        summary = self.get_insights_summary()
        if summary["episodes_with_analytics"] < 2:
            return (
                "Insufficient historical metrics yet. Explore diverse categories, "
                "start with a strong visual hook in the first 2 seconds, and vary character pairings."
            )
        top_cats = [c["name"] for c in summary["category_correlations"][:2]]
        top_combos = [c["name"] for c in summary["character_combo_correlations"][:2]]
        top_durs = [c["name"] for c in summary["duration_bucket_correlations"][:1]]
        return (
            f"Observed correlations (n={summary['episodes_with_analytics']}): "
            f"promising categories={top_cats}, promising character combos={top_combos}, "
            f"duration sweet spots={top_durs}. Keep exploring new formats (~25% novelty) to avoid repetition."
        )
