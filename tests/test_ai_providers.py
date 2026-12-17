"""Automated tests for VoxelRiot 2.0 unified AI providers, zero-cost guards, and intelligent routing."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from pydantic import BaseModel

from voxelriot.ai.providers.base import AIMessage, AIRequest, RateLimitError, ZeroCostViolationError
from voxelriot.ai.providers.groq import GroqProvider
from voxelriot.ai.providers.ollama import OllamaProvider
from voxelriot.ai.providers.openrouter import OPENROUTER_FREE_ROUTER_ID, OpenRouterProvider
from voxelriot.ai.rate_limiter import parse_duration_seconds, parse_rate_limit_headers
from voxelriot.ai.router import AIRouter
from voxelriot.ai.secrets_store import SecretsStore, mask_secret
from voxelriot.ai.structured_output import simplify_schema_for_provider
from voxelriot.core.config import AIProviderSettings, AppConfig, PathsConfig


class _SampleOutput(BaseModel):
    title: str
    punchline: str
    score: int


def _make_cfg(tmp_path: Path, mode: str = "hybrid", groq_free_confirmed: bool = True) -> AppConfig:
    cfg = AppConfig(
        root_dir=tmp_path,
        paths=PathsConfig(data_dir=tmp_path / "data"),
    )
    cfg.ai.mode = mode
    cfg.ai.zero_cost_mode = True
    cfg.ai.allow_paid_models = False
    cfg.ai.cache_enabled = False
    cfg.ai.providers["groq"] = AIProviderSettings(
        enabled=True,
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        free_tier_confirmed=groq_free_confirmed,
        daily_request_budget=10,
        cooldown_seconds=30,
    )
    cfg.ai.providers["openrouter"] = AIProviderSettings(
        enabled=True,
        base_url="https://openrouter.ai/api/v1",
        default_model=OPENROUTER_FREE_ROUTER_ID,
        free_tier_confirmed=True,
        daily_request_budget=10,
        cooldown_seconds=30,
    )
    cfg.ai.providers["ollama"] = AIProviderSettings(
        enabled=True,
        base_url="http://127.0.0.1:11434",
        default_model="qwen2.5:7b",
        free_tier_confirmed=True,
        daily_request_budget=100,
    )
    return cfg


def test_secrets_store_and_masking(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    store = SecretsStore(fallback_path=tmp_path / "secrets.json", use_os_keychain=False)
    assert mask_secret("gsk_1234567890abcdef") == "gsk_...cdef"
    store.set_key("groq", "gsk_super_secret_key_999")
    assert store.get_key("groq") == "gsk_super_secret_key_999"
    summary = store.status_summary("groq")
    assert summary["configured"] is True
    assert "999" in str(summary["masked_preview"])
    assert "gsk_super_secret_key_999" not in str(summary["masked_preview"])
    store.delete_key("groq")
    assert store.get_key("groq") is None


def test_schema_preserves_title_property_name() -> None:
    raw = _SampleOutput.model_json_schema()
    simplified = simplify_schema_for_provider(raw, strip_title=True)
    assert "title" not in simplified  # outer JSON Schema metadata stripped
    assert "title" in simplified["properties"]  # actual field preserved


def test_rate_limit_header_parsing() -> None:
    assert parse_duration_seconds("1m30s") == pytest.approx(90.0)
    assert parse_duration_seconds("45.2s") == pytest.approx(45.2)
    assert parse_duration_seconds("500ms") == pytest.approx(0.5)
    snap = parse_rate_limit_headers(
        {
            "x-ratelimit-limit-requests": "30",
            "x-ratelimit-remaining-requests": "0",
            "x-ratelimit-reset-requests": "12s",
            "retry-after": "8",
        }
    )
    assert snap is not None
    assert snap.remaining_requests == 0
    assert snap.reset_requests_sec == pytest.approx(12.0)
    assert snap.retry_after_sec == pytest.approx(8.0)


def test_openrouter_zero_cost_verification_blocks_paid_models(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "meta-llama/llama-3.3-70b-instruct:free",
                            "name": "Llama Free",
                            "context_length": 65536,
                            "pricing": {"prompt": "0", "completion": "0", "request": "0"},
                            "supported_parameters": ["response_format"],
                            "architecture": {"input_modalities": ["text"]},
                        },
                        {
                            "id": "openai/gpt-4o",
                            "name": "GPT-4o Paid",
                            "context_length": 128000,
                            "pricing": {"prompt": "0.000005", "completion": "0.000015"},
                            "supported_parameters": ["response_format", "structured_outputs"],
                            "architecture": {"input_modalities": ["text", "image"]},
                        },
                    ]
                },
            )
        raise AssertionError("Paid model request should never reach chat completions!")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    prov = OpenRouterProvider(api_key_getter=lambda: "or_test_key", http_client=client)
    models = prov.discover_models()
    free_m = next(m for m in models if m.id == "meta-llama/llama-3.3-70b-instruct:free")
    paid_m = next(m for m in models if m.id == "openai/gpt-4o")
    assert free_m.is_free is True
    assert paid_m.is_free is False
    assert paid_m.supports_vision is True

    cfg = _make_cfg(tmp_path, mode="openrouter")
    secrets = SecretsStore(fallback_path=tmp_path / "secrets.json", use_os_keychain=False)
    secrets.set_key("openrouter", "or_test_key")
    router = AIRouter(cfg=cfg, secrets=secrets, providers={"openrouter": prov})

    with pytest.raises(ZeroCostViolationError):
        router.resolve_candidates(
            agent_name="creative_writer",
            explicit_provider="openrouter",
            explicit_model="openai/gpt-4o",
        )


def test_groq_adapter_strips_unsupported_fields_and_downgrades_schema() -> None:
    calls: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={"data": [{"id": "openai/gpt-oss-20b", "context_window": 131072, "active": True}]},
            )
        body = json.loads(request.content.decode("utf-8"))
        calls.append(body)
        if body.get("response_format", {}).get("type") == "json_schema":
            return httpx.Response(
                400,
                json={"error": {"message": "response_format json_schema failed validation"}},
            )
        return httpx.Response(
            200,
            headers={"x-ratelimit-remaining-requests": "29"},
            json={
                "model": "openai/gpt-oss-20b",
                "choices": [
                    {
                        "message": {
                            "content": '{"title":"Chaos","punchline":"Exploded desk","score":90}'
                        }
                    }
                ],
                "usage": {"prompt_tokens": 20, "completion_tokens": 12, "total_tokens": 32},
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    groq = GroqProvider(api_key_getter=lambda: "gsk_test", http_client=client)
    req = AIRequest(
        messages=[AIMessage(role="user", content="Write a joke")],
        model="openai/gpt-oss-20b",
        response_schema=_SampleOutput.model_json_schema(),
        schema_name="SampleOutput",
    )
    resp = groq.generate(req)
    assert len(calls) == 2
    assert calls[0]["response_format"]["type"] == "json_schema"
    assert calls[1]["response_format"]["type"] == "json_object"
    assert "logprobs" not in calls[1]
    assert resp.rate_limit is not None and resp.rate_limit.remaining_requests == 29


def test_router_automatic_fallback_groq_429_to_openrouter_to_ollama(tmp_path: Path) -> None:
    def groq_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "llama-3.3-70b-versatile", "context_window": 32768}]})
        return httpx.Response(
            429,
            headers={"retry-after": "15"},
            json={"error": {"message": "Rate limit exceeded"}},
        )

    def or_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "openrouter/free",
                            "pricing": {"prompt": "0", "completion": "0"},
                            "supported_parameters": ["response_format"],
                            "architecture": {"input_modalities": ["text", "image"]},
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "model": "qwen/qwen-free",
                "choices": [{"message": {"content": '{"title":"Fallback Win","punchline":"Free tier worked","score":88}'}}],
                "usage": {"prompt_tokens": 30, "completion_tokens": 15, "total_tokens": 45, "cost": 0},
            },
        )

    def ollama_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/api/tags"):
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:7b",
                "message": {"content": '{"title":"Local","punchline":"Offline win","score":86}'},
                "prompt_eval_count": 20,
                "eval_count": 10,
            },
        )

    cfg = _make_cfg(tmp_path, mode="hybrid", groq_free_confirmed=True)
    secrets = SecretsStore(fallback_path=tmp_path / "secrets.json", use_os_keychain=False)
    secrets.set_key("groq", "gsk_123")
    secrets.set_key("openrouter", "or_123")

    router = AIRouter(
        cfg=cfg,
        secrets=secrets,
        providers={
            "groq": GroqProvider(lambda: secrets.get_key("groq"), http_client=httpx.Client(transport=httpx.MockTransport(groq_handler))),
            "openrouter": OpenRouterProvider(lambda: secrets.get_key("openrouter"), http_client=httpx.Client(transport=httpx.MockTransport(or_handler))),
            "ollama": OllamaProvider(http_client=httpx.Client(transport=httpx.MockTransport(ollama_handler))),
        },
    )

    parsed, resp = router.generate_structured(
        agent_name="creative_writer",
        system_prompt="Be funny",
        user_prompt="Make a short joke",
        schema_cls=_SampleOutput,
    )
    assert parsed.title == "Fallback Win"
    assert resp.provider == "openrouter"
    assert resp.estimated_cost_usd == 0.0
    assert router.guards["groq"].circuit_open is True
    assert len(router.usage_tracker.get_fallback_history()) == 1

    # Now switch to local mode -> must go straight to Ollama
    cfg.ai.mode = "local"
    parsed_local, resp_local = router.generate_structured(
        agent_name="creative_writer",
        system_prompt="Be funny",
        user_prompt="Make a short joke",
        schema_cls=_SampleOutput,
    )
    assert resp_local.provider == "ollama"
    assert parsed_local.title == "Local"


def test_unconfirmed_groq_blocked_in_zero_cost_hybrid_mode(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path, mode="hybrid", groq_free_confirmed=False)
    secrets = SecretsStore(fallback_path=tmp_path / "secrets.json", use_os_keychain=False)
    secrets.set_key("groq", "gsk_unconfirmed")

    def ollama_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/api/tags"):
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}, {"name": "kimi:cloud-cloud"}]})
        return httpx.Response(
            200,
            json={"message": {"content": '{"title":"Safe","punchline":"Ollama only","score":92}'}},
        )

    router = AIRouter(
        cfg=cfg,
        secrets=secrets,
        providers={
            "groq": GroqProvider(lambda: secrets.get_key("groq"), http_client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))),
            "ollama": OllamaProvider(http_client=httpx.Client(transport=httpx.MockTransport(ollama_handler))),
        },
    )
    routes = router.resolve_candidates("creative_writer")
    assert all(r.provider.name != "groq" for r in routes)
    assert routes[0].provider.name == "ollama"
