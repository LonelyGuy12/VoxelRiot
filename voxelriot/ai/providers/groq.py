"""Groq AI provider adapter (OpenAI-compatible REST API with Groq constraint guards)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from voxelriot.ai.capabilities import infer_vision_support
from voxelriot.ai.providers.base import AIRequest, ModelInfo, ProviderCapabilities
from voxelriot.ai.providers.openai_compatible import OpenAICompatibleProvider

# Groq models officially supporting strict json_schema (others use json_object fallback gracefully)
GROQ_JSON_SCHEMA_PREFIXES = (
    "openai/gpt-oss-",
    "meta-llama/llama-4-",
    "moonshotai/kimi-k2",
)


class GroqProvider(OpenAICompatibleProvider):
    """Groq adapter following official https://api.groq.com/openai/v1 compatibility notes."""

    name = "groq"

    def __init__(
        self,
        api_key_getter: Callable[[], str | None],
        base_url: str = "https://api.groq.com/openai/v1",
        timeout_seconds: int = 45,
        http_client: httpx.Client | None = None,
    ) -> None:
        super().__init__(
            base_url=base_url,
            api_key_getter=api_key_getter,
            timeout_seconds=timeout_seconds,
            http_client=http_client,
            provider_name="groq",
            require_api_key=True,
        )

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            structured_output=True,
            json_object=True,
            streaming=True,
            vision=True,
            model_discovery=True,
            dynamic_pricing=False,
        )

    def _parse_model_item(self, item: dict[str, Any], default_free: bool = False) -> ModelInfo:
        model_id = str(item.get("id", "")).strip()
        active = bool(item.get("active", True))
        low = model_id.lower()
        # Exclude non-chat models (whisper audio-only, tts, embeddings, safeguard if non-chat)
        is_audio_only = "whisper" in low or "orpheus" in low or "playai-tts" in low
        supports_schema = any(low.startswith(pref) for pref in GROQ_JSON_SCHEMA_PREFIXES)
        return ModelInfo(
            id=model_id,
            provider=self.name,
            display_name=model_id,
            context_length=int(item.get("context_window") or 8192),
            supports_structured_output=supports_schema,
            supports_json_object=not is_audio_only,
            supports_vision=infer_vision_support(model_id),
            supports_streaming=not is_audio_only,
            # Groq pricing depends on user's account tier; evaluated via capabilities.evaluate_zero_cost
            is_free=False,
            pricing_known=False,
            raw_metadata={**item, "active": active},
        )

    def discover_models(self) -> list[ModelInfo]:
        models = super().discover_models()
        return [
            m
            for m in models
            if m.supports_json_object and m.raw_metadata.get("active", True) is not False
        ]

    def _build_payload(
        self,
        request: AIRequest,
        stream: bool = False,
        force_json_object: bool = False,
    ) -> dict[str, Any]:
        # Force json_object unless the selected model explicitly supports json_schema
        supports_schema = any(request.model.lower().startswith(p) for p in GROQ_JSON_SCHEMA_PREFIXES)
        payload = super()._build_payload(
            request,
            stream=stream,
            force_json_object=force_json_object or not supports_schema,
        )
        # Ensure Groq unsupported fields are never forwarded (`n` defaults to 1; strip names if any)
        payload.pop("logprobs", None)
        payload.pop("logit_bias", None)
        payload.pop("top_logprobs", None)
        for msg in payload.get("messages", []):
            if isinstance(msg, dict):
                msg.pop("name", None)
        return payload
