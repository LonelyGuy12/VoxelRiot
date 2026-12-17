"""Unified AI provider interface, schemas, and typed exceptions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Iterator

from pydantic import BaseModel, Field


class ProviderError(RuntimeError):
    """Base error raised by AI provider adapters."""

    def __init__(self, message: str, provider: str = "", status_code: int | None = None) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


class RateLimitError(ProviderError):
    """Raised on HTTP 429 or exhausted request/token budget."""

    def __init__(
        self,
        message: str,
        provider: str = "",
        retry_after_sec: float | None = None,
        rate_limit: "RateLimitSnapshot | None" = None,
    ) -> None:
        super().__init__(message, provider=provider, status_code=429)
        self.retry_after_sec = retry_after_sec
        self.rate_limit = rate_limit


class AuthenticationError(ProviderError):
    """Raised when provider API credentials are invalid or unauthorized."""


class ZeroCostViolationError(ProviderError):
    """Raised when an operation violates strict zero-cost mode."""


class ModelUnavailableError(ProviderError):
    """Raised when a requested model is missing, deprecated, or offline."""


class StructuredOutputError(ProviderError):
    """Raised when output fails JSON schema constraint or parsing."""


class AIMessage(BaseModel):
    role: str  # system | user | assistant
    content: str
    image_base64_list: list[str] = Field(default_factory=list)


class ProviderCapabilities(BaseModel):
    structured_output: bool = False
    json_object: bool = False
    streaming: bool = False
    vision: bool = False
    model_discovery: bool = True
    dynamic_pricing: bool = False


class ModelInfo(BaseModel):
    id: str
    provider: str
    display_name: str = ""
    context_length: int = 8192
    supports_structured_output: bool = False
    supports_json_object: bool = False
    supports_vision: bool = False
    supports_streaming: bool = True
    is_free: bool = False
    pricing_known: bool = False
    prompt_cost_per_token: float = 0.0
    completion_cost_per_token: float = 0.0
    request_cost: float = 0.0
    image_cost: float = 0.0
    zero_cost_eligible: bool = False
    zero_cost_reason: str = ""
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class RateLimitSnapshot(BaseModel):
    limit_requests: int | None = None
    remaining_requests: int | None = None
    reset_requests_sec: float | None = None
    limit_tokens: int | None = None
    remaining_tokens: int | None = None
    reset_tokens_sec: float | None = None
    retry_after_sec: float | None = None


class AIRequest(BaseModel):
    messages: list[AIMessage]
    model: str
    temperature: float = 0.75
    max_tokens: int = 2048
    timeout_seconds: int = 120
    response_schema: dict[str, Any] | None = None
    schema_name: str = "response"
    prefer_json_object: bool = False
    stream: bool = False
    require_vision: bool = False
    require_structured_output: bool = False
    agent_name: str = "generic"


class AIResponse(BaseModel):
    content: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: int = 0
    rate_limit: RateLimitSnapshot | None = None
    cached: bool = False
    raw_provider_model: str | None = None


class ProviderHealth(BaseModel):
    provider: str
    enabled: bool = True
    configured: bool = False
    healthy: bool = True
    status: str = "unknown"  # healthy | degraded | cooldown | disabled | unconfigured
    message: str = ""
    avg_latency_ms: float = 0.0
    success_count: int = 0
    error_count: int = 0
    recent_errors: list[dict[str, Any]] = Field(default_factory=list)
    cooldown_until: datetime | None = None
    circuit_open: bool = False
    available_models_count: int = 0
    rate_limit: RateLimitSnapshot | None = None


class AIProvider(ABC):
    """Abstract base class implemented by every VoxelRiot AI provider adapter."""

    name: str
    base_url: str

    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        """Return baseline capabilities of this provider."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if endpoint and required credentials are present."""

    @abstractmethod
    def discover_models(self) -> list[ModelInfo]:
        """Discover currently available models and their capabilities."""

    @abstractmethod
    def generate(self, request: AIRequest) -> AIResponse:
        """Execute a synchronous chat completion request."""

    def stream_generate(self, request: AIRequest) -> Iterator[str]:
        """Yield incremental text chunks (defaults to yielding full generate content)."""
        yield self.generate(request).content

    def test_connection(self) -> dict[str, Any]:
        """Verify provider connectivity via lightweight model discovery."""
        models = self.discover_models()
        return {
            "ok": True,
            "provider": self.name,
            "models_count": len(models),
            "sample_models": [m.id for m in models[:5]],
        }
