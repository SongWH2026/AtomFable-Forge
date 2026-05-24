"""
Genesis Core — UI Schema 协议与事件回传端点。

前端 SchemaRenderer 通过 GET /genesis/ui/schema 拉取拓扑，
通过 POST /genesis/ui/event 将组件交互事件回传 Python。
"""

from __future__ import annotations

import copy
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger("genesis.ui_protocol")

DEMO_UI_SCHEMA: dict[str, Any] = {
    "version": "1.0.0",
    "title": "Genesis Core · 协议驱动界面",
    "models": {
        "evolution_script": (
            "# AI 进化生成的接口草案\n"
            "from fastapi import APIRouter\n\n"
            "router = APIRouter(prefix='/evolved/demo', tags=['evolved'])\n\n"
            "@router.get('/ping')\n"
            "def ping():\n"
            "    return {'message': 'pong'}\n"
        ),
        "selected_module": None,
    },
    "root": {
        "id": "root",
        "type": "SystemContainer",
        "props": {
            "title": "去代码化渲染引擎",
            "subtitle": "本界面 100% 由后端 JSON UI Schema 驱动",
            "layout": "flex",
            "direction": "column",
            "gap": "lg",
            "variant": "glass",
            "padding": "lg",
        },
        "children": [
            {
                "id": "toolbar",
                "type": "SystemContainer",
                "props": {
                    "layout": "flex",
                    "direction": "row",
                    "gap": "md",
                    "variant": "outline",
                    "padding": "sm",
                },
                "children": [
                    {
                        "id": "btn-health",
                        "type": "ActionButton",
                        "props": {
                            "label": "探测 /health",
                            "variant": "primary",
                            "icon": "⚡",
                        },
                        "events": {
                            "click": {
                                "action": "probe_health",
                                "endpoint": "/health",
                                "method": "GET",
                            }
                        },
                    },
                    {
                        "id": "btn-reload-schema",
                        "type": "ActionButton",
                        "props": {
                            "label": "刷新 UI Schema",
                            "variant": "ghost",
                            "icon": "⟳",
                        },
                        "events": {
                            "click": {
                                "action": "reload_ui_schema",
                                "endpoint": "/genesis/ui/schema",
                                "method": "GET",
                            }
                        },
                    },
                    {
                        "id": "btn-evolution-status",
                        "type": "ActionButton",
                        "props": {
                            "label": "进化模块状态",
                            "variant": "neon",
                            "icon": "🧬",
                        },
                        "events": {
                            "click": {
                                "action": "fetch_evolution_status",
                                "endpoint": "/genesis/evolution/status",
                                "method": "GET",
                            }
                        },
                    },
                ],
            },
            {
                "id": "main-grid",
                "type": "SystemContainer",
                "props": {
                    "layout": "grid",
                    "columns": 2,
                    "gap": "lg",
                    "variant": "panel",
                    "padding": "md",
                },
                "children": [
                    {
                        "id": "module-list-panel",
                        "type": "SystemContainer",
                        "props": {
                            "title": "进化模块列表",
                            "subtitle": "点击条目将选中结果写入 model",
                            "layout": "flex",
                            "direction": "column",
                            "gap": "sm",
                            "variant": "glass",
                            "padding": "md",
                        },
                        "children": [
                            {
                                "id": "module-list",
                                "type": "DataList",
                                "modelKey": "selected_module",
                                "props": {
                                    "emptyText": "暂无已注入模块",
                                    "selectable": True,
                                    "items": [
                                        {
                                            "id": "calc",
                                            "title": "calc.py",
                                            "subtitle": "/evolved/calc",
                                            "value": "active",
                                            "badge": "evolved",
                                            "meta": "热加载计算器 API",
                                        },
                                        {
                                            "id": "schema",
                                            "title": "ui_protocol.py",
                                            "subtitle": "内置协议",
                                            "value": "core",
                                            "badge": "system",
                                            "meta": "驱动本界面的 Schema 源",
                                        },
                                    ],
                                },
                                "events": {
                                    "select": {
                                        "action": "select_evolved_module",
                                        "method": "POST",
                                        "payload": {"source": "datalist"},
                                    }
                                },
                            },
                        ],
                    },
                    {
                        "id": "editor-panel",
                        "type": "SystemContainer",
                        "props": {
                            "title": "Monaco 进化编辑器",
                            "subtitle": "输入变更将 debounce 后回传 /genesis/ui/event",
                            "layout": "flex",
                            "direction": "column",
                            "gap": "sm",
                            "variant": "glass",
                            "padding": "md",
                        },
                        "children": [
                            {
                                "id": "evolution-editor",
                                "type": "MonacoBox",
                                "modelKey": "evolution_script",
                                "props": {
                                    "title": "evolution_script",
                                    "language": "python",
                                    "height": "320px",
                                    "minimap": True,
                                    "wordWrap": True,
                                },
                                "events": {
                                    "change": {
                                        "action": "sync_evolution_script",
                                        "method": "POST",
                                        "payload": {"channel": "monaco"},
                                    }
                                },
                            },
                            {
                                "id": "btn-submit-script",
                                "type": "ActionButton",
                                "props": {
                                    "label": "提交脚本到后端",
                                    "variant": "danger",
                                    "icon": "▶",
                                    "fullWidth": True,
                                },
                                "events": {
                                    "submit": {
                                        "action": "submit_evolution_script",
                                        "method": "POST",
                                        "payload": {"confirm": True},
                                    }
                                },
                            },
                        ],
                    },
                ],
            },
        ],
    },
}

_runtime_models: dict[str, Any] = dict(DEMO_UI_SCHEMA.get("models", {}))
_event_history: list[dict[str, Any]] = []
_live_schema: Optional[dict[str, Any]] = None
_schema_version: int = 0


class UIEventRequest(BaseModel):
    nodeId: str = Field(..., alias="nodeId")
    type: str
    event: str
    action: str
    endpoint: Optional[str] = None
    method: Optional[str] = None
    timestamp: str
    payload: Optional[dict[str, Any]] = None
    modelKey: Optional[str] = None
    modelValue: Optional[Any] = None

    model_config = {"populate_by_name": True}


def seed_ide_runtime_models(file_tree: Optional[list] = None) -> None:
    """启动或刷新时注入 IDE 文件树等运行时模型。"""
    if file_tree is not None:
        _runtime_models["ide_file_tree"] = file_tree


def set_live_ui_schema(document: dict[str, Any]) -> int:
    """由 Agent Factory 热推送最新 UI Schema，返回递增版本号供前端刷新。"""
    global _live_schema, _schema_version, _runtime_models
    _live_schema = document
    _schema_version += 1
    models = document.get("models")
    if isinstance(models, dict):
        _runtime_models.update(models)
    logger.info("Live UI schema updated to version %d", _schema_version)
    return _schema_version


def get_schema_version() -> int:
    return _schema_version


def peek_live_schema() -> Optional[dict[str, Any]]:
    return copy.deepcopy(_live_schema) if _live_schema is not None else None


def get_ui_schema_document() -> dict[str, Any]:
    from backend.engine_shell import get_active_shell_document, get_shell_mode

    base = get_active_shell_document()
    try:
        from backend.factory.schema_normalizer import normalize_ui_schema_document

        doc = normalize_ui_schema_document(base)
    except Exception:
        doc = dict(base) if isinstance(base, dict) else dict(DEMO_UI_SCHEMA)
        if "root" not in doc and isinstance(base, dict):
            doc = dict(DEMO_UI_SCHEMA)
    doc["models"] = {**dict(doc.get("models") or {}), **_runtime_models}
    doc["schemaVersion"] = _schema_version
    doc["shellMode"] = get_shell_mode()
    injected = _runtime_models.get("injected_modules")
    if isinstance(injected, list) and get_shell_mode() == "ide":
        list_node = _find_node_by_id(doc["root"], "module-list")
        if list_node is not None:
            props = dict(list_node.get("props") or {})
            props["items"] = injected
            list_node["props"] = props
    return doc


def _find_node_by_id(node: dict[str, Any], node_id: str) -> Optional[dict[str, Any]]:
    if node.get("id") == node_id:
        return node
    for child in node.get("children") or []:
        found = _find_node_by_id(child, node_id)
        if found is not None:
            return found
    return None


def handle_ui_event(body: UIEventRequest) -> dict[str, Any]:
    global _runtime_models, _event_history

    record = {
        "received_at": datetime.now(timezone.utc).isoformat(),
        "request": body.model_dump(by_alias=True),
    }
    _event_history.append(record)
    if len(_event_history) > 100:
        _event_history = _event_history[-100:]

    if body.modelKey is not None:
        _runtime_models[body.modelKey] = body.modelValue

    message = f"事件已处理: {body.action}"
    data: dict[str, Any] = {"history_size": len(_event_history)}

    if body.action == "select_evolved_module":
        extra = body.payload or {}
        item_id = extra.get("itemId", "unknown")
        _runtime_models["selected_module"] = {
            "id": item_id,
            "title": extra.get("title"),
            "value": extra.get("value"),
        }
        message = f"已选中模块: {item_id}"

    elif body.action == "sync_evolution_script":
        script = body.modelValue
        if isinstance(script, str):
            _runtime_models["evolution_script"] = script
            data["chars"] = len(script)
            message = f"脚本已同步 ({len(script)} 字符)"

    elif body.action == "submit_evolution_script":
        script = _runtime_models.get("evolution_script", "")
        data["preview"] = str(script)[:120]
        message = "脚本已提交至后端（待进化管线处理）"

    elif body.action in ("probe_health", "reload_ui_schema", "fetch_evolution_status"):
        message = f"前端已通过 endpoint 触发 {body.action}，后端已记录"

    elif body.action == "fetch_injected_modules":
        _runtime_models["injected_modules"] = body.payload or []
        message = "模块列表已更新"

    elif body.action == "ide_refresh_tree":
        from backend.sandbox_fs import list_file_tree

        tree = list_file_tree()
        _runtime_models["ide_file_tree"] = tree
        data["count"] = len(tree)
        message = "文件树已刷新"

    elif body.action == "ide_save_file":
        from backend.sandbox_fs import write_text_file

        path = str(_runtime_models.get("ide_active_file") or "").strip()
        content = _runtime_models.get("ide_editor_content")
        if not path:
            return {
                "ok": False,
                "action": body.action,
                "message": "请先在文件树中选择要保存的文件",
            }
        if not isinstance(content, str):
            content = str(content)
        result = write_text_file(path, content)
        data.update(result)
        message = f"已保存 {result['path']}"

    elif body.action in ("engine_shell_ide", "engine_shell_product"):
        from backend.engine_shell import set_shell_mode

        mode = "product" if body.action == "engine_shell_product" else "ide"
        if body.payload and body.payload.get("mode") in ("ide", "product"):
            mode = body.payload["mode"]
        switch = set_shell_mode(mode)
        data.update(switch)
        message = switch.get("message", "壳层已切换")
        if not switch.get("ok", True):
            return {"ok": False, "action": body.action, "message": message, "data": data}

    logger.info(
        "UI event action=%s node=%s type=%s event=%s",
        body.action,
        body.nodeId,
        body.type,
        body.event,
    )

    return {
        "ok": True,
        "action": body.action,
        "message": message,
        "data": data,
    }


def get_event_history() -> list[dict[str, Any]]:
    return list(_event_history)
