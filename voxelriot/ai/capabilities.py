"""Model capability detection and strict zero-cost compliance verification."""

from __future__ import annotations

from urllib.parse import urlparse

from voxelriot.ai.providers.base import ModelInfo
from voxelriot.core.config import AIProviderSettings, AppConfig

VISION_HINTS = (
    "vision",
    "-vl",
    "llava",
    "bakllava",
    "moondream",
    "llama-4",
    "pixtral",
    "gemini",
    "gpt-4o",
)


def is_local_endpoint(base_url: str) -> bool:
    """Return True when endpoint points strictly to localhost or loopback."""
    parsed = urlparse(base_url or "")
    host = (parsed.hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1", "0.0.0.0"}


def infer_vision_support(model_id: str, input_modalities: list[str] | None = None) -> bool:
    if input_modalities and any("image" in str(m).lower() for m in input_modalities):
        return True
    low = model_id.lower()
    return any(hint in low for hint in VISION_HINTS)


def evaluate_zero_cost(
    provider_name: str,
    model_info: ModelInfo | None,
    provider_cfg: AIProviderSettings,
    cfg: AppConfig,
) -> tuple[bool, str]:
    """Validate whether a model/provider invocation respects zero-cost guarantees."""
    zero_cost = cfg.ai.zero_cost_mode and not cfg.ai.allow_paid_models
    if not zero_cost:
        return True, "paid_models_explicitly_allowed"

    if provider_name == "ollama":
        if model_info and model_info.id.endswith("-cloud"):
            return False, "Ollama cloud models are disabled in zero-cost mode"
        if not is_local_endpoint(provider_cfg.base_url):
            return False, "Remote Ollama hosts require explicit paid confirmation"
        return True, "local_ollama_zero_cost"

    if provider_name == "openrouter":
        if model_info is None:
            return False, "Unknown OpenRouter model pricing cannot be verified in zero-cost mode"
        if model_info.id == "openrouter/free":
            return True, "openrouter_free_router"
        if not model_info.pricing_known:
            return False, "OpenRouter model lacks verified pricing metadata"
        if model_info.is_free:
            return True, "openrouter_verified_zero_cost"
        return False, (
            f"OpenRouter model '{model_info.id}' has non-zero pricing "
            f"(prompt={model_info.prompt_cost_per_token}, completion={model_info.completion_cost_per_token})"
        )

    if provider_name == "groq":
        if not provider_cfg.free_tier_confirmed:
            return False, (
                "Groq pricing depends on account plan; confirm free-tier non-billing status "
                "(free_tier_confirmed=true) in AI Control Center before routing"
            )
        if model_info and model_info.pricing_known and not model_info.is_free:
            return False, f"Groq model '{model_info.id}' is marked paid"
        return True, "groq_free_tier_confirmed"

    if provider_name == "openai_compatible":
        if is_local_endpoint(provider_cfg.base_url):
            return True, "local_openai_compatible_zero_cost"
        if provider_cfg.free_tier_confirmed and model_info and model_info.is_free:
            return True, "custom_endpoint_verified_free"
        return False, "Remote custom endpoint pricing unverified in zero-cost mode"

    return False, f"Unknown provider '{provider_name}' blocked in zero-cost mode"


def annotate_model_compliance(
    models: list[ModelInfo],
    provider_name: str,
    provider_cfg: AIProviderSettings,
    cfg: AppConfig,
) -> list[ModelInfo]:
    """Attach zero-cost eligibility status and reason onto discovered ModelInfo items."""
    annotated: list[ModelInfo] = []
    for item in models:
        eligible, reason = evaluate_zero_cost(provider_name, item, provider_cfg, cfg)
        annotated.append(
            item.model_copy(
                update={
                    "zero_cost_eligible": eligible,
                    "zero_cost_reason": reason,
                }
            )
        )
    return annotated
