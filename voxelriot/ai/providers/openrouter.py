"""OpenRouter AI provider adapter with dynamic free-model discovery and pricing verification."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from voxelriot.ai.capabilities import infer_vision_support
from voxelriot.ai.providers.base import ModelInfo, ProviderCapabilities
from voxelriot.ai.providers.openai_compatible import OpenAICompatibleProvider

OPENROUTER_FREE_ROUTER_ID = "openrouter/free"


def _parse_price(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


class OpenRouterProvider(OpenAICompatibleProvider):
    """OpenRouter adapter enforcing model pricing inspection and supporting `openrouter/free`."""

    name = "openrouter"

    def __init__(
        self,
        api_key_getter: Callable[[], str | None],
        base_url: str = "https://openrouter.ai/api/v1",
        timeout_seconds: int = 60,
        http_client: httpx.Client | None = None,
        app_referer: str = "https://github.com/LonelyGuy12/VoxelRiot",
        app_title: str = "VoxelRiot",
    ) -> None:
        super().__init__(
            base_url=base_url,
            api_key_getter=api_key_getter,
            timeout_seconds=timeout_seconds,
            http_client=http_client,
            provider_name="openrouter",
            require_api_key=True,
        )
        self.app_referer = app_referer
        self.app_title = app_title

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            structured_output=True,
            json_object=True,
            streaming=True,
            vision=True,
            model_discovery=True,
            dynamic_pricing=True,
        )

    def _headers(self) -> dict[str, str]:
        headers = super()._headers()
        headers["HTTP-Referer"] = self.app_referer
        headers["X-Title"] = self.app_title
        return headers

    def _parse_model_item(self, item: dict[str, Any], default_free: bool = False) -> ModelInfo:
        model_id = str(item.get("id", "")).strip()
        pricing = item.get("pricing") or {}
        prompt_cost = _parse_price(pricing.get("prompt")) if isinstance(pricing, dict) else None
        comp_cost = _parse_price(pricing.get("completion")) if isinstance(pricing, dict) else None
        req_cost = _parse_price(pricing.get("request")) if isinstance(pricing, dict) else 0.0
        img_cost = _parse_price(pricing.get("image")) if isinstance(pricing, dict) else 0.0

        pricing_known = prompt_cost is not None and comp_cost is not None
        is_free = model_id == OPENROUTER_FREE_ROUTER_ID or (
            pricing_known
            and prompt_cost == 0.0
            and comp_cost == 0.0
            and (req_cost or 0.0) == 0.0
            and (img_cost or 0.0) == 0.0
        )

        arch = item.get("architecture") or {}
        input_modalities = arch.get("input_modalities") if isinstance(arch, dict) else None
        supported_params = [str(p).lower() for p in (item.get("supported_parameters") or [])]

        supports_structured = (
            "structured_outputs" in supported_params
            or "response_format" in supported_params
            or model_id == OPENROUTER_FREE_ROUTER_ID
        )
        supports_json_obj = "response_format" in supported_params or supports_structured

        return ModelInfo(
            id=model_id,
            provider=self.name,
            display_name=str(item.get("name") or model_id),
            context_length=int(item.get("context_length") or 8192),
            supports_structured_output=supports_structured,
            supports_json_object=supports_json_obj,
            supports_vision=infer_vision_support(model_id, input_modalities=input_modalities),
            supports_streaming=True,
            is_free=is_free,
            pricing_known=pricing_known or model_id == OPENROUTER_FREE_ROUTER_ID,
            prompt_cost_per_token=prompt_cost or 0.0,
            completion_cost_per_token=comp_cost or 0.0,
            request_cost=req_cost or 0.0,
            image_cost=img_cost or 0.0,
            raw_metadata=item,
        )

    def discover_models(self) -> list[ModelInfo]:
        models = super().discover_models()
        ids = {m.id for m in models}
        if OPENROUTER_FREE_ROUTER_ID not in ids:
            models.insert(
                0,
                ModelInfo(
                    id=OPENROUTER_FREE_ROUTER_ID,
                    provider=self.name,
                    display_name="OpenRouter Free Models Router",
                    context_length=32768,
                    supports_structured_output=True,
                    supports_json_object=True,
                    supports_vision=True,
                    supports_streaming=True,
                    is_free=True,
                    pricing_known=True,
                ),
            )
        return models
