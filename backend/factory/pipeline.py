"""
AI 编译流水线 — Dynamic Agent Factory 主编排器。

用户需求 ➔ 赛博 CEO 动态建组 ➔ Coder 生成 ➔ Tester 纠错循环 ➔ 热部署
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI

from backend.factory.agent_memory import AgentMemoryStore
from backend.factory.agents import CEOAgent, CoderAgent, TesterAgent
from backend.factory.code_tester import CodeTester
from backend.factory.deployer import HotDeployer, MODULES_DIR
from backend.factory.schema_normalizer import normalize_ui_schema_document
from backend.factory.schema_validator import validate_ui_schema_document
from backend.llm.client import LLMClient
from backend.llm.config import LLMConfig, LLMConfigStore
from backend.router_manager import RouterManager

logger = logging.getLogger("genesis.factory.pipeline")

MAX_CODER_RETRIES = 5


class PipelinePhase(str, Enum):
    IDLE = "idle"
    CEO_PLANNING = "ceo_planning"
    RECRUITING = "recruiting"
    CODING = "coding"
    TESTING = "testing"
    DEPLOYING = "deploying"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class PipelineLogEntry:
    timestamp: str
    phase: str
    message: str
    detail: Optional[dict[str, Any]] = None


@dataclass
class PipelineRun:
    run_id: str
    user_requirement: str
    status: PipelinePhase = PipelinePhase.IDLE
    created_at: str = ""
    updated_at: str = ""
    executive_summary: str = ""
    module_id: str = ""
    api_prefix: str = ""
    recruited_agents: List[str] = field(default_factory=list)
    coder_attempts: int = 0
    last_error: str = ""
    deploy_result: Optional[dict[str, Any]] = None
    schema_version: int = 0
    logs: List[PipelineLogEntry] = field(default_factory=list)
    ide_context: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["status"] = self.status.value
        payload["logs"] = [asdict(entry) for entry in self.logs]
        return payload


class AgentPipeline:
    def __init__(self, app: FastAPI, router_manager: RouterManager) -> None:
        self.app = app
        self.router_manager = router_manager
        self.config_store = LLMConfigStore()
        self.memory = AgentMemoryStore()
        self.code_tester = CodeTester()
        self.deployer = HotDeployer(app, router_manager)
        self._runs: Dict[str, PipelineRun] = {}
        self._lock = asyncio.Lock()

    def get_config(self) -> dict[str, Any]:
        return self.config_store.load().to_public_dict()

    def update_config(
        self,
        *,
        provider: str,
        api_key: str = "",
        model: str = "",
        base_url: str = "",
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        from backend.llm.config import LLMProvider

        cfg = self.config_store.load()
        try:
            cfg.provider = LLMProvider(provider)
        except ValueError as exc:
            raise ValueError(
                f"不支持的 provider: {provider}，请使用 openai / deepseek / mock"
            ) from exc
        if api_key:
            cfg.api_key = api_key
        if model:
            cfg.model = model
        if base_url:
            cfg.base_url = base_url
        cfg.temperature = temperature
        self.config_store.save(cfg)
        return cfg.to_public_dict()

    def get_run(self, run_id: str) -> Optional[PipelineRun]:
        return self._runs.get(run_id)

    def list_runs(self, limit: int = 20) -> List[dict[str, Any]]:
        runs = sorted(
            self._runs.values(),
            key=lambda r: r.updated_at,
            reverse=True,
        )
        return [run.to_dict() for run in runs[:limit]]

    def _log(self, run: PipelineRun, phase: str, message: str, detail: Optional[dict] = None) -> None:
        entry = PipelineLogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            phase=phase,
            message=message,
            detail=detail,
        )
        run.logs.append(entry)
        run.updated_at = entry.timestamp
        logger.info("[%s] %s: %s", run.run_id, phase, message)

    def create_run(
        self,
        user_requirement: str,
        *,
        ide_context: Optional[dict[str, Any]] = None,
    ) -> PipelineRun:
        run_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        run = PipelineRun(
            run_id=run_id,
            user_requirement=user_requirement,
            status=PipelinePhase.CEO_PLANNING,
            created_at=now,
            updated_at=now,
            ide_context=ide_context,
        )
        self._runs[run_id] = run
        return run

    async def run(
        self,
        user_requirement: str,
        *,
        ide_context: Optional[dict[str, Any]] = None,
    ) -> PipelineRun:
        run = self.create_run(user_requirement, ide_context=ide_context)
        await self.execute_run(run.run_id)
        return run

    async def execute_run(self, run_id: str) -> None:
        run = self._runs.get(run_id)
        if run is None:
            return

        async with self._lock:
            try:
                await self._execute(run)
            except Exception as exc:
                run.status = PipelinePhase.FAILED
                run.last_error = str(exc)
                self._log(run, "failed", f"流水线异常: {exc}")
                logger.exception("Pipeline run %s failed", run_id)

    async def _execute(self, run: PipelineRun) -> None:
        config = self.config_store.load()
        llm = LLMClient(config)

        self._log(
            run,
            "config",
            f"LLM provider={config.provider.value} model={config.resolved_model()}",
        )

        run.status = PipelinePhase.CEO_PLANNING
        self._log(run, "ceo", "赛博 CEO 审阅需求并动态组建团队…")

        ceo = CEOAgent(self.memory, llm)
        ceo_prompt = (
            f"## 用户大白话需求\n\n{run.user_requirement}\n\n"
            f"{self._format_ide_context_block(run.ide_context)}"
            "请输出 JSON 招聘计划（含动态生成的各 Agent 提示词）。"
        )
        ceo_result = await ceo.run(ceo_prompt)
        plan = ceo_result.parsed

        run.executive_summary = plan.get("executive_summary", "")
        run.module_id = plan.get("module_id", "evolved_feature")
        run.api_prefix = plan.get("api_prefix", "/evolved/feature")

        run.status = PipelinePhase.RECRUITING
        agents = plan.get("agents") or []
        for agent_def in agents:
            filename = agent_def.get("filename")
            prompt_md = agent_def.get("prompt_markdown")
            if filename and prompt_md:
                self.memory.set(filename, prompt_md, source="ceo_dynamic")
                run.recruited_agents.append(filename)
                self._log(
                    run,
                    "recruit",
                    f"已招募 {agent_def.get('name', filename)} → {filename}",
                    {"role": agent_def.get("role")},
                )

        coder_brief = plan.get("coder_brief", "")
        acceptance = plan.get("acceptance_criteria", [])

        run.status = PipelinePhase.CODING
        coder = CoderAgent(self.memory, llm)
        tester_agent = TesterAgent(self.memory, llm)

        module_path = MODULES_DIR / f"{run.module_id}.py"
        tester_feedback = ""
        ui_schema: Optional[dict[str, Any]] = None
        backend_logic = ""

        for attempt in range(1, MAX_CODER_RETRIES + 1):
            run.coder_attempts = attempt
            self._log(run, "coding", f"Coder 第 {attempt} 轮生成代码…")

            coder_user = self._build_coder_prompt(
                user_requirement=run.user_requirement,
                ceo_plan=plan,
                coder_brief=coder_brief,
                acceptance=acceptance,
                tester_feedback=tester_feedback,
                attempt=attempt,
                ide_context=run.ide_context,
            )
            coder_result = await coder.run(coder_user)
            ui_schema = coder_result.parsed.get("ui_schema")
            backend_logic = coder_result.parsed.get("backend_logic", "")

            if not isinstance(ui_schema, dict) or not backend_logic:
                tester_feedback = "Coder 输出缺少 ui_schema 或 backend_logic 字段"
                self._log(run, "coding", tester_feedback, {"attempt": attempt})
                continue

            run.status = PipelinePhase.TESTING
            self._log(run, "testing", f"Tester 沙箱试运行（第 {attempt} 轮）…")

            smoke_path = None
            prefix = run.api_prefix or ""
            if prefix:
                smoke_path = f"{prefix.rstrip('/')}/ping"
            code_result = self.code_tester.run_full_test(
                backend_logic,
                module_path,
                smoke_get_path=smoke_path,
            )
            self._log(
                run,
                "testing",
                code_result.message,
                code_result.to_dict(),
            )

            if code_result.passed:
                try:
                    normalized_ui = normalize_ui_schema_document(
                        ui_schema,
                        default_title=f"Genesis · {run.module_id}",
                    )
                    schema_val = validate_ui_schema_document(
                        normalized_ui,
                        api_prefix=run.api_prefix,
                    )
                    self._log(
                        run,
                        "testing",
                        schema_val.message,
                        schema_val.to_dict(),
                    )
                    if not schema_val.passed:
                        tester_feedback = (
                            "UI Schema 契约校验失败:\n"
                            + "\n".join(schema_val.errors)
                        )
                        self._log(run, "testing", tester_feedback)
                        continue
                    ui_schema = normalized_ui
                except ValueError as norm_exc:
                    tester_feedback = f"UI Schema 规范化失败: {norm_exc}"
                    self._log(run, "testing", tester_feedback)
                    continue

                try:
                    tester_review = await tester_agent.run(
                        self._build_tester_prompt(
                            backend_logic=backend_logic,
                            code_result=code_result,
                            acceptance=acceptance,
                        )
                    )
                    self._log(
                        run,
                        "testing",
                        "Tester 语义审阅完成",
                        tester_review.parsed,
                    )
                except Exception as review_exc:
                    self._log(
                        run,
                        "testing",
                        f"Tester 语义审阅跳过: {review_exc}",
                    )
                break

            tester_feedback = (
                f"第 {attempt} 轮试运行失败 [{code_result.phase}]: {code_result.message}\n\n"
                f"{code_result.traceback}"
            )
            self._log(
                run,
                "testing",
                f"已将 Traceback 回馈 Coder（{code_result.phase}）",
                {"traceback_lines": len(code_result.traceback.splitlines())},
            )
        else:
            run.status = PipelinePhase.FAILED
            run.last_error = tester_feedback or "Coder 在最大重试次数内未通过测试"
            self._log(run, "failed", run.last_error)
            return

        run.status = PipelinePhase.DEPLOYING
        self._log(run, "deploy", "调用 router_manager 热注入并推送 UI Schema…")

        deploy = self.deployer.deploy(
            module_id=run.module_id,
            backend_logic=backend_logic,
            ui_schema=ui_schema,
            run_id=run.run_id,
        )
        run.deploy_result = deploy.to_dict()
        run.schema_version = deploy.schema_version

        if not deploy.success:
            run.status = PipelinePhase.FAILED
            run.last_error = deploy.message
            self._log(run, "failed", deploy.message, deploy.to_dict())
            return

        run.status = PipelinePhase.COMPLETED
        self._log(
            run,
            "completed",
            deploy.message,
            {
                "schema_version": deploy.schema_version,
                "module_path": deploy.module_path,
            },
        )

    @staticmethod
    def _format_ide_context_block(
        ide_context: Optional[dict[str, Any]],
    ) -> str:
        if not ide_context:
            return ""
        active = ide_context.get("active_file") or ide_context.get("ide_active_file")
        preview = ide_context.get("editor_content_preview") or ""
        shell = ide_context.get("shell_mode") or ""
        lines = ["## IDE 工作台上下文（优先在此文件上增量进化）", ""]
        if active:
            lines.append(f"- 当前打开文件: `{active}`")
        if shell:
            lines.append(f"- 壳层模式: {shell}")
        if preview:
            clipped = preview[:2500]
            lines.extend(["", "### 编辑器内容摘要", "```", clipped, "```", ""])
        return "\n".join(lines) + "\n"

    def _build_coder_prompt(
        self,
        *,
        user_requirement: str,
        ceo_plan: dict[str, Any],
        coder_brief: str,
        acceptance: List[Any],
        tester_feedback: str,
        attempt: int,
        ide_context: Optional[dict[str, Any]] = None,
    ) -> str:
        parts = [
            "## 用户原始需求",
            user_requirement,
            "",
            self._format_ide_context_block(ide_context),
            "## CEO 规划",
            json.dumps(
                {
                    "module_id": ceo_plan.get("module_id"),
                    "api_prefix": ceo_plan.get("api_prefix"),
                    "ui_title": ceo_plan.get("ui_title"),
                    "coder_brief": coder_brief,
                    "acceptance_criteria": acceptance,
                },
                ensure_ascii=False,
                indent=2,
            ),
            "",
            f"## 当前轮次: {attempt}",
        ]
        if tester_feedback:
            parts.extend(
                [
                    "",
                    "## Tester 反馈（必须修复）",
                    "```",
                    tester_feedback,
                    "```",
                ]
            )
        parts.append("")
        parts.append("请输出完整 JSON（ui_schema + backend_logic）。")
        return "\n".join(parts)

    def _build_tester_prompt(
        self,
        *,
        backend_logic: str,
        code_result: Any,
        acceptance: List[Any],
    ) -> str:
        return (
            "## 代码试运行结果\n"
            f"{json.dumps(code_result.to_dict(), ensure_ascii=False, indent=2)}\n\n"
            "## 验收标准\n"
            f"{json.dumps(acceptance, ensure_ascii=False)}\n\n"
            "## backend_logic.py\n"
            f"```python\n{backend_logic}\n```\n\n"
            "请输出 Tester JSON 审阅结论。"
        )


_pipeline_singleton: Optional[AgentPipeline] = None


def get_pipeline(app: FastAPI, router_manager: RouterManager) -> AgentPipeline:
    global _pipeline_singleton
    if _pipeline_singleton is None:
        _pipeline_singleton = AgentPipeline(app, router_manager)
    return _pipeline_singleton
