"""LLM 配置：支持 OpenAI / DeepSeek API 密钥。"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CONFIG_PATH = _PROJECT_ROOT / "app_sandbox" / ".genesis" / "llm_config.json"


class LLMProvider(str, Enum):
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    MOCK = "mock"


@dataclass
class LLMConfig:
    provider: LLMProvider = LLMProvider.MOCK
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    temperature: float = 0.2
    max_tokens: int = 8192
    timeout_seconds: float = 120.0

    def resolved_base_url(self) -> str:
        if self.base_url:
            return self.base_url.rstrip("/")
        if self.provider == LLMProvider.OPENAI:
            return "https://api.openai.com/v1"
        if self.provider == LLMProvider.DEEPSEEK:
            return "https://api.deepseek.com/v1"
        return ""

    def resolved_model(self) -> str:
        if self.model:
            return self.model
        if self.provider == LLMProvider.OPENAI:
            return "gpt-4o-mini"
        if self.provider == LLMProvider.DEEPSEEK:
            return "deepseek-chat"
        return "mock-model"

    def is_configured(self) -> bool:
        if self.provider == LLMProvider.MOCK:
            return True
        return bool(self.api_key.strip())

    def to_public_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["provider"] = self.provider.value
        payload["api_key"] = "***" if self.api_key else ""
        payload["configured"] = self.is_configured()
        payload["base_url"] = self.resolved_base_url()
        payload["model"] = self.resolved_model()
        return payload


class LLMConfigStore:
    """持久化 LLM 配置到 app_sandbox/.genesis/llm_config.json。"""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = path or DEFAULT_CONFIG_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> LLMConfig:
        env_provider = os.getenv("GENESIS_LLM_PROVIDER", "").strip().lower()
        env_key = os.getenv("GENESIS_LLM_API_KEY", "").strip()
        env_model = os.getenv("GENESIS_LLM_MODEL", "").strip()

        if self.path.is_file():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                cfg = LLMConfig(
                    provider=LLMProvider(raw.get("provider", "mock")),
                    api_key=raw.get("api_key", ""),
                    model=raw.get("model", ""),
                    base_url=raw.get("base_url", ""),
                    temperature=float(raw.get("temperature", 0.2)),
                    max_tokens=int(raw.get("max_tokens", 8192)),
                    timeout_seconds=float(raw.get("timeout_seconds", 120)),
                )
                if env_key:
                    cfg.api_key = env_key
                if env_provider:
                    cfg.provider = LLMProvider(env_provider)
                if env_model:
                    cfg.model = env_model
                return cfg
            except (json.JSONDecodeError, ValueError, KeyError):
                pass

        if env_key:
            provider = LLMProvider.DEEPSEEK if "deepseek" in env_provider else LLMProvider.OPENAI
            if env_provider in ("openai", "deepseek", "mock"):
                provider = LLMProvider(env_provider)
            return LLMConfig(
                provider=provider,
                api_key=env_key,
                model=env_model,
            )

        return LLMConfig(provider=LLMProvider.MOCK)

    def save(self, config: LLMConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "provider": config.provider.value,
            "api_key": config.api_key,
            "model": config.model,
            "base_url": config.base_url,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
            "timeout_seconds": config.timeout_seconds,
        }
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
