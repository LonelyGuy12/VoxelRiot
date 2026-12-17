"""Ollama local LLM client with JSON-schema constraints and bounded repair retries."""

from __future__ import annotations

import json
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from voxelriot.ai.providers.base import ProviderError
from voxelriot.ai.router import AIRouter, build_ai_router
from voxelriot.ai.structured_output import extract_json_payload, simplify_schema_for_provider
from voxelriot.core.config import AppConfig
from voxelriot.database.repository import Repository
from voxelriot.utils.logging import get_logger
from voxelriot.utils.system import detect_hardware, select_best_ollama_model

T = TypeVar("T", bound=BaseModel)


class LLMGenerationError(RuntimeError):
    """Raised when AI providers are unreachable or fail schema validation after retries."""


class RoutedLLMClient:
    """Multi-provider structured generation client delegating to AIRouter with zero-cost guards."""

    def __init__(self, cfg: AppConfig, repo: Repository | None = None, router: AIRouter | None = None) -> None:
        self.cfg = cfg
        self.router = router or build_ai_router(cfg, repo=repo)

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float | None = None,
        max_retries: int | None = None,
        agent_name: str = "creative_writer",
        images_base64: list[str] | None = None,
        episode_id: str | None = None,
        max_tokens: int = 1600,
    ) -> tuple[T, str, int]:
        try:
            parsed, resp = self.router.generate_structured(
                agent_name=agent_name,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema_cls=schema_cls,
                temperature=temperature,
                max_tokens=max_tokens,
                images_base64=images_base64,
                episode_id=episode_id,
            )
            label = f"{resp.provider}:{resp.model}"
            return parsed, label, resp.latency_ms
        except ProviderError as exc:
            raise LLMGenerationError(str(exc)) from exc


class OllamaClient:
    """Thin resilient client for Ollama `/api/chat` with structured JSON schemas."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.logger = get_logger("voxelriot.agents.llm")
        self._resolved_model: str | None = None

    def resolve_model(self) -> str:
        """Return configured local model or best installed fallback."""
        if self._resolved_model:
            return self._resolved_model
        hw = detect_hardware(
            workspace=self.cfg.root_dir,
            ollama_host=self.cfg.ollama.host,
            preferred_model=self.cfg.ollama.model,
            low_memory_models=self.cfg.ollama.low_memory_models,
        )
        local_models = [m for m in hw.ollama_models if not m.endswith("-cloud")]
        if not hw.ollama_reachable:
            raise LLMGenerationError(f"Ollama server unreachable at {self.cfg.ollama.host}")
        if not local_models:
            raise LLMGenerationError(
                f"No local Ollama model installed. Pull one with: ollama pull {hw.recommended_model}"
            )
        chosen = select_best_ollama_model(
            local_models,
            preferred=self.cfg.ollama.model,
            low_memory_models=self.cfg.ollama.low_memory_models,
            ram_gb=hw.ram_total_gb,
        )
        self._resolved_model = chosen
        return chosen

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float | None = None,
        max_retries: int | None = None,
        max_tokens: int = 1600,
        **_kwargs: object,
    ) -> tuple[T, str, int]:
        """Call Ollama with JSON schema constraint and bounded validation retries."""
        model = self.resolve_model()
        retries = max_retries if max_retries is not None else self.cfg.ollama.max_retries
        temp = temperature if temperature is not None else self.cfg.ollama.temperature
        schema = self._simplify_schema_for_ollama(schema_cls.model_json_schema())

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        t0 = time.monotonic()
        last_err = ""
        for attempt in range(1, retries + 1):
            payload = {
                "model": model,
                "messages": messages,
                "stream": False,
                "format": schema,
                "options": {"temperature": temp, "num_predict": 1600},
            }
            raw_content = ""
            try:
                with httpx.Client(timeout=self.cfg.ollama.timeout_seconds) as client:
                    resp = client.post(
                        f"{self.cfg.ollama.host.rstrip('/')}/api/chat",
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                raw_content = data.get("message", {}).get("content", "").strip()
                parsed_json = self._extract_json(raw_content)
                validated = schema_cls.model_validate(parsed_json)
                duration_ms = int((time.monotonic() - t0) * 1000)
                return validated, model, duration_ms
            except (ValidationError, json.JSONDecodeError, KeyError, ValueError) as exc:
                last_err = str(exc)
                self.logger.warning(
                    "llm_schema_retry",
                    attempt=attempt,
                    schema=schema_cls.__name__,
                    error=last_err[:240],
                )
                if raw_content:
                    messages.append({"role": "assistant", "content": raw_content})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your JSON output failed validation: {last_err[:400]}. "
                            "Keep every required key and return ONLY valid JSON matching the schema."
                        ),
                    }
                )
            except Exception as exc:
                last_err = str(exc)
                self.logger.error("llm_request_error", attempt=attempt, error=last_err)
                break

        raise LLMGenerationError(
            f"Failed structured generation for {schema_cls.__name__}: {last_err}"
        )

    @staticmethod
    def _simplify_schema_for_ollama(root_schema: dict) -> dict:
        """Inline $defs/$ref and strip regex-heavy bounds while preserving field names like 'title'."""
        defs = root_schema.get("$defs", {}) if isinstance(root_schema, dict) else {}
        strip_keys = {
            "$defs",
            "minLength",
            "maxLength",
            "minItems",
            "maxItems",
            "minimum",
            "maximum",
            "default",
            "title",
        }

        def _walk(node: object) -> object:
            if isinstance(node, dict):
                if "$ref" in node and isinstance(node["$ref"], str):
                    ref_name = node["$ref"].split("/")[-1]
                    if ref_name in defs:
                        return _walk(defs[ref_name])
                out: dict = {}
                for k, v in node.items():
                    if k in strip_keys:
                        continue
                    if k == "properties" and isinstance(v, dict):
                        # Preserve every property name (even 'title' or 'default')!
                        out["properties"] = {
                            prop_name: _walk(prop_schema)
                            for prop_name, prop_schema in v.items()
                        }
                    else:
                        out[k] = _walk(v)
                if out.get("type") == "object" and "properties" in out:
                    out["additionalProperties"] = False
                return out
            if isinstance(node, list):
                return [_walk(item) for item in node]
            return node

        cleaned = _walk(root_schema)
        return cleaned if isinstance(cleaned, dict) else {}

    @staticmethod
    def _extract_json(raw: str) -> dict:
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            lines = [ln for ln in lines if not ln.strip().startswith("```")]
            text = "\n".join(lines).strip()
        return json.loads(text)
