"""Usage, token accounting, latency, and fallback tracking backed by SQLite Repository."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Any

from voxelriot.ai.providers.base import AIResponse
from voxelriot.ai.rate_limiter import ProviderGuardState
from voxelriot.database.repository import Repository


class AIUsageTracker:
    """Tracks requests, tokens, latency, errors, and automatic fallback transitions."""

    def __init__(self, repo: Repository | None = None) -> None:
        self.repo = repo
        self._daily_counts: dict[str, int] = {}
        self._fallback_history: deque[dict[str, Any]] = deque(maxlen=50)

    def get_daily_requests(self, provider: str) -> int:
        if self.repo is not None:
            try:
                return self.repo.get_daily_ai_requests(provider)
            except Exception:
                pass
        return self._daily_counts.get(provider, 0)

    def record_success(
        self,
        agent_name: str,
        response: AIResponse,
        guard: ProviderGuardState,
        fallback_from: str | None = None,
        episode_id: str | None = None,
    ) -> None:
        guard.record_success(response.latency_ms, rate_limit=response.rate_limit)
        if not response.cached:
            self._daily_counts[response.provider] = self._daily_counts.get(response.provider, 0) + 1
        if fallback_from:
            self._fallback_history.appendleft(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "agent": agent_name,
                    "from_provider": fallback_from,
                    "to_provider": response.provider,
                    "model": response.model,
                }
            )
        if self.repo is not None:
            try:
                self.repo.log_ai_usage(
                    agent_name=agent_name,
                    provider=response.provider,
                    model_id=response.raw_provider_model or response.model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    estimated_cost_usd=response.estimated_cost_usd,
                    latency_ms=response.latency_ms,
                    cached=response.cached,
                    fallback_from=fallback_from,
                    success=True,
                    episode_id=episode_id,
                )
                self._persist_guard(guard)
            except Exception:
                pass

    def record_failure(
        self,
        agent_name: str,
        provider: str,
        model_id: str,
        error: str,
        guard: ProviderGuardState,
        episode_id: str | None = None,
    ) -> None:
        self._daily_counts[provider] = self._daily_counts.get(provider, 0) + 1
        if self.repo is not None:
            try:
                self.repo.log_ai_usage(
                    agent_name=agent_name,
                    provider=provider,
                    model_id=model_id,
                    success=False,
                    error=error[:400],
                    episode_id=episode_id,
                )
                self._persist_guard(guard)
            except Exception:
                pass

    def _persist_guard(self, guard: ProviderGuardState) -> None:
        if self.repo is None:
            return
        self.repo.upsert_provider_state(
            provider=guard.provider,
            healthy=not guard.circuit_open,
            circuit_open=guard.circuit_open,
            cooldown_until=guard.cooldown_until,
            avg_latency_ms=guard.avg_latency_ms,
            success_count=guard.success_count,
            error_count=guard.error_count,
            last_error=guard.recent_errors[0]["error"] if guard.recent_errors else None,
            recent_errors=list(guard.recent_errors),
            rate_limit=guard.last_rate_limit.model_dump() if guard.last_rate_limit else {},
        )

    def get_fallback_history(self, limit: int = 20) -> list[dict[str, Any]]:
        return list(self._fallback_history)[:limit]

    def summary(self) -> dict[str, Any]:
        if self.repo is not None:
            try:
                data = self.repo.get_ai_usage_summary()
                data["fallback_history"] = self.get_fallback_history(15)
                return data
            except Exception:
                pass
        return {
            "total_requests": sum(self._daily_counts.values()),
            "total_tokens": 0,
            "estimated_cost_usd": 0.0,
            "fallback_events": len(self._fallback_history),
            "by_provider": {},
            "fallback_history": self.get_fallback_history(15),
        }
