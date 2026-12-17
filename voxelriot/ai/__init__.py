"""Unified multi-provider AI routing architecture for VoxelRiot 2.0."""

from voxelriot.ai.providers.base import (
    AIMessage,
    AIProvider,
    AIRequest,
    AIResponse,
    AuthenticationError,
    ModelInfo,
    ModelUnavailableError,
    ProviderCapabilities,
    ProviderError,
    ProviderHealth,
    RateLimitError,
    RateLimitSnapshot,
    StructuredOutputError,
    ZeroCostViolationError,
)
from voxelriot.ai.router import AIRouter, build_ai_router
from voxelriot.ai.secrets_store import SecretsStore, mask_secret

__all__ = [
    "AIMessage",
    "AIProvider",
    "AIRequest",
    "AIResponse",
    "AIRouter",
    "AuthenticationError",
    "ModelInfo",
    "ModelUnavailableError",
    "ProviderCapabilities",
    "ProviderError",
    "ProviderHealth",
    "RateLimitError",
    "RateLimitSnapshot",
    "SecretsStore",
    "StructuredOutputError",
    "ZeroCostViolationError",
    "build_ai_router",
    "mask_secret",
]
