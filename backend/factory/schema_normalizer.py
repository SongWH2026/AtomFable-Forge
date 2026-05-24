"""
将 LLM 输出的各种 UI Schema 变体规范化为 Genesis SchemaRenderer 可识别的文档结构。
"""

from __future__ import annotations

import copy
from typing import Any


ALLOWED_TYPES = {
    "SystemContainer",
    "ActionButton",
    "DataList",
    "MonacoBox",
    "FileTree",
    "EvolutionConsole",
    "LogStream",
    "DiffView",
}


def _normalize_node(raw: dict[str, Any]) -> dict[str, Any]:
    node = copy.deepcopy(raw)

    if "type" not in node and "component" in node:
        node["type"] = node.pop("component")

    props = node.pop("props", None)
    properties = node.pop("properties", None)
    if props is None and properties is not None:
        props = properties
    if isinstance(props, dict):
        node["props"] = props

    events = node.get("events")
    if events is None and isinstance(props, dict) and "events" in props:
        node["events"] = props.pop("events")

    if node.get("type") not in ALLOWED_TYPES:
        node["type"] = "SystemContainer"

    children = node.get("children")
    if isinstance(children, list):
        node["children"] = [_normalize_node(c) for c in children if isinstance(c, dict)]

    if node.get("type") == "MonacoBox" and "modelKey" not in node:
        node_id = node.get("id", "editor")
        node["modelKey"] = str(node_id).replace("-", "_") + "_model"
        props_dict = node.setdefault("props", {})
        if "language" not in props_dict:
            props_dict["language"] = "python"
        if "height" not in props_dict:
            props_dict["height"] = "200px"

    if node.get("type") == "DataList":
        props_dict = node.setdefault("props", {})
        if "items" not in props_dict:
            props_dict["items"] = []
        data_source = props_dict.pop("dataSource", None)
        if data_source and not props_dict.get("items"):
            props_dict["items"] = [
                {
                    "id": "1",
                    "title": str(data_source),
                    "subtitle": "等待计算结果",
                    "value": "—",
                }
            ]

    if node.get("type") == "ActionButton":
        props_dict = node.setdefault("props", {})
        if "label" not in props_dict:
            props_dict["label"] = "执行"
        if not node.get("events") and not props_dict.get("events"):
            node["events"] = {
                "click": {
                    "action": "button_click",
                    "method": "POST",
                    "payload": {"nodeId": node.get("id")},
                }
            }

    return node


def normalize_ui_schema_document(
    raw: Any,
    *,
    default_title: str = "Genesis · 进化界面",
    default_version: str = "1.0.0",
) -> dict[str, Any]:
    """
    统一为:
    {
      "version": "...",
      "title": "...",
      "models": {},
      "root": { "id", "type", "props", "children", ... }
    }
    """
    if not isinstance(raw, dict):
        raise ValueError("ui_schema 必须是 JSON 对象")

    data = copy.deepcopy(raw)
    models = data.pop("models", None)
    if not isinstance(models, dict):
        models = {}

    version = data.get("version") or default_version
    title = data.get("title") or default_title

    root = data.get("root")
    if isinstance(root, dict):
        root_node = _normalize_node(root)
    elif data.get("type") in ALLOWED_TYPES:
        root_node = _normalize_node(data)
    else:
        root_node = {
            "id": "root",
            "type": "SystemContainer",
            "props": {
                "title": title,
                "subtitle": "已由 Schema 规范化器自动包装",
                "layout": "flex",
                "direction": "column",
                "gap": "md",
                "variant": "glass",
                "padding": "lg",
            },
            "children": [],
        }
        for key, value in data.items():
            if key in ("version", "title", "schemaVersion", "models"):
                continue
            if isinstance(value, dict) and value.get("type") in ALLOWED_TYPES:
                root_node["children"].append(_normalize_node(value))

    if not root_node.get("id"):
        root_node["id"] = "root"
    if root_node.get("type") not in ALLOWED_TYPES:
        root_node["type"] = "SystemContainer"

    return {
        "version": str(version),
        "title": str(title),
        "models": models,
        "root": root_node,
    }
