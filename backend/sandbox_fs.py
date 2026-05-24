"""app_sandbox 内安全文件读写（引擎 IDE 与进化产物统一数据区）。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, List, Optional, Union

logger = logging.getLogger("genesis.sandbox_fs")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
SANDBOX_ROOT = (_PROJECT_ROOT / "app_sandbox").resolve()

PathLike = Union[str, Path]

IGNORE_DIRS = {".git", "__pycache__", ".venv", "node_modules", ".genesis"}
IGNORE_FILES = {".ds_store"}


def ensure_sandbox() -> Path:
    SANDBOX_ROOT.mkdir(parents=True, exist_ok=True)
    return SANDBOX_ROOT


def resolve_sandbox_path(relative_path: str = "") -> Path:
    """解析相对路径并强制落在 app_sandbox 内。"""
    ensure_sandbox()
    raw = Path(relative_path) if relative_path else Path(".")
    if raw.is_absolute():
        candidate = raw.resolve()
    else:
        candidate = (SANDBOX_ROOT / raw).resolve()

    try:
        candidate.relative_to(SANDBOX_ROOT)
    except ValueError as exc:
        raise PermissionError(f"路径越界 app_sandbox: {relative_path}") from exc

    return candidate


def list_file_tree(max_depth: int = 8) -> List[dict[str, Any]]:
    """返回文件树节点列表，供 FileTree 组件渲染。"""
    ensure_sandbox()
    nodes: List[dict[str, Any]] = []

    def walk(directory: Path, depth: int) -> List[dict[str, Any]]:
        if depth > max_depth:
            return []
        children: List[dict[str, Any]] = []
        try:
            entries = sorted(
                directory.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
        except OSError:
            return []

        for entry in entries:
            if entry.name in IGNORE_FILES:
                continue
            if entry.is_dir() and entry.name in IGNORE_DIRS:
                continue

            rel = entry.relative_to(SANDBOX_ROOT).as_posix()
            if entry.is_dir():
                children.append(
                    {
                        "id": rel,
                        "name": entry.name,
                        "type": "directory",
                        "path": rel,
                        "children": walk(entry, depth + 1),
                    }
                )
            else:
                children.append(
                    {
                        "id": rel,
                        "name": entry.name,
                        "type": "file",
                        "path": rel,
                    }
                )
        return children

    for top in sorted(SANDBOX_ROOT.iterdir(), key=lambda p: p.name.lower()):
        if top.name in IGNORE_DIRS or top.name in IGNORE_FILES:
            continue
        rel = top.relative_to(SANDBOX_ROOT).as_posix()
        if top.is_dir():
            nodes.append(
                {
                    "id": rel,
                    "name": top.name,
                    "type": "directory",
                    "path": rel,
                    "children": walk(top, 1),
                }
            )
        else:
            nodes.append(
                {
                    "id": rel,
                    "name": top.name,
                    "type": "file",
                    "path": rel,
                }
            )

    return nodes


def read_text_file(relative_path: str) -> dict[str, Any]:
    path = resolve_sandbox_path(relative_path)
    if not path.is_file():
        raise FileNotFoundError(f"不是文件或不存在: {relative_path}")
    content = path.read_text(encoding="utf-8")
    return {
        "path": path.relative_to(SANDBOX_ROOT).as_posix(),
        "content": content,
        "size": path.stat().st_size,
    }


def write_text_file(relative_path: str, content: str) -> dict[str, Any]:
    path = resolve_sandbox_path(relative_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    logger.info("Sandbox file saved: %s", path)
    return {
        "path": path.relative_to(SANDBOX_ROOT).as_posix(),
        "size": path.stat().st_size,
        "saved": True,
    }
