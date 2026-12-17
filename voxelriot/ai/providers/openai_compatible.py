"""OpenAI-compatible provider adapter used directly for custom endpoints and subclassed by Groq/OpenRouter."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any, Iterator

import httpx

from voxelriot.ai.capabilities import infer_vision_support, is_local_endpoint
from voxelriot.ai.providers.base import (
    AIProvider,
    AIRequest,
    AIResponse,
    AuthenticationError,
    ModelInfo,
    ModelUnavailableError,
    ProviderCapabilities,
    ProviderError,
    RateLimitError,
    StructuredOutputError,
    ZeroCostViolationError,
)
from voxelriot.ai.rate_limiter import parse_rate_limit_headers
from voxelriot.ai.structured_output import (
    make_strict_openai_schema,
    simplify_schema_for_provider,
)


class OpenAICompatibleProvider(AIProvider):
    """Reusable OpenAI `/models` and `/chat/completions` HTTP adapter."""

    name = "openai_compatible"

    def __init__(
        self,
        base_url: str,
        api_key_getter: Callable[[], str | None],
        timeout_seconds: int = 60,
        http_client: httpx.Client | None = None,
        provider_name: str | None = None,
        require_api_key: bool | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key_getter = api_key_getter
        self.timeout_seconds = timeout_seconds
        self._injected_client = http_client
        if provider_name:
            self.name = provider_name
        if require_api_key is None:
            self.require_api_key = not is_local_endpoint(self.base_url)
        else:
            self.require_api_key = require_api_key

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            structured_output=True,
            json_object=True,
            streaming=True,
            vision=True,
            model_discovery=True,
            dynamic_pricing=False,
        )

    def _get_api_key(self) -> str:
        return (self._api_key_getter() or "").strip()

    def is_configured(self) -> bool:
        if not self.base_url:
            return False
        if self.require_api_key:
            return bool(self._get_api_key())
        return True

    def _client(self, timeout: float | None = None) -> httpx.Client:
        if self._injected_client is not None:
            return self._injected_client
        return httpx.Client(timeout=timeout or self.timeout_seconds)

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        key = self._get_api_key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def discover_models(self) -> list[ModelInfo]:
        if self.require_api_key and not self._get_api_key():
            raise AuthenticationError(
                f"API key not configured for provider '{self.name}'",
                provider=self.name,
                status_code=401,
            )
        close_after = self._injected_client is None
        client = self._client(timeout=min(20.0, float(self.timeout_seconds)))
        try:
            resp = client.get(f"{self.base_url}/models", headers=self._headers())
            self._raise_for_http_error(resp)
            data = resp.json().get("data", [])
            local = is_local_endpoint(self.base_url)
            return [self._parse_model_item(item, default_free=local) for item in data if item.get("id")]
        except ProviderError:
            raise
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"{self.name} model discovery failed: {exc}", provider=self.name
            ) from exc
        finally:
            if close_after:
                client.close()

    def _parse_model_item(self, item: dict[str, Any], default_free: bool = False) -> ModelInfo:
        model_id = str(item.get("id", "")).strip()
        ctx = int(item.get("context_length") or item.get("context_window") or 8192)
        return ModelInfo(
            id=model_id,
            provider=self.name,
            display_name=str(item.get("name") or model_id),
            context_length=ctx,
            supports_structured_output=True,
            supports_json_object=True,
            supports_vision=infer_vision_support(model_id),
            supports_streaming=True,
            is_free=default_free,
            pricing_known=default_free,
            raw_metadata=item,
        )

    def _format_messages(self, request: AIRequest) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in request.messages:
            if m.image_base64_list:
                parts: list[dict[str, Any]] = [{"type": "text", "text": m.content}]
                for b64 in m.image_base64_list:
                    url = b64 if b64.startswith("data:") else f"data:image/png;base64,{b64}"
                    parts.append({"type": "image_url", "image_url": {"url": url}})
                out.append({"role": m.role, "content": parts})
            else:
                out.append({"role": m.role, "content": m.content})
        return out

    def _build_payload(
        self,
        request: AIRequest,
        stream: bool = False,
        force_json_object: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": self._format_messages(request),
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": stream,
        }
        if request.response_schema and not force_json_object and not request.prefer_json_object:
            strict_schema = make_strict_openai_schema(
                simplify_schema_for_provider(request.response_schema, strip_title=False)
            )
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "strict": True,
                    "schema": strict_schema,
                },
            }
        elif request.response_schema or request.prefer_json_object:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _raise_for_http_error(self, resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        rate_limit = parse_rate_limit_headers(resp.headers)
        detail = ""
        try:
            err_body = resp.json()
            err = err_body.get("error", err_body)
            detail = str(err.get("message", resp.text)) if isinstance(err, dict) else str(err)
        except Exception:
            detail = resp.text[:400]

        if resp.status_code in (401, 403):
            raise AuthenticationError(
                f"{self.name} authentication error ({resp.status_code}): {detail}",
                provider=self.name,
                status_code=resp.status_code,
            )
        if resp.status_code == 402:
            raise ZeroCostViolationError(
                f"{self.name} payment required / insufficient zero-cost balance: {detail}",
                provider=self.name,
                status_code=402,
            )
        if resp.status_code == 429:
            retry_s = rate_limit.retry_after_sec if rate_limit else None
            raise RateLimitError(
                f"{self.name} rate limit (429): {detail}",
                provider=self.name,
                retry_after_sec=retry_s,
                rate_limit=rate_limit,
            )
        if resp.status_code == 404 or "model_not_found" in detail.lower() or "decommissioned" in detail.lower():
            raise ModelUnavailableError(
                f"{self.name} model unavailable ({resp.status_code}): {detail}",
                provider=self.name,
                status_code=resp.status_code,
            )
        if resp.status_code == 400 and ("response_format" in detail.lower() or "json_schema" in detail.lower()):
            raise StructuredOutputError(
                f"{self.name} structured format unsupported: {detail}",
                provider=self.name,
                status_code=400,
            )
        raise ProviderError(
            f"{self.name} HTTP {resp.status_code}: {detail}",
            provider=self.name,
            status_code=resp.status_code,
        )

    def _extract_cost_usd(self, data: dict[str, Any]) -> float:
        usage = data.get("usage", {}) or {}
        if "cost" in usage:
            try:
                return float(usage["cost"] or 0.0)
            except (TypeError, ValueError):
                return 0.0
        return 0.0

    def generate(self, request: AIRequest) -> AIResponse:
        if self.require_api_key and not self._get_api_key():
            raise AuthenticationError(
                f"API key not configured for provider '{self.name}'",
                provider=self.name,
                status_code=401,
            )
        t0 = time.monotonic()
        close_after = self._injected_client is None
        client = self._client(timeout=float(request.timeout_seconds or self.timeout_seconds))
        try:
            payload = self._build_payload(request, stream=False, force_json_object=False)
            resp = client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            try:
                self._raise_for_http_error(resp)
            except StructuredOutputError:
                # Graceful downgrade from strict json_schema to json_object
                fallback_payload = self._build_payload(request, stream=False, force_json_object=True)
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=fallback_payload,
                )
                self._raise_for_http_error(resp)

            rate_limit = parse_rate_limit_headers(resp.headers)
            data = resp.json()
            latency_ms = int((time.monotonic() - t0) * 1000)
            choices = data.get("choices") or []
            if not choices:
                raise ProviderError(f"{self.name} returned empty choices", provider=self.name)
            content = str(choices[0].get("message", {}).get("content") or "").strip()
            usage = data.get("usage", {}) or {}
            prompt_tok = int(usage.get("prompt_tokens") or 0)
            comp_tok = int(usage.get("completion_tokens") or 0)
            total_tok = int(usage.get("total_tokens") or (prompt_tok + comp_tok))
            return AIResponse(
                content=content,
                model=request.model,
                provider=self.name,
                prompt_tokens=prompt_tok,
                completion_tokens=comp_tok,
                total_tokens=total_tok,
                estimated_cost_usd=self._extract_cost_usd(data),
                latency_ms=latency_ms,
                rate_limit=rate_limit,
                raw_provider_model=str(data.get("model") or request.model),
            )
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"{self.name} timed out after {request.timeout_seconds}s: {exc}",
                provider=self.name,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name} request failed: {exc}", provider=self.name) from exc
        finally:
            if close_after:
                client.close()

    def stream_generate(self, request: AIRequest) -> Iterator[str]:
        if self.require_api_key and not self._get_api_key():
            raise AuthenticationError(
                f"API key not configured for provider '{self.name}'",
                provider=self.name,
                status_code=401,
            )
        payload = self._build_payload(request, stream=True)
        close_after = self._injected_client is None
        client = self._client(timeout=float(request.timeout_seconds or self.timeout_seconds))
        try:
            with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as resp:
                self._raise_for_http_error(resp)
                for line in resp.iter_lines():
                    if not line:
                        continue
                    text_line = line.strip()
                    if not text_line.startswith("data:"):
                        continue
                    raw = text_line.removeprefix("data:").strip()
                    if raw == "[DONE]":
                        break
                    chunk = json.loads(raw)
                    delta = (
                        chunk.get("choices", [{}])[0].get("delta", {}).get("content", "")
                    )
                    if delta:
                        yield str(delta)
        except ProviderError:
            raise
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name} stream failed: {exc}", provider=self.name) from exc
        finally:
            if close_after:
                client.close()
