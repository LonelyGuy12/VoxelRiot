"""Ollama local LLM provider adapter."""

from __future__ import annotations

import json
import time
from typing import Any, Iterator

import httpx

from voxelriot.ai.capabilities import infer_vision_support
from voxelriot.ai.providers.base import (
    AIProvider,
    AIRequest,
    AIResponse,
    ModelInfo,
    ModelUnavailableError,
    ProviderCapabilities,
    ProviderError,
)
from voxelriot.ai.structured_output import simplify_schema_for_provider


class OllamaProvider(AIProvider):
    """Local Ollama provider speaking `/api/tags` and `/api/chat`."""

    name = "ollama"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: int = 120,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._injected_client = http_client

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            structured_output=True,
            json_object=True,
            streaming=True,
            vision=True,
            model_discovery=True,
            dynamic_pricing=False,
        )

    def is_configured(self) -> bool:
        return bool(self.base_url)

    def _client(self, timeout: float | None = None) -> httpx.Client:
        if self._injected_client is not None:
            return self._injected_client
        return httpx.Client(timeout=timeout or self.timeout_seconds)

    def discover_models(self) -> list[ModelInfo]:
        close_after = self._injected_client is None
        client = self._client(timeout=min(15.0, float(self.timeout_seconds)))
        try:
            resp = client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            raw_models = resp.json().get("models", [])
            out: list[ModelInfo] = []
            for item in raw_models:
                model_id = str(item.get("name") or item.get("model") or "").strip()
                if not model_id or model_id.endswith("-cloud"):
                    continue
                details = item.get("details", {}) or {}
                vision = infer_vision_support(model_id)
                out.append(
                    ModelInfo(
                        id=model_id,
                        provider=self.name,
                        display_name=model_id,
                        context_length=32768 if "qwen2.5" in model_id else 8192,
                        supports_structured_output=True,
                        supports_json_object=True,
                        supports_vision=vision,
                        supports_streaming=True,
                        is_free=True,
                        pricing_known=True,
                        prompt_cost_per_token=0.0,
                        completion_cost_per_token=0.0,
                        raw_metadata={
                            "size": item.get("size"),
                            "parameter_size": details.get("parameter_size"),
                            "quantization_level": details.get("quantization_level"),
                        },
                    )
                )
            return out
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Ollama unreachable at {self.base_url}: {exc}", provider=self.name
            ) from exc
        finally:
            if close_after:
                client.close()

    def _build_payload(self, request: AIRequest, stream: bool = False) -> dict[str, Any]:
        msgs: list[dict[str, Any]] = []
        for m in request.messages:
            entry: dict[str, Any] = {"role": m.role, "content": m.content}
            if m.image_base64_list:
                entry["images"] = m.image_base64_list
            msgs.append(entry)

        payload: dict[str, Any] = {
            "model": request.model,
            "messages": msgs,
            "stream": stream,
            "keep_alive": "15m",
            "options": {
                "temperature": request.temperature,
                "num_predict": min(request.max_tokens, 1600),
            },
        }
        if request.response_schema:
            payload["format"] = simplify_schema_for_provider(
                request.response_schema, strip_title=True
            )
        elif request.prefer_json_object:
            payload["format"] = "json"
        return payload

    def generate(self, request: AIRequest) -> AIResponse:
        t0 = time.monotonic()
        payload = self._build_payload(request, stream=False)
        close_after = self._injected_client is None
        client = self._client(timeout=float(request.timeout_seconds or self.timeout_seconds))
        try:
            resp = client.post(f"{self.base_url}/api/chat", json=payload)
            if resp.status_code == 404:
                raise ModelUnavailableError(
                    f"Ollama model '{request.model}' not found",
                    provider=self.name,
                    status_code=404,
                )
            resp.raise_for_status()
            data = resp.json()
            latency_ms = int((time.monotonic() - t0) * 1000)
            content = str(data.get("message", {}).get("content", "")).strip()
            prompt_tok = int(data.get("prompt_eval_count") or 0)
            comp_tok = int(data.get("eval_count") or 0)
            return AIResponse(
                content=content,
                model=request.model,
                provider=self.name,
                prompt_tokens=prompt_tok,
                completion_tokens=comp_tok,
                total_tokens=prompt_tok + comp_tok,
                estimated_cost_usd=0.0,
                latency_ms=latency_ms,
                raw_provider_model=str(data.get("model") or request.model),
            )
        except ModelUnavailableError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Ollama request timed out after {request.timeout_seconds}s: {exc}",
                provider=self.name,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama HTTP error: {exc}", provider=self.name) from exc
        finally:
            if close_after:
                client.close()

    def stream_generate(self, request: AIRequest) -> Iterator[str]:
        payload = self._build_payload(request, stream=True)
        close_after = self._injected_client is None
        client = self._client(timeout=float(request.timeout_seconds or self.timeout_seconds))
        try:
            with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    text = chunk.get("message", {}).get("content", "")
                    if text:
                        yield str(text)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama stream error: {exc}", provider=self.name) from exc
        finally:
            if close_after:
                client.close()
