"""OpenAI 兼容 Chat Completions 客户端（OpenAI / DeepSeek）。"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from backend.llm.config import LLMConfig, LLMProvider

logger = logging.getLogger("genesis.llm")


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: str
    usage: dict[str, Any]
    raw: dict[str, Any]


class LLMClient:
    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        if self.config.provider == LLMProvider.MOCK:
            return self._mock_response(system_prompt, user_prompt)

        if not self.config.is_configured():
            raise RuntimeError(
                "LLM 未配置：请通过 POST /genesis/factory/config 设置 OpenAI 或 DeepSeek API Key"
            )

        url = f"{self.config.resolved_base_url()}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.config.resolved_model(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature if temperature is not None else self.config.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.config.max_tokens,
        }

        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            response = await client.post(url, headers=headers, json=body)
            if response.status_code >= 400:
                raise RuntimeError(
                    f"LLM API 错误 {response.status_code}: {response.text[:500]}"
                )
            raw = response.json()

        choices = raw.get("choices") or []
        if not choices:
            raise RuntimeError("LLM 返回空 choices")
        content = choices[0].get("message", {}).get("content", "")
        return LLMResponse(
            content=content or "",
            model=raw.get("model", self.config.resolved_model()),
            provider=self.config.provider.value,
            usage=raw.get("usage") or {},
            raw=raw,
        )

    def _mock_response(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """无 API Key 时的离线演示响应，保证流水线可端到端跑通。"""
        logger.warning("LLM MOCK 模式：未配置真实 API Key，使用规则化演示输出")

        if "赛博 CEO" in system_prompt or "Cyber CEO" in system_prompt:
            content = json.dumps(
                {
                    "executive_summary": "MOCK：已组建 Coder + Tester 完成最小可行进化模块",
                    "module_id": "mock_evolved_ping",
                    "api_prefix": "/evolved/mock_ping",
                    "ui_title": "MOCK · 进化演示台",
                    "agents": [
                        {
                            "name": "Coder",
                            "filename": "Coder_Agent.md",
                            "role": "协议与后端实现",
                            "prompt_markdown": (
                                "# Coder Agent (MOCK)\\n"
                                "生成 UI Schema 与 backend_logic.py，"
                                "router 前缀 /evolved/mock_ping。"
                            ),
                        },
                        {
                            "name": "Tester",
                            "filename": "Tester_Agent.md",
                            "role": "沙箱质检",
                            "prompt_markdown": (
                                "# Tester Agent (MOCK)\\n"
                                "验证 ast.parse 与 router 可导入。"
                            ),
                        },
                    ],
                    "acceptance_criteria": [
                        "GET /evolved/mock_ping/ping 返回 ok",
                        "UI Schema 含 ActionButton 触发探测",
                    ],
                    "coder_brief": (
                        "实现 mock ping 功能；UI 含标题、探测按钮、DataList 展示状态；"
                        "组件仅 SystemContainer/ActionButton/DataList/MonacoBox。"
                    ),
                },
                ensure_ascii=False,
            )
        elif "Tester" in system_prompt:
            content = json.dumps(
                {
                    "review_pass": True,
                    "notes": "MOCK Tester：建议执行 ast 与 import 检查",
                    "suggested_tests": ["ast_parse", "import_router"],
                },
                ensure_ascii=False,
            )
        else:
            content = json.dumps(
                {
                    "ui_schema": _mock_ui_schema(),
                    "backend_logic": _mock_backend_logic(),
                },
                ensure_ascii=False,
            )

        return LLMResponse(
            content=content,
            model="mock-model",
            provider="mock",
            usage={},
            raw={"mock": True, "user_prompt_preview": user_prompt[:200]},
        )


def extract_json_from_text(text: str) -> dict[str, Any]:
    """从模型输出中提取 JSON（支持纯 JSON 或 ```json 围栏）。"""
    stripped = text.strip()
    if not stripped:
        raise ValueError("模型输出为空")

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", stripped, re.IGNORECASE)
    if fence_match:
        parsed = json.loads(fence_match.group(1).strip())
        if isinstance(parsed, dict):
            return parsed

    brace_match = re.search(r"\{[\s\S]*\}", stripped)
    if brace_match:
        parsed = json.loads(brace_match.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError(f"无法从模型输出解析 JSON: {stripped[:300]}...")


def _mock_ui_schema() -> dict[str, Any]:
    return {
        "version": "1.0.0",
        "title": "MOCK · 进化演示台",
        "models": {"feature_note": "由 MOCK Coder 生成的协议界面"},
        "root": {
            "id": "root",
            "type": "SystemContainer",
            "props": {
                "title": "动态自衍生模块",
                "subtitle": "GET /evolved/mock_ping/ping",
                "layout": "flex",
                "direction": "column",
                "gap": "md",
                "variant": "glass",
                "padding": "lg",
            },
            "children": [
                {
                    "id": "btn-ping",
                    "type": "ActionButton",
                    "props": {
                        "label": "调用进化 API",
                        "variant": "neon",
                        "icon": "⚡",
                    },
                    "events": {
                        "click": {
                            "action": "call_evolved_ping",
                            "endpoint": "/evolved/mock_ping/ping",
                            "method": "GET",
                        }
                    },
                },
                {
                    "id": "status-list",
                    "type": "DataList",
                    "props": {
                        "items": [
                            {
                                "id": "1",
                                "title": "mock_evolved_ping",
                                "subtitle": "沙箱热加载模块",
                                "value": "ready",
                                "badge": "MOCK",
                            }
                        ]
                    },
                },
            ],
        },
    }


def _mock_backend_logic() -> str:
    return (
        "from fastapi import APIRouter\n\n"
        "router = APIRouter(prefix='/evolved/mock_ping', tags=['evolved', 'mock'])\n\n"
        "@router.get('/ping')\n"
        "def ping():\n"
        "    return {'ok': True, 'source': 'mock_evolved_ping'}\n"
    )
