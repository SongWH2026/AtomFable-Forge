"""
进化快照与回滚 — P0 可信进化。

每次热部署前保存目标模块的 modules/*.py 与 evolved/*_UI_Schema.json；
部署成功后登记为 stable；支持按 snapshot_id 回滚文件并重新注入路由。
"""

from __future__ import annotations

import json
import logging
import shutil
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional

logger = logging.getLogger("genesis.snapshots")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
SANDBOX_ROOT = _PROJECT_ROOT / "app_sandbox"
SNAPSHOTS_DIR = SANDBOX_ROOT / ".genesis" / "snapshots"
INDEX_PATH = SNAPSHOTS_DIR / "index.json"
STABLE_PATH = SANDBOX_ROOT / ".genesis" / "stable.json"
MODULES_DIR = SANDBOX_ROOT / "modules"
EVOLVED_DIR = SANDBOX_ROOT / "evolved"


@dataclass
class SnapshotMeta:
    snapshot_id: str
    created_at: str
    module_id: str
    label: str
    module_file: Optional[str]
    ui_schema_file: Optional[str]
    run_id: Optional[str] = None
    deploy_success: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SnapshotManager:
    def __init__(self) -> None:
        SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        MODULES_DIR.mkdir(parents=True, exist_ok=True)
        EVOLVED_DIR.mkdir(parents=True, exist_ok=True)
        if not INDEX_PATH.is_file():
            self._write_index([])

    def capture_pre_deploy(
        self,
        module_id: str,
        *,
        label: str = "pre_deploy",
        run_id: Optional[str] = None,
    ) -> str:
        """
        在覆盖写入前抓取当前模块状态（若文件不存在则建空快照目录仅作记录）。
        返回 snapshot_id。
        """
        snapshot_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
        dest = SNAPSHOTS_DIR / snapshot_id
        dest.mkdir(parents=True, exist_ok=True)

        safe_id = self._safe_module_id(module_id)
        module_src = MODULES_DIR / f"{safe_id}.py"
        ui_src = EVOLVED_DIR / f"{safe_id}_UI_Schema.json"

        module_rel: Optional[str] = None
        ui_rel: Optional[str] = None

        if module_src.is_file():
            module_rel = "module.py"
            shutil.copy2(module_src, dest / module_rel)
        if ui_src.is_file():
            ui_rel = "ui_schema.json"
            shutil.copy2(ui_src, dest / ui_rel)

        meta = SnapshotMeta(
            snapshot_id=snapshot_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            module_id=safe_id,
            label=label,
            module_file=module_rel,
            ui_schema_file=ui_rel,
            run_id=run_id,
            deploy_success=False,
        )
        (dest / "meta.json").write_text(
            json.dumps(meta.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._append_index(meta)
        logger.info("Pre-deploy snapshot %s for module %s", snapshot_id, safe_id)
        return snapshot_id

    def mark_deploy_success(
        self,
        snapshot_id: str,
        *,
        post_module_path: Path,
        post_ui_path: Path,
        run_id: Optional[str] = None,
    ) -> str:
        """
        部署成功后：将部署后的文件再存一份 post 快照，并更新 stable 指针。
        返回 post_snapshot_id。
        """
        post_id = f"{snapshot_id}_post"
        dest = SNAPSHOTS_DIR / post_id
        dest.mkdir(parents=True, exist_ok=True)

        safe_id = self._read_meta(snapshot_id).module_id if self._meta_exists(snapshot_id) else "unknown"

        if post_module_path.is_file():
            shutil.copy2(post_module_path, dest / "module.py")
        if post_ui_path.is_file():
            shutil.copy2(post_ui_path, dest / "ui_schema.json")

        meta = SnapshotMeta(
            snapshot_id=post_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            module_id=safe_id,
            label="post_deploy",
            module_file="module.py" if (dest / "module.py").is_file() else None,
            ui_schema_file="ui_schema.json" if (dest / "ui_schema.json").is_file() else None,
            run_id=run_id,
            deploy_success=True,
        )
        (dest / "meta.json").write_text(
            json.dumps(meta.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._append_index(meta)
        self._set_stable(post_id, safe_id)
        self._mark_pre_deploy(snapshot_id, deploy_success=True)
        return post_id

    def rollback(self, snapshot_id: str) -> dict[str, Any]:
        """从快照恢复文件到沙箱，返回恢复路径（不自动 inject，由调用方注入）。"""
        dest_dir = SNAPSHOTS_DIR / snapshot_id
        if not dest_dir.is_dir():
            raise FileNotFoundError(f"快照不存在: {snapshot_id}")

        meta = self._read_meta(snapshot_id)
        safe_id = meta.module_id
        module_dst = MODULES_DIR / f"{safe_id}.py"
        ui_dst = EVOLVED_DIR / f"{safe_id}_UI_Schema.json"

        restored: List[str] = []

        module_snap = dest_dir / "module.py"
        ui_snap = dest_dir / "ui_schema.json"

        if module_snap.is_file():
            shutil.copy2(module_snap, module_dst)
            restored.append(str(module_dst))
        elif module_dst.is_file():
            module_dst.unlink()
            restored.append(f"(deleted {module_dst})")

        if ui_snap.is_file():
            shutil.copy2(ui_snap, ui_dst)
            restored.append(str(ui_dst))
        elif ui_dst.is_file():
            ui_dst.unlink()
            restored.append(f"(deleted {ui_dst})")

        self._set_stable(snapshot_id, safe_id)
        logger.info("Rolled back to snapshot %s module=%s", snapshot_id, safe_id)
        return {
            "snapshot_id": snapshot_id,
            "module_id": safe_id,
            "restored": restored,
            "module_path": str(module_dst) if module_dst.is_file() else None,
            "ui_schema_path": str(ui_dst) if ui_dst.is_file() else None,
        }

    def get_stable_snapshot_id(self) -> Optional[str]:
        if not STABLE_PATH.is_file():
            return None
        try:
            data = json.loads(STABLE_PATH.read_text(encoding="utf-8"))
            return data.get("snapshot_id")
        except json.JSONDecodeError:
            return None

    def list_snapshots(self, limit: int = 50) -> List[dict[str, Any]]:
        index = self._read_index()
        stable = self.get_stable_snapshot_id()
        items = sorted(index, key=lambda x: x.get("created_at", ""), reverse=True)
        out = []
        for item in items[:limit]:
            row = dict(item)
            row["is_stable"] = row.get("snapshot_id") == stable
            out.append(row)
        return out

    def load_ui_schema_from_snapshot(self, snapshot_id: str) -> Optional[dict[str, Any]]:
        path = SNAPSHOTS_DIR / snapshot_id / "ui_schema.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def _safe_module_id(self, module_id: str) -> str:
        return "".join(c if c.isalnum() or c == "_" else "_" for c in module_id)

    def _meta_exists(self, snapshot_id: str) -> bool:
        return (SNAPSHOTS_DIR / snapshot_id / "meta.json").is_file()

    def _read_meta(self, snapshot_id: str) -> SnapshotMeta:
        path = SNAPSHOTS_DIR / snapshot_id / "meta.json"
        if not path.is_file():
            raise FileNotFoundError(f"快照 meta 不存在: {snapshot_id}")
        data = json.loads(path.read_text(encoding="utf-8"))
        return SnapshotMeta(**{k: data[k] for k in SnapshotMeta.__dataclass_fields__})

    def _read_index(self) -> List[dict[str, Any]]:
        if not INDEX_PATH.is_file():
            return []
        try:
            data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    def _write_index(self, items: List[dict[str, Any]]) -> None:
        INDEX_PATH.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _append_index(self, meta: SnapshotMeta) -> None:
        items = self._read_index()
        items.append(meta.to_dict())
        if len(items) > 200:
            items = items[-200:]
        self._write_index(items)

    def _mark_pre_deploy(self, snapshot_id: str, *, deploy_success: bool) -> None:
        items = self._read_index()
        for item in items:
            if item.get("snapshot_id") == snapshot_id:
                item["deploy_success"] = deploy_success
                break
        self._write_index(items)
        meta_path = SNAPSHOTS_DIR / snapshot_id / "meta.json"
        if meta_path.is_file():
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            data["deploy_success"] = deploy_success
            meta_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def _set_stable(self, snapshot_id: str, module_id: str) -> None:
        STABLE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STABLE_PATH.write_text(
            json.dumps(
                {
                    "snapshot_id": snapshot_id,
                    "module_id": module_id,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


_manager: Optional[SnapshotManager] = None


def get_snapshot_manager() -> SnapshotManager:
    global _manager
    if _manager is None:
        _manager = SnapshotManager()
    return _manager
