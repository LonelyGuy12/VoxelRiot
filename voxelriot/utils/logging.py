"""Structured logging with secret redaction and live subscriber streaming."""

from __future__ import annotations

import logging
import re
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import structlog

# Patterns for sensitive tokens/credentials that must never appear in logs or WS streams.
_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"), "[REDACTED_API_KEY]"),
    (re.compile(r"(ya29\.[0-9A-Za-z\-_]+)"), "[REDACTED_OAUTH_TOKEN]"),
    (re.compile(r"(Bearer\s+[0-9A-Za-z\-_\.]+)", re.IGNORECASE), "Bearer [REDACTED]"),
    (
        re.compile(
            r'("(?:access_token|refresh_token|client_secret|api_key|token|password|secret)"\s*:\s*")([^"]+)(")',
            re.IGNORECASE,
        ),
        r"\1[REDACTED]\3",
    ),
    (
        re.compile(
            r"((?:access_token|refresh_token|client_secret|api_key|password)=)([^\s&]+)",
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
]

_SENSITIVE_KEYS = {
    "access_token",
    "refresh_token",
    "client_secret",
    "api_key",
    "youtube_api_key",
    "password",
    "secret",
    "authorization",
    "credentials",
}

_LOG_BUFFER: deque[dict[str, Any]] = deque(maxlen=500)
_LOG_LISTENERS: list[Callable[[dict[str, Any]], None]] = []
_CONFIGURED = False


def redact_text(value: str) -> str:
    """Redact known credential/token shapes from arbitrary text."""
    result = value
    for pattern, replacement in _SECRET_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def redact_mapping(data: Any) -> Any:
    """Recursively redact sensitive keys and string values."""
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            if str(k).lower() in _SENSITIVE_KEYS:
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_mapping(v)
        return sanitized
    if isinstance(data, list):
        return [redact_mapping(item) for item in data]
    if isinstance(data, str):
        return redact_text(data)
    return data


def _redact_processor(_: Any, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    return redact_mapping(event_dict)


def _broadcast_processor(_: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    entry = {
        "timestamp": event_dict.get("timestamp")
        or datetime.now(timezone.utc).isoformat(),
        "level": event_dict.get("level", method_name).upper(),
        "logger": event_dict.get("logger", "voxelriot"),
        "event": str(event_dict.get("event", "")),
        "extra": {
            k: v
            for k, v in event_dict.items()
            if k not in {"timestamp", "level", "logger", "event"}
        },
    }
    _LOG_BUFFER.append(entry)
    for listener in list(_LOG_LISTENERS):
        try:
            listener(entry)
        except Exception:
            # Never break application execution because a WS listener disconnected.
            pass
    return event_dict


def register_log_listener(callback: Callable[[dict[str, Any]], None]) -> None:
    """Register a callback invoked on every structured log event."""
    if callback not in _LOG_LISTENERS:
        _LOG_LISTENERS.append(callback)


def unregister_log_listener(callback: Callable[[dict[str, Any]], None]) -> None:
    """Remove a previously registered log listener."""
    if callback in _LOG_LISTENERS:
        _LOG_LISTENERS.remove(callback)


def get_recent_logs(limit: int = 100) -> list[dict[str, Any]]:
    """Return the most recent in-memory redacted log events."""
    if limit <= 0:
        return []
    return list(_LOG_BUFFER)[-limit:]


def configure_logging(log_dir: Path | None = None, level: str = "INFO") -> None:
    """Configure structlog and stdlib logging with file + redacted streaming."""
    global _CONFIGURED
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "voxelriot.log", encoding="utf-8")
        handlers.append(file_handler)

    logging.basicConfig(
        format="%(message)s",
        level=numeric_level,
        handlers=handlers,
        force=True,
    )

    # Silence noisy third-party HTTP debug logs unless debugging explicitly.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact_processor,
            _broadcast_processor,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    _CONFIGURED = True


def get_logger(name: str = "voxelriot") -> structlog.stdlib.BoundLogger:
    """Return a configured structlog logger."""
    if not _CONFIGURED:
        configure_logging()
    return structlog.get_logger(name)
