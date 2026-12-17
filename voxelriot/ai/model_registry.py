"""Dynamic model registry caching capabilities and zero-cost eligibility per provider."""

from __future__ import annotations

import threading
import time

from voxelriot.ai.capabilities import annotate_model_compliance
from voxelriot.ai.providers.base import AIProvider, ModelInfo
from voxelriot.core.config import AppConfig


class ModelRegistry:
    """Maintains discovered ModelInfo catalogs per provider with TTL caching."""

    def __init__(self, cfg: AppConfig, ttl_seconds: int = 300) -> None:
        self.cfg = cfg
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._models: dict[str, list[ModelInfo]] = {}
        self._fetched_at: dict[str, float] = {}
        self._errors: dict[str, str] = {}

    def refresh(self, provider: AIProvider) -> list[ModelInfo]:
        """Query live models from provider and annotate zero-cost status."""
        prov_cfg = self.cfg.ai.providers.get(provider.name)
        try:
            raw_models = provider.discover_models()
            annotated = (
                annotate_model_compliance(raw_models, provider.name, prov_cfg, self.cfg)
                if prov_cfg
                else raw_models
            )
            with self._lock:
                self._models[provider.name] = annotated
                self._fetched_at[provider.name] = time.monotonic()
                self._errors.pop(provider.name, None)
            return annotated
        except Exception as exc:
            with self._lock:
                self._errors[provider.name] = str(exc)
            raise

    def get_models(self, provider: AIProvider, force_refresh: bool = False) -> list[ModelInfo]:
        now = time.monotonic()
        with self._lock:
            cached = self._models.get(provider.name)
            ts = self._fetched_at.get(provider.name, 0.0)
            if not force_refresh and cached is not None and (now - ts) < self.ttl_seconds:
                return list(cached)
        try:
            return self.refresh(provider)
        except Exception:
            with self._lock:
                return list(self._models.get(provider.name, []))

    def cached_models(self, provider_name: str) -> list[ModelInfo]:
        with self._lock:
            return list(self._models.get(provider_name, []))

    def find_model(self, provider: AIProvider, model_id: str) -> ModelInfo | None:
        for item in self.get_models(provider):
            if item.id == model_id:
                return item
        return None

    def last_error(self, provider_name: str) -> str | None:
        with self._lock:
            return self._errors.get(provider_name)
