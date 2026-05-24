"""
UI Schema 契约校验 — P0：部署前拒绝明显非法的 Coder 输出。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional

from backend.factory.schema_normalizer import ALLOWED_TYPES

HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


@dataclass
class SchemaValidationResult:
    passed: bool
    errors: List[str]
    warnings: List[str]

    @property
    def message(self) -> str:
        if self.passed:
            return "UI Schema 契约校验通过"
        return "; ".join(self.errors[:5])

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "errors": self.errors,
            "warnings": self.warnings,
            "message": self.message,
        }


def validate_ui_schema_document(
    raw: Any,
    *,
    api_prefix: Optional[str] = None,
    strict_buttons: bool = True,
) -> SchemaValidationResult:
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(raw, dict):
        return SchemaValidationResult(False, ["ui_schema 必须是 JSON 对象"], [])

    if "properties" in raw and "root" not in raw:
        errors.append("禁止使用顶层 properties，请使用 root + props")

    root = raw.get("root")
    if not isinstance(root, dict):
        errors.append("缺少顶层 root 对象")
        return SchemaValidationResult(False, errors, warnings)

    _walk_node(root, path="root", errors=errors, warnings=warnings, strict_buttons=strict_buttons)

    if api_prefix and errors:
        pass
    elif api_prefix:
        _check_api_prefix_in_tree(root, api_prefix, warnings)

    return SchemaValidationResult(
        passed=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def _walk_node(
    node: dict[str, Any],
    *,
    path: str,
    errors: List[str],
    warnings: List[str],
    strict_buttons: bool,
) -> None:
    node_type = node.get("type") or node.get("component")
    if not node_type:
        errors.append(f"{path}: 缺少 type")
        return

    if node_type not in ALLOWED_TYPES:
        errors.append(f"{path}: 非法 type '{node_type}'，允许: {sorted(ALLOWED_TYPES)}")

    if node_type == "ActionButton" and strict_buttons:
        events = node.get("events") or {}
        click = events.get("click") if isinstance(events, dict) else None
        if not isinstance(click, dict):
            errors.append(f"{path}: ActionButton 必须包含 events.click")
        else:
            endpoint = click.get("endpoint")
            if not endpoint or not isinstance(endpoint, str):
                errors.append(f"{path}: ActionButton.events.click 必须包含 endpoint 字符串")
            else:
                method = (click.get("method") or "POST").upper()
                if method not in HTTP_METHODS:
                    warnings.append(f"{path}: 非常见 HTTP 方法 {method}")

    if node_type == "MonacoBox" and not node.get("modelKey"):
        errors.append(f"{path}: MonacoBox 必须包含 modelKey")

    children = node.get("children")
    if isinstance(children, list):
        for idx, child in enumerate(children):
            if isinstance(child, dict):
                _walk_node(
                    child,
                    path=f"{path}.children[{idx}]",
                    errors=errors,
                    warnings=warnings,
                    strict_buttons=strict_buttons,
                )


def _check_api_prefix_in_tree(
    node: dict[str, Any],
    api_prefix: str,
    warnings: List[str],
) -> None:
    events = node.get("events")
    if isinstance(events, dict):
        for binding in events.values():
            if isinstance(binding, dict):
                ep = binding.get("endpoint")
                if isinstance(ep, str) and ep.startswith("/evolved") and api_prefix not in ep:
                    warnings.append(
                        f"endpoint {ep} 与 CEO api_prefix {api_prefix} 不一致"
                    )
    for child in node.get("children") or []:
        if isinstance(child, dict):
            _check_api_prefix_in_tree(child, api_prefix, warnings)
