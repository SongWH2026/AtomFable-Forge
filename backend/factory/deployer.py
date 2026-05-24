"""热部署：router 注入 + UI Schema 推送。"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI

from backend.evolution_snapshots import get_snapshot_manager
from backend.factory.schema_normalizer import normalize_ui_schema_document
from backend.router_manager import RouterManager
from backend.engine_shell import get_shell_mode, store_product_schema
from backend.ui_protocol import get_schema_version, set_live_ui_schema

logger = logging.getLogger("genesis.factory.deployer")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
EVOLVED_ARTIFACTS_DIR = _PROJECT_ROOT / "app_sandbox" / "evolved"
MODULES_DIR = _PROJECT_ROOT / "app_sandbox" / "modules"


@dataclass
class DeployResult:
    success: bool
    module_id: str
    module_path: str
    ui_schema_path: str
    schema_version: int
    injection: dict[str, Any]
    message: str
    pre_snapshot_id: str = ""
    post_snapshot_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "module_id": self.module_id,
            "module_path": self.module_path,
            "ui_schema_path": self.ui_schema_path,
            "schema_version": self.schema_version,
            "injection": self.injection,
            "message": self.message,
            "pre_snapshot_id": self.pre_snapshot_id,
            "post_snapshot_id": self.post_snapshot_id,
        }


class HotDeployer:
    def __init__(self, app: FastAPI, router_manager: RouterManager) -> None:
        self.app = app
        self.router_manager = router_manager
        EVOLVED_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        MODULES_DIR.mkdir(parents=True, exist_ok=True)

    def deploy(
        self,
        module_id: str,
        backend_logic: str,
        ui_schema: dict[str, Any],
        *,
        run_id: Optional[str] = None,
    ) -> DeployResult:
        safe_id = "".join(c if c.isalnum() or c == "_" else "_" for c in module_id)
        module_path = MODULES_DIR / f"{safe_id}.py"
        ui_path = EVOLVED_ARTIFACTS_DIR / f"{safe_id}_UI_Schema.json"

        snapshots = get_snapshot_manager()
        pre_snapshot_id = snapshots.capture_pre_deploy(
            safe_id, label="pre_deploy", run_id=run_id
        )

        normalized_schema = normalize_ui_schema_document(
            ui_schema,
            default_title=f"Genesis · {safe_id}",
        )

        module_path.write_text(backend_logic, encoding="utf-8")
        ui_path.write_text(
            json.dumps(normalized_schema, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        injection = self.router_manager.inject_new_route(module_path)
        if not injection.success:
            failure = injection.failure
            return DeployResult(
                success=False,
                module_id=safe_id,
                module_path=str(module_path),
                ui_schema_path=str(ui_path),
                schema_version=0,
                injection=injection.to_dict(),
                message=failure.message if failure else "路由注入失败",
                pre_snapshot_id=pre_snapshot_id,
            )

        post_snapshot_id = snapshots.mark_deploy_success(
            pre_snapshot_id,
            post_module_path=module_path,
            post_ui_path=ui_path,
            run_id=run_id,
        )

        store_product_schema(normalized_schema)
        if get_shell_mode() == "product":
            schema_version = set_live_ui_schema(normalized_schema)
            deploy_message = "热部署完成：路由已注入，已全屏展示进化产物"
        else:
            schema_version = get_schema_version()
            deploy_message = (
                "热部署完成：路由已注入，产物已登记。"
                "仍在 IDE 工作台，可点「全屏 · 进化产物」预览新界面。"
            )
        logger.info(
            "Hot deploy OK module=%s schema_version=%d routes=%d shell=%s",
            safe_id,
            schema_version,
            injection.routes_mounted,
            get_shell_mode(),
        )

        return DeployResult(
            success=True,
            module_id=safe_id,
            module_path=str(module_path),
            ui_schema_path=str(ui_path),
            schema_version=schema_version,
            injection=injection.to_dict(),
            message=deploy_message,
            pre_snapshot_id=pre_snapshot_id,
            post_snapshot_id=post_snapshot_id,
        )
