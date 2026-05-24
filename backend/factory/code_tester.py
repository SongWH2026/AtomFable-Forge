"""在隔离环境中试运行 Coder 生成的 backend_logic.py。"""

from __future__ import annotations

import ast
import importlib.util
import logging
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Tuple

logger = logging.getLogger("genesis.factory.code_tester")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_VENV_PYTHON = (
    _PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
    if sys.platform == "win32"
    else _PROJECT_ROOT / ".venv" / "bin" / "python"
)


@dataclass
class CodeTestResult:
    passed: bool
    phase: str
    message: str
    traceback: str = ""
    routes: List[str] = None

    def __post_init__(self) -> None:
        if self.routes is None:
            self.routes = []

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "phase": self.phase,
            "message": self.message,
            "traceback": self.traceback,
            "routes": self.routes,
        }


class CodeTester:
    """对生成的 Python 模块执行语法、导入与 FastAPI 路由探测。"""

    def validate_python_source(self, source: str) -> CodeTestResult:
        try:
            ast.parse(source)
            return CodeTestResult(
                passed=True,
                phase="syntax",
                message="语法检查通过",
            )
        except SyntaxError as exc:
            return CodeTestResult(
                passed=False,
                phase="syntax",
                message=str(exc),
                traceback="".join(
                    traceback.format_exception(type(exc), exc, exc.__traceback__)
                ),
            )

    def run_full_test(
        self,
        source: str,
        module_path: Path,
        *,
        smoke_get_path: Optional[str] = None,
    ) -> CodeTestResult:
        syntax = self.validate_python_source(source)
        if not syntax.passed:
            return syntax
        module_path.parent.mkdir(parents=True, exist_ok=True)
        module_path.write_text(source, encoding="utf-8")
        return self.test_module_file(module_path, smoke_get_path=smoke_get_path)

    def test_module_file(
        self,
        module_path: Path,
        *,
        smoke_get_path: Optional[str] = None,
    ) -> CodeTestResult:
        if not module_path.is_file():
            return CodeTestResult(
                passed=False,
                phase="filesystem",
                message=f"模块文件不存在: {module_path}",
            )

        source = module_path.read_text(encoding="utf-8")
        syntax = self.validate_python_source(source)
        if not syntax.passed:
            return syntax

        module_name = f"genesis_test_{module_path.stem}_{abs(hash(module_path)) % 10**8}"

        try:
            spec = importlib.util.spec_from_file_location(module_name, module_path)
            if spec is None or spec.loader is None:
                return CodeTestResult(
                    passed=False,
                    phase="import",
                    message="无法创建 module spec",
                )

            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        except Exception as exc:
            if module_name in sys.modules:
                del sys.modules[module_name]
            return CodeTestResult(
                passed=False,
                phase="import",
                message=str(exc),
                traceback="".join(
                    traceback.format_exception(type(exc), exc, exc.__traceback__)
                ),
            )

        router = getattr(module, "router", None)
        if router is None:
            if module_name in sys.modules:
                del sys.modules[module_name]
            return CodeTestResult(
                passed=False,
                phase="contract",
                message="模块必须导出 APIRouter 实例: router",
            )

        routes: List[str] = []
        try:
            from fastapi import FastAPI
            from fastapi.testclient import TestClient

            probe_app = FastAPI()
            probe_app.include_router(router)
            client = TestClient(probe_app)

            for route in probe_app.routes:
                path = getattr(route, "path", None)
                methods = getattr(route, "methods", None)
                if path and methods:
                    for method in methods:
                        if method in ("GET", "POST"):
                            routes.append(f"{method} {path}")

            test_path = smoke_get_path
            if not test_path:
                get_paths = [r for r in routes if r.startswith("GET ")]
                if get_paths:
                    test_path = get_paths[0].replace("GET ", "", 1)
            if test_path:
                response = client.get(test_path)
                if response.status_code >= 500:
                    raise RuntimeError(
                        f"探测 {test_path} 返回 {response.status_code}: {response.text[:300]}"
                    )
        except Exception as exc:
            if module_name in sys.modules:
                del sys.modules[module_name]
            return CodeTestResult(
                passed=False,
                phase="runtime",
                message=str(exc),
                traceback="".join(
                    traceback.format_exception(type(exc), exc, exc.__traceback__)
                ),
                routes=routes,
            )

        if module_name in sys.modules:
            del sys.modules[module_name]

        logger.info("Code test passed for %s routes=%s", module_path, routes)
        return CodeTestResult(
            passed=True,
            phase="runtime",
            message="导入与路由 smoke 探测通过",
            routes=routes,
        )
