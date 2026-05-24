"""快照 / 流水线产物文本 diff（P1 DiffView）。"""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any, Optional

from backend.evolution_snapshots import SNAPSHOTS_DIR

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _read_snapshot_file(snapshot_id: str, filename: str) -> Optional[str]:
    path = SNAPSHOTS_DIR / snapshot_id / filename
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def unified_diff_text(
    before: Optional[str],
    after: Optional[str],
    *,
    from_label: str = "before",
    to_label: str = "after",
    path: str = "file",
) -> str:
    before_lines = (before or "").splitlines(keepends=True)
    after_lines = (after or "").splitlines(keepends=True)
    if before_lines == after_lines:
        return f"--- {from_label}\n+++ {to_label}\n（无变化）\n"
    return "".join(
        difflib.unified_diff(
            before_lines,
            after_lines,
            fromfile=f"{path} ({from_label})",
            tofile=f"{path} ({to_label})",
            lineterm="",
        )
    )


def diff_snapshots(
    pre_snapshot_id: Optional[str],
    post_snapshot_id: Optional[str],
) -> dict[str, Any]:
    """对比两个快照的 module.py 与 ui_schema.json。"""
    module_before = (
        _read_snapshot_file(pre_snapshot_id, "module.py") if pre_snapshot_id else None
    )
    module_after = (
        _read_snapshot_file(post_snapshot_id, "module.py") if post_snapshot_id else None
    )
    ui_before = (
        _read_snapshot_file(pre_snapshot_id, "ui_schema.json")
        if pre_snapshot_id
        else None
    )
    ui_after = (
        _read_snapshot_file(post_snapshot_id, "ui_schema.json")
        if post_snapshot_id
        else None
    )

    return {
        "pre_snapshot_id": pre_snapshot_id,
        "post_snapshot_id": post_snapshot_id,
        "module_diff": unified_diff_text(
            module_before,
            module_after,
            from_label=pre_snapshot_id or "empty",
            to_label=post_snapshot_id or "empty",
            path="module.py",
        ),
        "ui_schema_diff": unified_diff_text(
            ui_before,
            ui_after,
            from_label=pre_snapshot_id or "empty",
            to_label=post_snapshot_id or "empty",
            path="ui_schema.json",
        ),
        "has_module_change": (module_before or "") != (module_after or ""),
        "has_ui_change": (ui_before or "") != (ui_after or ""),
    }
