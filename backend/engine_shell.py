"""
Genesis Engine Shell — 引擎内置工作台（阶段五：Genesis IDE）。

引擎通用能力（产品落地前即具备）：
  - IDE 工作台：沙箱文件树 + Monaco + 自进化指令台（对接赛博 CEO 流水线）
  - 进化产物全屏：Coder 交付的 UI Schema 可切换为整窗产品模式
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Literal

from backend.ui_protocol import get_schema_version, set_live_ui_schema

logger = logging.getLogger("genesis.engine_shell")

ShellMode = Literal["ide", "product"]

_shell_mode: ShellMode = "ide"
_product_schema: dict[str, Any] | None = None

GENESIS_IDE_SCHEMA: dict[str, Any] = {
    "version": "2.0.0",
    "title": "Genesis IDE · 元始智能编辑器",
    "models": {
        "ide_active_file": "",
        "ide_editor_content": (
            "# Genesis IDE\n"
            "# 引擎工作台：在左侧选择 app_sandbox/ 内的文件\n"
            "# 右侧输入大白话需求，触发赛博 CEO 流水线继续进化\n"
        ),
        "ide_evolution_requirement": (
            "公司全员听令：在 app_sandbox/modules/ 下继续进化新能力，"
            "并生成可热加载的 FastAPI 路由与 UI Schema。"
        ),
        "ide_evolution_log": "就绪。输入需求后点击「启动进化」。",
        "ide_last_run_id": "",
        "ide_diff_summary": "",
        "ide_file_tree": [],
    },
    "root": {
        "id": "ide-root",
        "type": "SystemContainer",
        "props": {
            "title": "Genesis IDE",
            "subtitle": "引擎内置工作台 · 像 Cursor 一样在沙箱内读写与进化",
            "layout": "flex",
            "direction": "column",
            "gap": "sm",
            "padding": "none",
            "variant": "glass",
        },
        "children": [
            {
                "id": "ide-toolbar",
                "type": "SystemContainer",
                "props": {
                    "layout": "flex",
                    "direction": "row",
                    "gap": "sm",
                    "padding": "sm",
                    "variant": "outline",
                },
                "children": [
                    {
                        "id": "btn-save",
                        "type": "ActionButton",
                        "props": {
                            "label": "保存文件",
                            "variant": "neon",
                            "icon": "💾",
                        },
                        "events": {
                            "click": {
                                "action": "ide_save_file",
                                "method": "POST",
                            }
                        },
                    },
                    {
                        "id": "btn-refresh-tree",
                        "type": "ActionButton",
                        "props": {
                            "label": "刷新文件树",
                            "variant": "ghost",
                            "icon": "⟳",
                        },
                        "events": {
                            "click": {
                                "action": "ide_refresh_tree",
                                "method": "GET",
                                "endpoint": "/genesis/ide/files",
                            }
                        },
                    },
                    {
                        "id": "btn-open-product",
                        "type": "ActionButton",
                        "props": {
                            "label": "全屏 · 进化产物",
                            "variant": "primary",
                            "icon": "◆",
                        },
                        "events": {
                            "click": {
                                "action": "engine_shell_product",
                                "method": "POST",
                                "endpoint": "/genesis/engine/shell",
                                "payload": {"mode": "product"},
                            }
                        },
                    },
                    {
                        "id": "btn-back-ide",
                        "type": "ActionButton",
                        "props": {
                            "label": "返回 IDE",
                            "variant": "ghost",
                            "icon": "⌂",
                        },
                        "events": {
                            "click": {
                                "action": "engine_shell_ide",
                                "method": "POST",
                                "endpoint": "/genesis/engine/shell",
                                "payload": {"mode": "ide"},
                            }
                        },
                    },
                ],
            },
            {
                "id": "ide-workspace",
                "type": "SystemContainer",
                "props": {
                    "layout": "grid",
                    "columns": 3,
                    "gap": "md",
                    "padding": "md",
                    "variant": "panel",
                },
                "children": [
                    {
                        "id": "ide-file-tree",
                        "type": "FileTree",
                        "props": {
                            "title": "app_sandbox",
                            "modelKey": "ide_file_tree",
                        },
                    },
                    {
                        "id": "ide-monaco",
                        "type": "MonacoBox",
                        "modelKey": "ide_editor_content",
                        "props": {
                            "title": "ide_active_file",
                            "language": "python",
                            "height": "72vh",
                            "minimap": True,
                        },
                    },
                    {
                        "id": "ide-right-stack",
                        "type": "SystemContainer",
                        "props": {
                            "layout": "flex",
                            "direction": "column",
                            "gap": "sm",
                            "padding": "none",
                            "variant": "outline",
                        },
                        "children": [
                            {
                                "id": "ide-evolution-console",
                                "type": "EvolutionConsole",
                                "props": {
                                    "title": "自进化指令台",
                                    "requirementKey": "ide_evolution_requirement",
                                    "logKey": "ide_evolution_log",
                                },
                                "events": {
                                    "submit": {
                                        "action": "trigger_inner_evolution",
                                        "method": "POST",
                                        "endpoint": "/genesis/ide/evolve",
                                    }
                                },
                            },
                            {
                                "id": "ide-log-stream",
                                "type": "LogStream",
                                "props": {
                                    "title": "流水线日志",
                                    "runIdModelKey": "ide_last_run_id",
                                    "modelKey": "ide_evolution_log",
                                },
                            },
                            {
                                "id": "ide-diff-view",
                                "type": "DiffView",
                                "props": {
                                    "title": "进化 Diff",
                                    "runIdModelKey": "ide_last_run_id",
                                    "diffModelKey": "ide_diff_summary",
                                },
                            },
                        ],
                    },
                ],
            },
        ],
    },
}


def get_shell_mode() -> ShellMode:
    return _shell_mode


def set_shell_mode(mode: ShellMode) -> dict[str, Any]:
    global _shell_mode
    _shell_mode = mode
    if mode == "ide":
        version = set_live_ui_schema(copy.deepcopy(GENESIS_IDE_SCHEMA))
        return {"mode": "ide", "schemaVersion": version, "message": "已切换至 Genesis IDE 工作台"}
    if _product_schema is None:
        return {
            "mode": "product",
            "schemaVersion": get_schema_version(),
            "message": "尚无进化产物，请先在 IDE 指令台运行自进化流水线",
            "ok": False,
        }
    version = set_live_ui_schema(copy.deepcopy(_product_schema))
    return {"mode": "product", "schemaVersion": version, "message": "已全屏展示进化产物"}


def store_product_schema(document: dict[str, Any]) -> None:
    """流水线成功后登记进化产物，供「全屏 · 进化产物」切换。"""
    global _product_schema
    _product_schema = copy.deepcopy(document)
    logger.info("Product schema stored for shell switch")


def bootstrap_default_shell() -> int:
    """引擎启动时默认进入 IDE 工作台（除非已有 product 模式）。"""
    from backend.sandbox_fs import list_file_tree
    from backend.ui_protocol import seed_ide_runtime_models

    seed_ide_runtime_models(list_file_tree())
    if _shell_mode == "ide":
        doc = copy.deepcopy(GENESIS_IDE_SCHEMA)
        doc.setdefault("models", {})["ide_file_tree"] = list_file_tree()
        return set_live_ui_schema(doc)
    return get_schema_version()


def get_active_shell_document() -> dict[str, Any]:
    from backend.ui_protocol import peek_live_schema

    if _shell_mode == "product" and _product_schema:
        doc = copy.deepcopy(_product_schema)
        doc["shellMode"] = "product"
        return doc

    base = peek_live_schema() or GENESIS_IDE_SCHEMA
    doc = copy.deepcopy(base)
    doc["shellMode"] = "ide"
    return doc
