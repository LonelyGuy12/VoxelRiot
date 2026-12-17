"""Rate-limit header parsing, exponential backoff with jitter, concurrency guards, and circuit breakers."""

from __future__ import annotations

import random
import re
import threading
import time
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

from voxelriot.ai.providers.base import RateLimitSnapshot


def parse_duration_seconds(raw: str | float | int | None) -> float | None:
    """Parse HTTP Retry-After or Groq reset strings like '1m30s', '45.2s', '500ms', '12'."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return max(0.0, float(raw))
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        return float(text)
    try:
        return float(text)
    except ValueError:
        pass

    total = 0.0
    matched = False
    for amount, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h)", text.lower()):
        matched = True
        val = float(amount)
        if unit == "ms":
            total += val / 1000.0
        elif unit == "s":
            total += val
        elif unit == "m":
            total += val * 60.0
        elif unit == "h":
            total += val * 3600.0
    return total if matched else None


def parse_rate_limit_headers(headers: Any) -> RateLimitSnapshot | None:
    """Extract normalized RateLimitSnapshot from HTTP response headers."""
    if not headers:
        return None
    low = {str(k).lower(): str(v) for k, v in headers.items()}

    def _int(key: str) -> int | None:
        val = low.get(key)
        if val is None:
            return None
        try:
            return int(float(val))
        except ValueError:
            return None

    snap = RateLimitSnapshot(
        limit_requests=_int("x-ratelimit-limit-requests"),
        remaining_requests=_int("x-ratelimit-remaining-requests"),
        reset_requests_sec=parse_duration_seconds(low.get("x-ratelimit-reset-requests")),
        limit_tokens=_int("x-ratelimit-limit-tokens"),
        remaining_tokens=_int("x-ratelimit-remaining-tokens"),
        reset_tokens_sec=parse_duration_seconds(low.get("x-ratelimit-reset-tokens")),
        retry_after_sec=parse_duration_seconds(low.get("retry-after")),
    )
    if all(
        getattr(snap, f) is None
        for f in (
            "limit_requests",
            "remaining_requests",
            "reset_requests_sec",
            "limit_tokens",
            "remaining_tokens",
            "reset_tokens_sec",
            "retry_after_sec",
        )
    ):
        return None
    return snap


def compute_backoff_seconds(
    attempt: int,
    base_seconds: float = 1.5,
    max_seconds: float = 30.0,
    retry_after_sec: float | None = None,
) -> float:
    """Compute bounded exponential backoff with symmetric jitter, honoring Retry-After."""
    if retry_after_sec is not None and retry_after_sec > 0:
        return min(max_seconds, retry_after_sec + random.uniform(0.05, 0.4))
    exp = min(max_seconds, base_seconds * (2 ** max(0, attempt - 1)))
    jitter = random.uniform(0.0, exp * 0.35)
    return min(max_seconds, exp + jitter)


class ProviderGuardState:
    """Thread-safe runtime circuit breaker, cooldown, latency, and concurrency gate per provider."""

    def __init__(
        self,
        provider: str,
        max_concurrent: int = 2,
        failure_threshold: int = 3,
        default_cooldown_seconds: int = 60,
    ) -> None:
        self.provider = provider
        self.semaphore = threading.BoundedSemaphore(max(1, max_concurrent))
        self.lock = threading.Lock()
        self.failure_threshold = failure_threshold
        self.default_cooldown_seconds = default_cooldown_seconds
        self.consecutive_failures = 0
        self.success_count = 0
        self.error_count = 0
        self.latency_samples: deque[int] = deque(maxlen=50)
        self.recent_errors: deque[dict[str, Any]] = deque(maxlen=10)
        self.cooldown_until: datetime | None = None
        self.circuit_open = False
        self.last_rate_limit: RateLimitSnapshot | None = None

    @contextmanager
    def acquire_slot(self, timeout_sec: float = 10.0) -> Iterator[None]:
        acquired = self.semaphore.acquire(timeout=timeout_sec)
        if not acquired:
            raise TimeoutError(f"Concurrency limit reached for provider '{self.provider}'")
        try:
            yield
        finally:
            self.semaphore.release()

    def is_available(self) -> tuple[bool, str]:
        with self.lock:
            now = datetime.now(timezone.utc)
            if self.cooldown_until and now < self.cooldown_until:
                rem = int((self.cooldown_until - now).total_seconds())
                return False, f"cooldown_active ({rem}s remaining)"
            if self.circuit_open and self.cooldown_until and now >= self.cooldown_until:
                # Half-open recovery probe permitted after cooldown elapses
                return True, "half_open_probe"
            if self.circuit_open:
                return False, "circuit_open"
            return True, "available"

    def record_success(self, latency_ms: int, rate_limit: RateLimitSnapshot | None = None) -> None:
        with self.lock:
            self.consecutive_failures = 0
            self.circuit_open = False
            self.cooldown_until = None
            self.success_count += 1
            self.latency_samples.append(max(0, latency_ms))
            if rate_limit is not None:
                self.last_rate_limit = rate_limit

    def record_failure(
        self,
        error_msg: str,
        cooldown_sec: float | None = None,
        rate_limit: RateLimitSnapshot | None = None,
        open_circuit_immediately: bool = False,
    ) -> None:
        with self.lock:
            self.error_count += 1
            self.consecutive_failures += 1
            self.recent_errors.appendleft(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "error": error_msg[:300],
                }
            )
            if rate_limit is not None:
                self.last_rate_limit = rate_limit
            if open_circuit_immediately or self.consecutive_failures >= self.failure_threshold:
                self.circuit_open = True
                wait_s = max(5.0, float(cooldown_sec or self.default_cooldown_seconds))
                self.cooldown_until = datetime.now(timezone.utc) + timedelta(seconds=wait_s)
            elif cooldown_sec and cooldown_sec > 0:
                self.cooldown_until = datetime.now(timezone.utc) + timedelta(seconds=cooldown_sec)

    def reset_circuit(self) -> None:
        with self.lock:
            self.consecutive_failures = 0
            self.circuit_open = False
            self.cooldown_until = None

    @property
    def avg_latency_ms(self) -> float:
        with self.lock:
            if not self.latency_samples:
                return 0.0
            return round(sum(self.latency_samples) / len(self.latency_samples), 1)
