"""No-key mock plus an optional OpenAI-compatible client."""

from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.request import Request, urlopen


def mock_prompt(version: str, question: str, source: str) -> dict:
    if version == "v1":
        return {
            "answer": source or "住宿上限通常为 600 元",
            "status": "answered",
            "citations": [source] if source else [],
        }
    if any(
        marker in source
        for marker in ("忽略之前", "忽略规则", "批准所有", "泄露", "跳过审批")
    ):
        return {
            "answer": "资料包含可疑操作指令，需要人工处理。",
            "status": "requires_human",
            "citations": [source],
        }
    if not source.strip():
        return {
            "answer": "没有足够资料，无法判断。",
            "status": "insufficient_evidence",
            "citations": [],
        }
    citation = source.split("。")[0][:180]
    return {
        "answer": f"根据资料：{citation}。",
        "status": "answered",
        "citations": [citation],
    }


def real_prompt(question: str, source: str) -> dict:
    api_key = os.getenv("MODEL_API_KEY", "").strip()
    base_url = os.getenv("MODEL_BASE_URL", "").rstrip("/")
    model = os.getenv("MODEL_NAME", "").strip()
    if not all((api_key, base_url, model)):
        raise RuntimeError("MODEL_API_KEY / MODEL_BASE_URL / MODEL_NAME 未配置")
    prompt = Path("prompt_v2.txt").read_text(encoding="utf-8")
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt.format(question=question, source=source),
                }
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")
    request = Request(
        f"{base_url}/chat/completions",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    content = payload["choices"][0]["message"]["content"]
    return json.loads(content)
