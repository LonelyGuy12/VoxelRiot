"""Deterministic TTL response cache for structured AI generation."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class AIResponseCache:
    """Lightweight local SQLite SHA-256 response cache avoiding redundant free-tier requests."""

    def __init__(self, db_path: Path | None = None, ttl_seconds: int = 3600, max_entries: int = 500) -> None:
        self.db_path = db_path
        self.ttl_seconds = max(0, ttl_seconds)
        self.max_entries = max(10, max_entries)
        self._lock = threading.Lock()
        self._memory: dict[str, tuple[float, str]] = {}
        if self.db_path:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_table()

    def _init_table(self) -> None:
        assert self.db_path is not None
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_cache (
                    cache_key TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def make_key(
        provider: str,
        model: str,
        messages: list[dict[str, Any]],
        schema_name: str,
        temperature: float,
    ) -> str:
        raw = json.dumps(
            {
                "provider": provider,
                "model": model,
                "messages": messages,
                "schema_name": schema_name,
                "temperature": round(temperature, 3),
            },
            sort_keys=True,
            ensure_ascii=True,
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        if self.ttl_seconds <= 0:
            return None
        now = time.time()
        with self._lock:
            if key in self._memory:
                ts, val = self._memory[key]
                if now - ts <= self.ttl_seconds:
                    return val
                self._memory.pop(key, None)

            if self.db_path:
                with sqlite3.connect(self.db_path) as conn:
                    row = conn.execute(
                        "SELECT content, created_at FROM ai_cache WHERE cache_key = ?", (key,)
                    ).fetchone()
                    if row:
                        content, created_at = row
                        if now - float(created_at) <= self.ttl_seconds:
                            self._memory[key] = (float(created_at), str(content))
                            return str(content)
                        conn.execute("DELETE FROM ai_cache WHERE cache_key = ?", (key,))
                        conn.commit()
        return None

    def set(self, key: str, provider: str, model: str, content: str) -> None:
        if self.ttl_seconds <= 0 or not content:
            return
        now = time.time()
        with self._lock:
            if len(self._memory) >= self.max_entries:
                oldest = next(iter(self._memory))
                self._memory.pop(oldest, None)
            self._memory[key] = (now, content)
            if self.db_path:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO ai_cache (cache_key, provider, model, content, created_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (key, provider, model, content, now),
                    )
                    conn.execute(
                        """
                        DELETE FROM ai_cache WHERE cache_key IN (
                            SELECT cache_key FROM ai_cache ORDER BY created_at DESC LIMIT -1 OFFSET ?
                        )
                        """,
                        (self.max_entries,),
                    )
                    conn.commit()

    def clear(self) -> None:
        with self._lock:
            self._memory.clear()
            if self.db_path and self.db_path.exists():
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("DELETE FROM ai_cache")
                    conn.commit()
