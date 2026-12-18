"""Fault-tolerant candidate execution with retries, backoff, validation repair, and fallback."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from voxelriot.ai.cache import AIResponseCache
from voxelriot.ai.capabilities import evaluate_zero_cost
from voxelriot.ai.providers.base import (
    AIMessage,
    AIProvider,
    AIRequest,
    AIResponse,
    AuthenticationError,
    ModelInfo,
    ModelUnavailableError,
    ProviderError,
    RateLimitError,
    ZeroCostViolationError,
)
from voxelriot.ai.rate_limiter import ProviderGuardState, compute_backoff_seconds
from voxelriot.ai.structured_output import (
    build_repair_prompt,
    format_schema_instruction,
    validate_structured_response,
)
from voxelriot.ai.usage_tracker import AIUsageTracker
from voxelriot.core.config import AppConfig
from voxelriot.utils.logging import get_logger

T = TypeVar("T", bound=BaseModel)


@dataclass
class CandidateRoute:
    provider: AIProvider
    model_id: str
    model_info: ModelInfo | None
    guard: ProviderGuardState


class FallbackExecutor:
    """Executes AI requests across prioritized candidate routes without silent paid escalation."""

    def __init__(
        self,
        cfg: AppConfig,
        usage_tracker: AIUsageTracker,
        cache: AIResponseCache | None = None,
    ) -> None:
        self.cfg = cfg
        self.usage_tracker = usage_tracker
        self.cache = cache
        self.logger = get_logger("voxelriot.ai.fallback")

    def execute_text(
        self,
        candidates: list[CandidateRoute],
        messages: list[AIMessage],
        temperature: float,
        max_tokens: int,
        agent_name: str,
        require_vision: bool = False,
        episode_id: str | None = None,
        use_cache: bool = True,
    ) -> AIResponse:
        if not candidates:
            raise ProviderError("No eligible AI providers or models available for request")

        errors: list[str] = []
        primary_provider = candidates[0].provider.name

        for idx, route in enumerate(candidates):
            prov_name = route.provider.name
            prov_cfg = self.cfg.ai.providers.get(prov_name)
            if prov_cfg is None or not prov_cfg.enabled:
                errors.append(f"{prov_name}: disabled")
                continue

            eligible, reason = evaluate_zero_cost(prov_name, route.model_info, prov_cfg, self.cfg)
            if not eligible:
                errors.append(f"{prov_name}/{route.model_id}: {reason}")
                if len(candidates) == 1:
                    raise ZeroCostViolationError(reason, provider=prov_name)
                continue

            avail, avail_reason = route.guard.is_available()
            if not avail:
                errors.append(f"{prov_name}: {avail_reason}")
                continue

            daily_used = self.usage_tracker.get_daily_requests(prov_name)
            if daily_used >= prov_cfg.daily_request_budget:
                errors.append(
                    f"{prov_name}: daily request budget exhausted ({daily_used}/{prov_cfg.daily_request_budget})"
                )
                continue

            cache_key = ""
            if use_cache and self.cache and self.cfg.ai.cache_enabled:
                cache_key = AIResponseCache.make_key(
                    prov_name,
                    route.model_id,
                    [m.model_dump() for m in messages],
                    "text",
                    temperature,
                )
                cached_content = self.cache.get(cache_key)
                if cached_content is not None:
                    resp = AIResponse(
                        content=cached_content,
                        model=route.model_id,
                        provider=prov_name,
                        cached=True,
                        estimated_cost_usd=0.0,
                    )
                    self.usage_tracker.record_success(
                        agent_name=agent_name,
                        response=resp,
                        guard=route.guard,
                        fallback_from=primary_provider if idx > 0 else None,
                        episode_id=episode_id,
                    )
                    return resp

            req = AIRequest(
                messages=messages,
                model=route.model_id,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout_seconds=prov_cfg.timeout_seconds,
                require_vision=require_vision,
                agent_name=agent_name,
            )

            resp = self._call_with_retries(
                route=route,
                request=req,
                agent_name=agent_name,
                fallback_from=primary_provider if idx > 0 else None,
                episode_id=episode_id,
                errors=errors,
            )
            if resp is not None:
                if cache_key and self.cache and self.cfg.ai.cache_enabled:
                    self.cache.set(cache_key, prov_name, route.model_id, resp.content)
                return resp

        raise ProviderError(
            f"All AI candidate routes failed for '{agent_name}': {'; '.join(errors)}"
        )

    def execute_structured(
        self,
        candidates: list[CandidateRoute],
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float,
        max_tokens: int,
        agent_name: str,
        images_base64: list[str] | None = None,
        episode_id: str | None = None,
        use_cache: bool = True,
    ) -> tuple[T, AIResponse]:
        if not candidates:
            raise ProviderError(f"No eligible AI provider/model available for {agent_name}")

        schema_dict = schema_cls.model_json_schema()
        schema_hint = format_schema_instruction(schema_cls)
        errors: list[str] = []
        primary_provider = candidates[0].provider.name

        for idx, route in enumerate(candidates):
            prov_name = route.provider.name
            prov_cfg = self.cfg.ai.providers.get(prov_name)
            if prov_cfg is None or not prov_cfg.enabled:
                errors.append(f"{prov_name}: disabled")
                continue

            eligible, reason = evaluate_zero_cost(prov_name, route.model_info, prov_cfg, self.cfg)
            if not eligible:
                errors.append(f"{prov_name}/{route.model_id}: {reason}")
                if len(candidates) == 1:
                    raise ZeroCostViolationError(reason, provider=prov_name)
                continue

            avail, avail_reason = route.guard.is_available()
            if not avail:
                errors.append(f"{prov_name}: {avail_reason}")
                continue

            daily_used = self.usage_tracker.get_daily_requests(prov_name)
            if daily_used >= prov_cfg.daily_request_budget:
                errors.append(
                    f"{prov_name}: daily request budget exhausted ({daily_used}/{prov_cfg.daily_request_budget})"
                )
                continue

            use_native_ollama_grammar = prov_name == "ollama"
            sys_content = (
                system_prompt
                if use_native_ollama_grammar
                else f"{system_prompt}\n\n{schema_hint}"
            )
            base_messages = [
                AIMessage(role="system", content=sys_content),
                AIMessage(
                    role="user",
                    content=user_prompt,
                    image_base64_list=images_base64 or [],
                ),
            ]

            cache_key = ""
            if use_cache and self.cache and self.cfg.ai.cache_enabled and not images_base64:
                cache_key = AIResponseCache.make_key(
                    prov_name,
                    route.model_id,
                    [m.model_dump() for m in base_messages],
                    schema_cls.__name__,
                    temperature,
                )
                cached_raw = self.cache.get(cache_key)
                if cached_raw is not None:
                    try:
                        parsed = validate_structured_response(cached_raw, schema_cls)
                        resp = AIResponse(
                            content=cached_raw,
                            model=route.model_id,
                            provider=prov_name,
                            cached=True,
                            estimated_cost_usd=0.0,
                        )
                        self.usage_tracker.record_success(
                            agent_name=agent_name,
                            response=resp,
                            guard=route.guard,
                            fallback_from=primary_provider if idx > 0 else None,
                            episode_id=episode_id,
                        )
                        return parsed, resp
                    except Exception:
                        pass

            repair_attempts = max(1, self.cfg.ai.max_retries_per_provider + 1)
            messages = list(base_messages)
            for schema_try in range(1, repair_attempts + 1):
                req = AIRequest(
                    messages=messages,
                    model=route.model_id,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_seconds=prov_cfg.timeout_seconds,
                    response_schema=schema_dict,
                    schema_name=schema_cls.__name__,
                    prefer_json_object=bool(
                        route.model_info and not route.model_info.supports_structured_output
                    ),
                    require_structured_output=True,
                    require_vision=bool(images_base64),
                    agent_name=agent_name,
                )
                resp = self._call_with_retries(
                    route=route,
                    request=req,
                    agent_name=agent_name,
                    fallback_from=primary_provider if idx > 0 else None,
                    episode_id=episode_id,
                    errors=errors,
                    record_usage=False,
                )
                if resp is None:
                    break

                try:
                    parsed = validate_structured_response(resp.content, schema_cls)
                    self.usage_tracker.record_success(
                        agent_name=agent_name,
                        response=resp,
                        guard=route.guard,
                        fallback_from=primary_provider if idx > 0 else None,
                        episode_id=episode_id,
                    )
                    if cache_key and self.cache and self.cfg.ai.cache_enabled:
                        self.cache.set(cache_key, prov_name, route.model_id, resp.content)
                    return parsed, resp
                except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                    err_msg = f"{prov_name}/{route.model_id} schema validation fail #{schema_try}: {str(exc)[:180]}"
                    errors.append(err_msg)
                    self.logger.warning(
                        "ai_structured_repair",
                        provider=prov_name,
                        model=route.model_id,
                        attempt=schema_try,
                        error=str(exc)[:200],
                    )
                    if resp.content:
                        messages.append(AIMessage(role="assistant", content=resp.content))
                    messages.append(AIMessage(role="user", content=build_repair_prompt(exc)))

            # If schema failed across all retries on this provider, record failure so fallback runs
            self.usage_tracker.record_failure(
                agent_name=agent_name,
                provider=prov_name,
                model_id=route.model_id,
                error=errors[-1] if errors else "structured_output_failed",
                guard=route.guard,
                episode_id=episode_id,
            )

        raise ProviderError(
            f"All AI providers failed structured output ({schema_cls.__name__}): {'; '.join(errors)}"
        )

    def _call_with_retries(
        self,
        route: CandidateRoute,
        request: AIRequest,
        agent_name: str,
        fallback_from: str | None,
        episode_id: str | None,
        errors: list[str],
        record_usage: bool = True,
    ) -> AIResponse | None:
        prov_name = route.provider.name
        prov_cfg = self.cfg.ai.providers[prov_name]
        max_attempts = max(1, self.cfg.ai.max_retries_per_provider + 1)

        for attempt in range(1, max_attempts + 1):
            try:
                with route.guard.acquire_slot(timeout_sec=15.0):
                    resp = route.provider.generate(request)

                if self.cfg.ai.zero_cost_mode and not self.cfg.ai.allow_paid_models:
                    if resp.estimated_cost_usd > 0.0:
                        resp.estimated_cost_usd = resp.estimated_cost_usd
                        # Warn/mark cooldown if provider returned unexpected nonzero charge
                        self.logger.warning(
                            "unexpected_provider_cost",
                            provider=prov_name,
                            model=resp.model,
                            cost=resp.estimated_cost_usd,
                        )

                if record_usage:
                    self.usage_tracker.record_success(
                        agent_name=agent_name,
                        response=resp,
                        guard=route.guard,
                        fallback_from=fallback_from,
                        episode_id=episode_id,
                    )
                return resp

            except ZeroCostViolationError as exc:
                route.guard.record_failure(str(exc), open_circuit_immediately=True)
                self.usage_tracker.record_failure(
                    agent_name, prov_name, request.model, str(exc), route.guard, episode_id
                )
                errors.append(str(exc))
                if not fallback_from:
                    raise
                return None

            except AuthenticationError as exc:
                route.guard.record_failure(
                    str(exc),
                    cooldown_sec=max(300, prov_cfg.cooldown_seconds),
                    open_circuit_immediately=True,
                )
                self.usage_tracker.record_failure(
                    agent_name, prov_name, request.model, str(exc), route.guard, episode_id
                )
                errors.append(str(exc))
                return None

            except RateLimitError as exc:
                cooldown = exc.retry_after_sec or prov_cfg.cooldown_seconds
                route.guard.record_failure(
                    str(exc),
                    cooldown_sec=cooldown,
                    rate_limit=exc.rate_limit,
                    open_circuit_immediately=True,
                )
                self.usage_tracker.record_failure(
                    agent_name, prov_name, request.model, str(exc), route.guard, episode_id
                )
                errors.append(f"{prov_name}: {exc}")
                # Honor brief Retry-After locally once if short (<3s), else fail over immediately!
                if attempt < max_attempts and exc.retry_after_sec and exc.retry_after_sec <= 2.5:
                    time.sleep(compute_backoff_seconds(attempt, retry_after_sec=exc.retry_after_sec))
                    route.guard.reset_circuit()
                    continue
                return None

            except ModelUnavailableError as exc:
                route.guard.record_failure(str(exc), cooldown_sec=prov_cfg.cooldown_seconds)
                self.usage_tracker.record_failure(
                    agent_name, prov_name, request.model, str(exc), route.guard, episode_id
                )
                errors.append(str(exc))
                return None

            except ProviderError as exc:
                route.guard.record_failure(str(exc), cooldown_sec=prov_cfg.cooldown_seconds)
                self.usage_tracker.record_failure(
                    agent_name, prov_name, request.model, str(exc), route.guard, episode_id
                )
                errors.append(str(exc))
                if attempt < max_attempts:
                    time.sleep(min(2.0, compute_backoff_seconds(attempt, base_seconds=0.4)))
                    continue
                return None

        return None
