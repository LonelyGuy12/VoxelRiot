"""OS keychain and permissioned fallback credential management for AI provider keys."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from voxelriot.utils.logging import get_logger

KEYCHAIN_SERVICE = "com.voxelriot.ai"

ENV_KEY_MAP: dict[str, tuple[str, ...]] = {
    "groq": ("GROQ_API_KEY", "VOXELRIOT_GROQ_API_KEY"),
    "openrouter": ("OPENROUTER_API_KEY", "VOXELRIOT_OPENROUTER_API_KEY"),
    "openai_compatible": ("VOXELRIOT_CUSTOM_AI_API_KEY", "OPENAI_API_KEY"),
}


def mask_secret(secret: str | None) -> str:
    """Return a safe masked preview without exposing usable key material."""
    if not secret:
        return ""
    clean = secret.strip()
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}...{clean[-4:]}"


class SecretsStore:
    """Stores and retrieves provider API keys using OS keychain when available."""

    def __init__(self, fallback_path: Path | None = None, use_os_keychain: bool = True) -> None:
        self.logger = get_logger("voxelriot.ai.secrets")
        self.fallback_path = fallback_path
        self.use_os_keychain = (
            use_os_keychain and sys.platform == "darwin" and shutil.which("security") is not None
        )

    def _account_name(self, provider: str) -> str:
        return f"{provider}_api_key"

    def get_key(self, provider: str) -> str | None:
        """Resolve key in order: env var -> OS keychain -> permissioned local secret file."""
        for env_name in ENV_KEY_MAP.get(provider, ()):
            val = os.environ.get(env_name, "").strip()
            if val:
                return val

        if self.use_os_keychain:
            try:
                proc = subprocess.run(
                    [
                        "security",
                        "find-generic-password",
                        "-s",
                        KEYCHAIN_SERVICE,
                        "-a",
                        self._account_name(provider),
                        "-w",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    return proc.stdout.strip()
            except Exception as exc:
                self.logger.debug("keychain_read_fallback", provider=provider, error=str(exc))

        if self.fallback_path and self.fallback_path.exists():
            try:
                payload = json.loads(self.fallback_path.read_text(encoding="utf-8"))
                val = str(payload.get(provider, "")).strip()
                if val:
                    return val
            except Exception:
                return None
        return None

    def set_key(self, provider: str, secret: str) -> str:
        """Store API key in OS keychain, or fallback restricted-mode file if keychain unavailable."""
        cleaned = secret.strip()
        if not cleaned:
            self.delete_key(provider)
            return "deleted"

        if self.use_os_keychain:
            try:
                proc = subprocess.run(
                    [
                        "security",
                        "add-generic-password",
                        "-U",
                        "-s",
                        KEYCHAIN_SERVICE,
                        "-a",
                        self._account_name(provider),
                        "-w",
                        cleaned,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0:
                    return "macos_keychain"
            except Exception as exc:
                self.logger.warning("keychain_write_fallback", provider=provider, error=str(exc))

        if self.fallback_path:
            self.fallback_path.parent.mkdir(parents=True, exist_ok=True)
            data: dict[str, str] = {}
            if self.fallback_path.exists():
                try:
                    data = json.loads(self.fallback_path.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            data[provider] = cleaned
            self.fallback_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            try:
                os.chmod(self.fallback_path, 0o600)
            except OSError:
                pass
            return "local_file"

        raise RuntimeError("No secret storage backend available")

    def delete_key(self, provider: str) -> None:
        if self.use_os_keychain:
            try:
                subprocess.run(
                    [
                        "security",
                        "delete-generic-password",
                        "-s",
                        KEYCHAIN_SERVICE,
                        "-a",
                        self._account_name(provider),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
            except Exception:
                pass

        if self.fallback_path and self.fallback_path.exists():
            try:
                data = json.loads(self.fallback_path.read_text(encoding="utf-8"))
                if provider in data:
                    data.pop(provider, None)
                    self.fallback_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            except Exception:
                pass

    def has_key(self, provider: str) -> bool:
        return bool(self.get_key(provider))

    def key_source(self, provider: str) -> str:
        for env_name in ENV_KEY_MAP.get(provider, ()):
            if os.environ.get(env_name, "").strip():
                return f"env:{env_name}"
        if self.use_os_keychain:
            try:
                proc = subprocess.run(
                    [
                        "security",
                        "find-generic-password",
                        "-s",
                        KEYCHAIN_SERVICE,
                        "-a",
                        self._account_name(provider),
                        "-w",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    return "macos_keychain"
            except Exception:
                pass
        if self.fallback_path and self.fallback_path.exists():
            try:
                payload = json.loads(self.fallback_path.read_text(encoding="utf-8"))
                if payload.get(provider):
                    return "local_file"
            except Exception:
                pass
        return "none"

    def status_summary(self, provider: str) -> dict[str, str | bool]:
        val = self.get_key(provider)
        return {
            "configured": bool(val),
            "source": self.key_source(provider) if val else "none",
            "masked_preview": mask_secret(val),
        }
