"""Intelligent multi-provider AI router with local/groq/openrouter/hybrid modes."""

from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel

from voxelriot.ai.cache import AIResponseCache
from voxelriot.ai.capabilities import evaluate_zero_cost
from voxelriot.ai.fallback import CandidateRoute, FallbackExecutor
from voxelriot.ai.model_registry import ModelRegistry
from voxelriot.ai.providers.base import (
    AIMessage,
    AIProvider,
    AIResponse,
    ModelInfo,
    ProviderError,
    ProviderHealth,
    ZeroCostViolationError,
)
from voxelriot.ai.providers.groq import GroqProvider
from voxelriot.ai.providers.ollama import OllamaProvider
from voxelriot.ai.providers.openai_compatible import OpenAICompatibleProvider
from voxelriot.ai.providers.openrouter import OPENROUTER_FREE_ROUTER_ID, OpenRouterProvider
from voxelriot.ai.rate_limiter import ProviderGuardState
from voxelriot.ai.secrets_store import SecretsStore
from voxelriot.ai.usage_tracker import AIUsageTracker
from voxelriot.core.config import AIProviderSettings, AppConfig
from voxelriot.database.repository import Repository
from voxelriot.utils.logging import get_logger

T = TypeVar("T", bound=BaseModel)


class AIRouter:
    """Routes AI calls across Ollama, Groq, OpenRouter, and custom OpenAI-compatible providers."""

    def __init__(
        self,
        cfg: AppConfig,
        secrets: SecretsStore,
        repo: Repository | None = None,
        providers: dict[str, AIProvider] | None = None,
    ) -> None:
        self.cfg = cfg
        self.secrets = secrets
        self.repo = repo
        self.logger = get_logger("voxelriot.ai.router")

        self.providers: dict[str, AIProvider] = providers or self._init_default_providers()
        self.guards: dict[str, ProviderGuardState] = {}
        for name, prov in self.providers.items():
            pcfg = cfg.ai.providers.get(name, AIProviderSettings())
            self.guards[name] = ProviderGuardState(
                provider=name,
                max_concurrent=pcfg.max_concurrent_requests,
                failure_threshold=3,
                default_cooldown_seconds=pcfg.cooldown_seconds,
            )

        self.registry = ModelRegistry(cfg)
        cache_path = cfg.resolve_path(cfg.paths.data_dir) / "ai_cache.sqlite"
        self.cache = AIResponseCache(
            db_path=cache_path if cfg.ai.cache_enabled else None,
            ttl_seconds=cfg.ai.cache_ttl_seconds,
        )
        self.usage_tracker = AIUsageTracker(repo=repo)
        self.executor = FallbackExecutor(cfg=cfg, usage_tracker=self.usage_tracker, cache=self.cache)

    def _init_default_providers(self) -> dict[str, AIProvider]:
        ollama_cfg = self.cfg.ai.providers.get("ollama", AIProviderSettings())
        groq_cfg = self.cfg.ai.providers.get("groq", AIProviderSettings())
        or_cfg = self.cfg.ai.providers.get("openrouter", AIProviderSettings())
        custom_cfg = self.cfg.ai.providers.get("openai_compatible", AIProviderSettings())

        return {
            "ollama": OllamaProvider(
                base_url=ollama_cfg.base_url or self.cfg.ollama.host,
                timeout_seconds=ollama_cfg.timeout_seconds or self.cfg.ollama.timeout_seconds,
            ),
            "groq": GroqProvider(
                api_key_getter=lambda: self.secrets.get_key("groq"),
                base_url=groq_cfg.base_url or "https://api.groq.com/openai/v1",
                timeout_seconds=groq_cfg.timeout_seconds,
            ),
            "openrouter": OpenRouterProvider(
                api_key_getter=lambda: self.secrets.get_key("openrouter"),
                base_url=or_cfg.base_url or "https://openrouter.ai/api/v1",
                timeout_seconds=or_cfg.timeout_seconds,
            ),
            "openai_compatible": OpenAICompatibleProvider(
                base_url=custom_cfg.base_url or "http://127.0.0.1:1234/v1",
                api_key_getter=lambda: self.secrets.get_key("openai_compatible"),
                timeout_seconds=custom_cfg.timeout_seconds,
            ),
        }

    def sync_provider_configs(self) -> None:
        """Apply updated AppConfig URLs/timeouts/concurrency onto live provider instances."""
        for name, prov in self.providers.items():
            pcfg = self.cfg.ai.providers.get(name)
            if pcfg:
                if pcfg.base_url:
                    prov.base_url = pcfg.base_url.rstrip("/")
                if hasattr(prov, "timeout_seconds"):
                    setattr(prov, "timeout_seconds", pcfg.timeout_seconds)

    def _ordered_providers_for_agent(
        self,
        agent_name: str,
        explicit_provider: str | None = None,
    ) -> list[str]:
        mode = (self.cfg.ai.mode or "hybrid").lower()
        agent_cfg = self.cfg.ai.agents.get(agent_name)
        preferred = explicit_provider or (agent_cfg.provider if agent_cfg else "auto")

        if mode == "local":
            return ["ollama"]
        if mode == "groq":
            order = ["groq", "openrouter", "ollama"]
        elif mode == "openrouter":
            order = ["openrouter", "ollama"]
        else:
            order = list(self.cfg.ai.fallback_order or ["groq", "openrouter", "ollama"])
            if "ollama" not in order:
                order.append("ollama")

        if preferred and preferred != "auto" and preferred in self.providers:
            order = [preferred] + [p for p in order if p != preferred]
        elif agent_cfg and agent_cfg.require_vision:
            # Prefer OpenRouter / Ollama / Groq when vision is needed
            vision_pref = [p for p in ("openrouter", "ollama", "groq", "openai_compatible") if p in order]
            order = vision_pref + [p for p in order if p not in vision_pref]

        return [p for p in order if p in self.providers]

    def _select_model_for_provider(
        self,
        provider: AIProvider,
        agent_name: str,
        explicit_model: str | None = None,
        require_vision: bool = False,
        require_structured: bool = False,
    ) -> tuple[str, ModelInfo | None] | None:
        prov_name = provider.name
        pcfg = self.cfg.ai.providers.get(prov_name, AIProviderSettings())
        agent_cfg = self.cfg.ai.agents.get(agent_name)

        requested_model = explicit_model
        if not requested_model and agent_cfg and agent_cfg.model:
            if agent_cfg.provider in ("auto", prov_name, ""):
                requested_model = agent_cfg.model
        if not requested_model:
            requested_model = pcfg.default_model or (
                self.cfg.ollama.model if prov_name == "ollama" else ""
            )

        discovered = self.registry.get_models(provider)

        # If OpenRouter explicitly targets free router, guarantee virtual ModelInfo
        if prov_name == "openrouter" and requested_model == OPENROUTER_FREE_ROUTER_ID:
            info = next((m for m in discovered if m.id == OPENROUTER_FREE_ROUTER_ID), None)
            if info is None:
                info = ModelInfo(
                    id=OPENROUTER_FREE_ROUTER_ID,
                    provider="openrouter",
                    display_name="OpenRouter Free Router",
                    context_length=32768,
                    supports_structured_output=True,
                    supports_json_object=True,
                    supports_vision=True,
                    is_free=True,
                    pricing_known=True,
                    zero_cost_eligible=True,
                    zero_cost_reason="openrouter_free_router",
                )
            return OPENROUTER_FREE_ROUTER_ID, info

        if requested_model:
            exact = next((m for m in discovered if m.id == requested_model), None)
            if exact is not None:
                if require_vision and not exact.supports_vision:
                    pass
                else:
                    return exact.id, exact
            elif prov_name == "openrouter" and (self.cfg.ai.zero_cost_mode and not self.cfg.ai.allow_paid_models):
                # Never trust an un-discovered OpenRouter model in zero-cost mode!
                pass
            elif not require_vision:
                synthetic = ModelInfo(
                    id=requested_model,
                    provider=prov_name,
                    display_name=requested_model,
                    supports_structured_output=True,
                    supports_json_object=True,
                    is_free=(prov_name == "ollama"),
                    pricing_known=(prov_name == "ollama"),
                )
                return requested_model, synthetic

        # Dynamic capability selection among discovered models
        pool = list(discovered)
        if self.cfg.ai.zero_cost_mode and not self.cfg.ai.allow_paid_models:
            pool = [
                m
                for m in pool
                if evaluate_zero_cost(prov_name, m, pcfg, self.cfg)[0]
            ]
        if require_vision:
            pool = [m for m in pool if m.supports_vision]
        if require_structured:
            struct_pool = [m for m in pool if m.supports_structured_output or m.supports_json_object]
            if struct_pool:
                pool = struct_pool

        if not pool:
            return None

        # Prefer larger context & structured support
        pool.sort(
            key=lambda m: (
                int(m.supports_structured_output),
                int(m.id == OPENROUTER_FREE_ROUTER_ID),
                m.context_length,
            ),
            reverse=True,
        )
        best = pool[0]
        return best.id, best

    def resolve_candidates(
        self,
        agent_name: str,
        explicit_provider: str | None = None,
        explicit_model: str | None = None,
        require_vision: bool = False,
        require_structured: bool = False,
    ) -> list[CandidateRoute]:
        self.sync_provider_configs()
        agent_cfg = self.cfg.ai.agents.get(agent_name)
        need_vision = require_vision or bool(agent_cfg and agent_cfg.require_vision)
        need_struct = require_structured or bool(agent_cfg and agent_cfg.require_structured_output)

        # If caller pins an exact non-free model explicitly under zero-cost mode, fail fast clearly
        if explicit_provider and explicit_model and explicit_provider in self.providers:
            prov = self.providers[explicit_provider]
            pcfg = self.cfg.ai.providers.get(explicit_provider, AIProviderSettings())
            if prov.is_configured():
                found = next(
                    (m for m in self.registry.get_models(prov) if m.id == explicit_model), None
                )
                eligible, reason = evaluate_zero_cost(explicit_provider, found, pcfg, self.cfg)
                if not eligible:
                    raise ZeroCostViolationError(reason, provider=explicit_provider)

        routes: list[CandidateRoute] = []
        for prov_name in self._ordered_providers_for_agent(agent_name, explicit_provider):
            prov = self.providers[prov_name]
            pcfg = self.cfg.ai.providers.get(prov_name, AIProviderSettings())
            if not pcfg.enabled or not prov.is_configured():
                continue
            selected = self._select_model_for_provider(
                prov,
                agent_name=agent_name,
                explicit_model=explicit_model if explicit_provider in (None, prov_name) else None,
                require_vision=need_vision,
                require_structured=need_struct,
            )
            if selected is None:
                continue
            model_id, model_info = selected
            eligible, _ = evaluate_zero_cost(prov_name, model_info, pcfg, self.cfg)
            if not eligible:
                continue
            routes.append(
                CandidateRoute(
                    provider=prov,
                    model_id=model_id,
                    model_info=model_info,
                    guard=self.guards[prov_name],
                )
            )
        return routes

    def generate_text(
        self,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        max_tokens: int = 2048,
        images_base64: list[str] | None = None,
        explicit_provider: str | None = None,
        explicit_model: str | None = None,
        episode_id: str | None = None,
    ) -> AIResponse:
        agent_cfg = self.cfg.ai.agents.get(agent_name)
        temp = (
            temperature
            if temperature is not None
            else (agent_cfg.temperature if agent_cfg and agent_cfg.temperature is not None else self.cfg.ollama.temperature)
        )
        candidates = self.resolve_candidates(
            agent_name=agent_name,
            explicit_provider=explicit_provider,
            explicit_model=explicit_model,
            require_vision=bool(images_base64),
        )
        messages = [
            AIMessage(role="system", content=system_prompt),
            AIMessage(role="user", content=user_prompt, image_base64_list=images_base64 or []),
        ]
        return self.executor.execute_text(
            candidates=candidates,
            messages=messages,
            temperature=temp,
            max_tokens=max_tokens,
            agent_name=agent_name,
            require_vision=bool(images_base64),
            episode_id=episode_id,
        )

    def generate_structured(
        self,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float | None = None,
        max_tokens: int = 2400,
        images_base64: list[str] | None = None,
        explicit_provider: str | None = None,
        explicit_model: str | None = None,
        episode_id: str | None = None,
    ) -> tuple[T, AIResponse]:
        agent_cfg = self.cfg.ai.agents.get(agent_name)
        temp = (
            temperature
            if temperature is not None
            else (agent_cfg.temperature if agent_cfg and agent_cfg.temperature is not None else self.cfg.ollama.temperature)
        )
        candidates = self.resolve_candidates(
            agent_name=agent_name,
            explicit_provider=explicit_provider,
            explicit_model=explicit_model,
            require_vision=bool(images_base64),
            require_structured=True,
        )
        return self.executor.execute_structured(
            candidates=candidates,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema_cls=schema_cls,
            temperature=temp,
            max_tokens=max_tokens,
            agent_name=agent_name,
            images_base64=images_base64,
            episode_id=episode_id,
        )

    def has_vision_provider(self) -> bool:
        """Return True if any enabled, zero-cost-compliant provider exposes a vision model."""
        return len(self.resolve_candidates("visual_inspector", require_vision=True)) > 0

    def test_provider(self, provider_name: str) -> dict[str, Any]:
        self.sync_provider_configs()
        prov = self.providers.get(provider_name)
        if prov is None:
            return {"ok": False, "provider": provider_name, "error": "Unknown provider"}
        if not prov.is_configured():
            return {"ok": False, "provider": provider_name, "error": "Missing API key or URL"}
        try:
            models = self.registry.refresh(prov)
            self.guards[provider_name].reset_circuit()
            return {
                "ok": True,
                "provider": provider_name,
                "models_count": len(models),
                "zero_cost_models_count": sum(1 for m in models if m.zero_cost_eligible),
                "sample_models": [m.id for m in models[:8]],
            }
        except Exception as exc:
            return {"ok": False, "provider": provider_name, "error": str(exc)}

    def provider_health_list(self, refresh_models: bool = False) -> list[ProviderHealth]:
        self.sync_provider_configs()
        out: list[ProviderHealth] = []
        for name, prov in self.providers.items():
            pcfg = self.cfg.ai.providers.get(name, AIProviderSettings())
            guard = self.guards[name]
            configured = prov.is_configured()
            models = (
                self.registry.get_models(prov, force_refresh=refresh_models)
                if configured and pcfg.enabled
                else []
            )
            avail, avail_reason = guard.is_available()

            if not pcfg.enabled:
                status = "disabled"
                healthy = False
                msg = "Disabled by configuration"
            elif not configured:
                status = "unconfigured"
                healthy = False
                msg = "API key not configured"
            elif not avail:
                status = "cooldown"
                healthy = False
                msg = avail_reason
            elif guard.error_count > 0 and guard.consecutive_failures > 0:
                status = "degraded"
                healthy = True
                msg = self.registry.last_error(name) or "Experiencing intermittent errors"
            elif self.registry.last_error(name):
                status = "degraded"
                healthy = False
                msg = self.registry.last_error(name) or "Connection check failed"
            else:
                status = "healthy"
                healthy = True
                msg = f"{len(models)} models discovered"

            out.append(
                ProviderHealth(
                    provider=name,
                    enabled=pcfg.enabled,
                    configured=configured,
                    healthy=healthy,
                    status=status,
                    message=msg,
                    avg_latency_ms=guard.avg_latency_ms,
                    success_count=guard.success_count,
                    error_count=guard.error_count,
                    recent_errors=list(guard.recent_errors),
                    cooldown_until=guard.cooldown_until,
                    circuit_open=guard.circuit_open,
                    available_models_count=len(models),
                    rate_limit=guard.last_rate_limit,
                )
            )
        return out


def build_ai_router(cfg: AppConfig, repo: Repository | None = None) -> AIRouter:
    """Instantiate AIRouter wired to VoxelRiot config, SecretsStore, and SQLite Repository."""
    secrets = SecretsStore(
        fallback_path=cfg.resolve_path("config/secrets/ai_secrets.json")
    )
    return AIRouter(cfg=cfg, secrets=secrets, repo=repo)
