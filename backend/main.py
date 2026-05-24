"""Genesis Core — embedded FastAPI sidecar."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.factory.pipeline import get_pipeline
from backend.router_manager import (
    DEFAULT_SANDBOX_MODULES_DIR,
    RouterManager,
    get_router_manager,
)
from backend.engine_shell import bootstrap_default_shell, get_shell_mode, set_shell_mode, store_product_schema
from backend.evolution_diff import diff_snapshots
from backend.evolution_snapshots import get_snapshot_manager
from backend.factory.schema_normalizer import normalize_ui_schema_document
from backend.sandbox_fs import list_file_tree, read_text_file, write_text_file
from backend.ui_protocol import (
    UIEventRequest,
    get_schema_version,
    get_ui_schema_document,
    handle_ui_event,
    set_live_ui_schema,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("genesis.api")

app = FastAPI(
    title="Genesis Core API",
    description="Self-evolving meta-software platform backend",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:1420",
        "http://127.0.0.1:1420",
        "tauri://localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class FactoryRunRequest(BaseModel):
    requirement: str = Field(
        ...,
        min_length=2,
        description="用户大白话需求",
        examples=["做一个进化计算器，能加减乘除，界面要赛博风"],
    )
    async_mode: bool = Field(
        default=True,
        description="true=后台执行并返回 run_id；false=同步等待完成",
    )
    ide_context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="IDE 工作台上下文：active_file、editor_content_preview 等",
    )


class FactoryConfigRequest(BaseModel):
    provider: str = Field(..., description="openai | deepseek | mock")
    api_key: str = Field(default="", description="API Key")
    model: str = Field(default="", description="模型名称，可留空使用默认")
    base_url: str = Field(default="", description="自定义 API Base URL")
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)


class IdeSaveRequest(BaseModel):
    path: str = Field(..., description="app_sandbox 内相对路径")
    content: str = Field(..., description="文件内容")


class IdeEvolveRequest(BaseModel):
    requirement: str = Field(..., min_length=2)
    switch_to_product: bool = Field(
        default=False,
        description="进化完成后是否自动全屏切换到进化产物（默认保持 IDE）",
    )
    async_mode: bool = Field(default=True)
    ide_context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="当前打开文件、编辑器摘要等，供 CEO/Coder 增量进化",
    )


class EngineShellRequest(BaseModel):
    mode: str = Field(..., description="ide | product")


class InjectRouteRequest(BaseModel):
    """动态注入请求体。"""

    file_path: str = Field(
        ...,
        description="app_sandbox/modules/ 下的模块路径，例如 calc.py 或 modules/calc.py",
        examples=["calc.py", "modules/calc.py"],
    )


@app.get("/genesis/ui/schema")
def ui_schema() -> dict[str, Any]:
    """返回驱动前端 SchemaRenderer 的 UI Schema 拓扑协议。"""
    return get_ui_schema_document()


@app.get("/genesis/ui/schema/version")
def ui_schema_version() -> dict[str, int]:
    """前端轮询此版本号，变化时刷新 SchemaRenderer。"""
    return {"schemaVersion": get_schema_version()}


@app.get("/genesis/factory/config")
def factory_get_config() -> dict[str, Any]:
    pipeline = get_pipeline(app, get_router_manager(app))
    return pipeline.get_config()


@app.post("/genesis/factory/config")
def factory_set_config(body: FactoryConfigRequest) -> dict[str, Any]:
    pipeline = get_pipeline(app, get_router_manager(app))
    try:
        return pipeline.update_config(
            provider=body.provider,
            api_key=body.api_key,
            model=body.model,
            base_url=body.base_url,
            temperature=body.temperature,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/genesis/factory/run")
async def factory_run(
    body: FactoryRunRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    """启动 AI 编译流水线：CEO 建组 ➔ Coder ➔ Tester 纠错 ➔ 热部署。"""
    pipeline = get_pipeline(app, get_router_manager(app))

    if body.async_mode:
        run = pipeline.create_run(
            body.requirement,
            ide_context=body.ide_context,
        )
        background_tasks.add_task(pipeline.execute_run, run.run_id)
        return {
            "run_id": run.run_id,
            "status": run.status.value,
            "message": "流水线已在后台启动",
        }

    run = await pipeline.run(
        body.requirement,
        ide_context=body.ide_context,
    )
    return run.to_dict()


@app.get("/genesis/factory/runs")
def factory_list_runs(limit: int = 20) -> dict[str, Any]:
    pipeline = get_pipeline(app, get_router_manager(app))
    return {"runs": pipeline.list_runs(limit=limit)}


@app.get("/genesis/factory/runs/{run_id}")
def factory_get_run(run_id: str) -> dict[str, Any]:
    pipeline = get_pipeline(app, get_router_manager(app))
    run = pipeline.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"run_id 不存在: {run_id}")
    return run.to_dict()


@app.get("/genesis/factory/runs/{run_id}/diff")
def factory_run_diff(run_id: str) -> dict[str, Any]:
    """返回该次流水线部署前后的 module / UI Schema unified diff（P1）。"""
    pipeline = get_pipeline(app, get_router_manager(app))
    run = pipeline.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"run_id 不存在: {run_id}")
    deploy = run.deploy_result or {}
    return diff_snapshots(
        deploy.get("pre_snapshot_id"),
        deploy.get("post_snapshot_id"),
    )


@app.get("/genesis/factory/agents")
def factory_list_agents() -> dict[str, Any]:
    pipeline = get_pipeline(app, get_router_manager(app))
    return {"agents": pipeline.memory.list_agents()}


@app.get("/genesis/ide/files")
def ide_list_files() -> dict[str, Any]:
    tree = list_file_tree()
    return {"root": "app_sandbox", "tree": tree}


@app.get("/genesis/ide/file")
def ide_read_file(path: str) -> dict[str, Any]:
    try:
        return read_text_file(path)
    except (FileNotFoundError, PermissionError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/genesis/ide/file")
def ide_write_file(body: IdeSaveRequest) -> dict[str, Any]:
    try:
        return write_text_file(body.path, body.content)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/genesis/ide/save")
def ide_save_alias(body: IdeSaveRequest) -> dict[str, Any]:
    return ide_write_file(body)


@app.post("/genesis/ide/evolve")
async def ide_trigger_evolution(
    body: IdeEvolveRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    """IDE 指令台：对接赛博 CEO 流水线（引擎核心通用能力）。"""
    pipeline = get_pipeline(app, get_router_manager(app))

    if body.async_mode:
        run = pipeline.create_run(body.requirement, ide_context=body.ide_context)

        async def _execute_and_maybe_switch() -> None:
            await pipeline.execute_run(run.run_id)
            finished = pipeline.get_run(run.run_id)
            if (
                body.switch_to_product
                and finished
                and finished.status.value == "completed"
            ):
                set_shell_mode("product")

        background_tasks.add_task(_execute_and_maybe_switch)
        return {
            "run_id": run.run_id,
            "status": run.status.value,
            "message": "自进化流水线已启动（IDE 指令台）",
            "shell_mode": get_shell_mode(),
        }

    run = await pipeline.run(body.requirement, ide_context=body.ide_context)
    if body.switch_to_product and run.status.value == "completed":
        set_shell_mode("product")
    result = run.to_dict()
    result["shell_mode"] = get_shell_mode()
    return result


@app.get("/genesis/engine/shell")
def engine_shell_status() -> dict[str, Any]:
    return {"mode": get_shell_mode(), "schemaVersion": get_schema_version()}


@app.post("/genesis/engine/shell")
def engine_shell_switch(body: EngineShellRequest) -> dict[str, Any]:
    if body.mode not in ("ide", "product"):
        raise HTTPException(status_code=422, detail="mode 必须是 ide 或 product")
    result = set_shell_mode(body.mode)
    if result.get("ok") is False:
        raise HTTPException(status_code=422, detail=result.get("message"))
    return result


@app.post("/genesis/ui/event")
def ui_event(body: UIEventRequest) -> dict[str, Any]:
    """接收前端语义组件交互事件（点击、输入、变更等）。"""
    return handle_ui_event(body)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "genesis-core-api",
        "version": "0.1.0",
    }


@app.on_event("startup")
def on_startup() -> None:
    """应用启动时初始化路由管理器，并自动加载沙箱内已有模块。"""
    manager = get_router_manager(app)
    results = manager.inject_all_existing_modules()
    loaded = sum(1 for r in results if r.success)
    failed = sum(1 for r in results if not r.success)
    logger.info(
        "Startup evolution scan: sandbox=%s loaded=%d failed=%d",
        manager.sandbox_modules_dir,
        loaded,
        failed,
    )
    for result in results:
        if not result.success and result.failure is not None:
            logger.warning(
                "Skipped module %s at startup: %s",
                result.file_path,
                result.failure.message,
            )

    version = bootstrap_default_shell()
    logger.info("Engine shell bootstrapped: IDE workbench schema v%s", version)


@app.get("/genesis/evolution/status")
def evolution_status() -> dict[str, Any]:
    """查看沙箱目录、已注入模块与失败历史。"""
    manager = get_router_manager(app)
    snapshots = get_snapshot_manager()
    return {
        **manager.list_injection_history(),
        "stable_snapshot_id": snapshots.get_stable_snapshot_id(),
        "snapshots_count": len(snapshots.list_snapshots(limit=500)),
    }


@app.get("/genesis/evolution/snapshots")
def evolution_list_snapshots(limit: int = 30) -> dict[str, Any]:
    """列出进化快照（P0 回滚用）。"""
    snapshots = get_snapshot_manager()
    return {
        "stable_snapshot_id": snapshots.get_stable_snapshot_id(),
        "snapshots": snapshots.list_snapshots(limit=limit),
    }


@app.post("/genesis/evolution/rollback/{snapshot_id}")
def evolution_rollback(snapshot_id: str) -> dict[str, Any]:
    """
    回滚到指定快照：恢复沙箱文件、重新注入路由、恢复进化产物 UI Schema。
    """
    snapshots = get_snapshot_manager()
    manager = get_router_manager(app)

    try:
        restored = snapshots.rollback(snapshot_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    module_id = restored["module_id"]
    manager.unregister_module(module_id)

    injection: dict[str, Any] = {"success": False, "message": "无模块文件可注入"}
    module_path = restored.get("module_path")
    if module_path:
        result = manager.inject_new_route(module_path)
        injection = result.to_dict()
        if not result.success:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "文件已恢复但路由注入失败",
                    "restored": restored,
                    "injection": injection,
                },
            )

    schema_version = get_schema_version()
    ui_raw = snapshots.load_ui_schema_from_snapshot(snapshot_id)
    if ui_raw:
        doc = normalize_ui_schema_document(ui_raw)
        store_product_schema(doc)
        schema_version = set_live_ui_schema(doc)

    return {
        "ok": True,
        "snapshot_id": snapshot_id,
        "restored": restored,
        "injection": injection,
        "schema_version": schema_version,
        "message": f"已回滚至快照 {snapshot_id}",
    }


@app.post("/genesis/evolution/rollback-stable")
def evolution_rollback_stable() -> dict[str, Any]:
    """回滚到最近一次成功部署登记的快照（stable 指针）。"""
    snapshots = get_snapshot_manager()
    stable_id = snapshots.get_stable_snapshot_id()
    if not stable_id:
        raise HTTPException(status_code=404, detail="尚无 stable 快照，请先完成一次成功进化")
    return evolution_rollback(stable_id)


@app.post("/genesis/evolution/inject")
def evolution_inject(body: InjectRouteRequest) -> dict[str, Any]:
    """
    触发动态路由注入。

    AI 将新接口保存到 app_sandbox/modules/ 后，调用此端点即可在不重启进程的情况下挂载。
    """
    manager = get_router_manager(app)
    result = manager.inject_new_route(body.file_path)
    if not result.success:
        detail = result.failure.message if result.failure else "未知错误"
        raise HTTPException(
            status_code=422,
            detail={
                "message": detail,
                "failure": result.to_dict().get("failure"),
            },
        )
    return result.to_dict()


@app.post("/genesis/evolution/reload/{module_id}")
def evolution_reload(module_id: str) -> dict[str, Any]:
    """按模块 id（文件名 stem）重新加载 app_sandbox/modules/{module_id}.py。"""
    target = DEFAULT_SANDBOX_MODULES_DIR / f"{module_id}.py"
    if not target.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"模块文件不存在: {target}",
        )
    manager = get_router_manager(app)
    result = manager.inject_new_route(target)
    if not result.success:
        detail = result.failure.message if result.failure else "未知错误"
        raise HTTPException(
            status_code=422,
            detail={
                "message": detail,
                "failure": result.to_dict().get("failure"),
            },
        )
    return result.to_dict()
