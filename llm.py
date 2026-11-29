"""Provider-neutral chat-completions transport."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel


class ModelUnavailable(RuntimeError):
    def __init__(self, message: str, code: str = "MODEL_UNAVAILABLE") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ModelConfig:
    provider: str
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 60
    enabled: bool = True

    @classmethod
    def from_environment(cls) -> "ModelConfig":
        if os.getenv("AI_MODEL_DISABLED", "0") == "1":
            return cls("disabled", "", "", "", enabled=False)

        generic_key = os.getenv("AI_API_KEY", "").strip()
        generic_base = os.getenv("AI_BASE_URL", "").strip()
        generic_model = os.getenv("AI_MODEL", "").strip()
        if generic_base and generic_model:
            provider = os.getenv("AI_PROVIDER", "openai-compatible").strip()
            return cls(
                provider=provider,
                base_url=generic_base.rstrip("/"),
                api_key=generic_key,
                model=generic_model,
                timeout_seconds=float(os.getenv("AI_TIMEOUT_SECONDS", "60")),
            )

        moonshot_key = os.getenv("MOONSHOT_API_KEY", "").strip()
        if moonshot_key:
            return cls(
                provider="moonshot",
                base_url=os.getenv(
                    "MOONSHOT_BASE_URL", "https://api.moonshot.cn/v1"
                ).rstrip("/"),
                api_key=moonshot_key,
                model=os.getenv("MOONSHOT_MODEL", "kimi-k3"),
                timeout_seconds=float(os.getenv("AI_TIMEOUT_SECONDS", "60")),
            )
        return cls("disabled", "", "", "", enabled=False)

    def public_status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "provider": self.provider,
            "model": self.model,
            "base_host": urlparse(self.base_url).hostname if self.base_url else None,
            "key_configured": bool(self.api_key),
        }


class CompletionResult(BaseModel):
    content: str
    provider: str
    model: str
    latency_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None


def parse_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ModelUnavailable("模型没有返回 JSON", "INVALID_JSON")
        try:
            value = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ModelUnavailable(
                f"模型 JSON 无法解析：{exc.msg}", "INVALID_JSON"
            ) from exc
    if not isinstance(value, dict):
        raise ModelUnavailable("模型必须返回 JSON 对象", "INVALID_OUTPUT_SHAPE")
    return value


class ChatCompletionsGateway:
    def __init__(
        self, config: ModelConfig, client: httpx.Client | None = None
    ) -> None:
        self.config = config
        self.client = client or httpx.Client(
            timeout=config.timeout_seconds, follow_redirects=False
        )

    def complete(self, system: str, user: str) -> CompletionResult:
        if not self.config.enabled:
            raise ModelUnavailable("模型未配置", "MODEL_NOT_CONFIGURED")
        started = time.perf_counter()
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
            "stream": False,
        }
        try:
            response = self.client.post(
                f"{self.config.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise ModelUnavailable(
                f"模型网络失败：{type(exc).__name__}", "MODEL_NETWORK_ERROR"
            ) from exc
        latency_ms = round((time.perf_counter() - started) * 1000)
        if response.status_code == 429:
            raise ModelUnavailable("模型额度不足或请求过多", "MODEL_QUOTA_ERROR")
        if response.status_code >= 500:
            raise ModelUnavailable(
                f"模型服务错误：HTTP {response.status_code}", "MODEL_SERVER_ERROR"
            )
        if response.status_code >= 400:
            raise ModelUnavailable(
                f"模型请求被拒绝：HTTP {response.status_code}", "MODEL_REQUEST_ERROR"
            )
        try:
            envelope = response.json()
            content = envelope["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelUnavailable(
                "模型响应信封不符合 chat-completions 契约",
                "INVALID_MODEL_ENVELOPE",
            ) from exc
        usage = envelope.get("usage") or {}
        return CompletionResult(
            content=str(content),
            provider=self.config.provider,
            model=self.config.model,
            latency_ms=latency_ms,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
