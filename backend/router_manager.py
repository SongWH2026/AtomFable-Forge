"""
Genesis Core — FastAPI 动态路由管理器。

在运行时通过 importlib 从 app_sandbox/modules/ 加载 AI 进化生成的新接口模块，
并使用 app.include_router 热挂载路由，无需重启 Uvicorn 进程。

进化模块约定（至少满足其一）：
  1. 导出 APIRouter 实例：router = APIRouter(prefix="/evolved/xxx", tags=[...])
  2. 导出 APIRouter 列表：routers = [router_a, router_b]
  3. 提供注册函数：def register(app: FastAPI) -> None

任何导入期或校验期异常都会被捕获，记录完整 Traceback，且不会修改已挂载的路由表。
"""

from __future__ import annotations

import ast
import importlib.util
import logging
import sys
import traceback
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence, Union

from fastapi import APIRouter, FastAPI
from starlette.routing import BaseRoute

logger = logging.getLogger("genesis.router_manager")

PathLike = Union[str, Path]

# 项目根目录：backend/router_manager.py -> backend -> 项目根
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SANDBOX_MODULES_DIR = _PROJECT_ROOT / "app_sandbox" / "modules"


@dataclass
class InjectionRecord:
    """单次成功注入的登记信息。"""

    module_id: str
    file_path: str
    module_name: str
    routers_count: int
    routes_count: int
    injected_at: str
    router_prefixes: List[str] = field(default_factory=list)


@dataclass
class InjectionFailure:
    """单次失败注入的错误信息。"""

    file_path: str
    phase: str
    error_type: str
    message: str
    traceback: str
    rejected_at: str


@dataclass
class InjectionResult:
    """inject_new_route 的统一返回结构。"""

    success: bool
    file_path: str
    module_id: Optional[str] = None
    module_name: Optional[str] = None
    routers_mounted: int = 0
    routes_mounted: int = 0
    replaced_previous: bool = False
    record: Optional[InjectionRecord] = None
    failure: Optional[InjectionFailure] = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "success": self.success,
            "file_path": self.file_path,
            "module_id": self.module_id,
            "module_name": self.module_name,
            "routers_mounted": self.routers_mounted,
            "routes_mounted": self.routes_mounted,
            "replaced_previous": self.replaced_previous,
        }
        if self.record is not None:
            payload["record"] = asdict(self.record)
        if self.failure is not None:
            payload["failure"] = asdict(self.failure)
        return payload


class _LoadedModuleBundle:
    """内存中持有的已加载模块与其路由对象，用于热替换时卸载旧路由。"""

    def __init__(
        self,
        module_id: str,
        file_path: Path,
        module_name: str,
        module: Any,
        routers: List[APIRouter],
        route_objects: List[BaseRoute],
    ) -> None:
        self.module_id = module_id
        self.file_path = file_path
        self.module_name = module_name
        self.module = module
        self.routers = routers
        self.route_objects = route_objects


class RouterManager:
    """
    FastAPI 动态路由管理器。

    职责：
      - 校验目标文件位于 app_sandbox/modules/ 沙箱内；
      - AST 语法预检 + importlib 运行时加载；
      - 提取 APIRouter 并 include_router；
      - 失败时零副作用（不挂载、不替换已有路由）；
      - 同一文件重复注入时，先安全卸载旧路由再挂载新路由。
    """

    def __init__(
        self,
        app: FastAPI,
        sandbox_modules_dir: Optional[PathLike] = None,
    ) -> None:
        self._app = app
        self._sandbox_dir = Path(sandbox_modules_dir or DEFAULT_SANDBOX_MODULES_DIR).resolve()
        self._sandbox_dir.mkdir(parents=True, exist_ok=True)
        self._registry: dict[str, _LoadedModuleBundle] = {}
        self._failures: List[InjectionFailure] = []
        logger.info("RouterManager initialized. sandbox_modules_dir=%s", self._sandbox_dir)

    @property
    def sandbox_modules_dir(self) -> Path:
        return self._sandbox_dir

    @property
    def injected_modules(self) -> dict[str, InjectionRecord]:
        return {
            module_id: InjectionRecord(
                module_id=bundle.module_id,
                file_path=str(bundle.file_path),
                module_name=bundle.module_name,
                routers_count=len(bundle.routers),
                routes_count=len(bundle.route_objects),
                injected_at="",
                router_prefixes=[getattr(r, "prefix", "") or "" for r in bundle.routers],
            )
            for module_id, bundle in self._registry.items()
        }

    def list_injection_history(self) -> dict[str, Any]:
        """返回当前已注入模块与历史失败记录（供管理 API 使用）。"""
        return {
            "sandbox_modules_dir": str(self._sandbox_dir),
            "injected": [
                asdict(
                    InjectionRecord(
                        module_id=b.module_id,
                        file_path=str(b.file_path),
                        module_name=b.module_name,
                        routers_count=len(b.routers),
                        routes_count=len(b.route_objects),
                        injected_at="",
                        router_prefixes=[getattr(r, "prefix", "") or "" for r in b.routers],
                    )
                )
                for b in self._registry.values()
            ],
            "failures": [asdict(f) for f in self._failures],
        }

    def inject_new_route(self, file_path: PathLike) -> InjectionResult:
        """
        从 app_sandbox/modules/ 下的 Python 文件动态加载并热挂载 API 路由。

        参数:
            file_path: 绝对或相对路径，必须解析后落在 sandbox_modules_dir 内。

        返回:
            InjectionResult；失败时 success=False 且包含完整 traceback。
        """
        resolved = self._resolve_and_validate_path(file_path)
        if resolved is None:
            failure = self._make_failure(
                str(file_path),
                phase="path_validation",
                exc=ValueError(f"非法或越界路径: {file_path}"),
            )
            self._failures.append(failure)
            return InjectionResult(success=False, file_path=str(file_path), failure=failure)

        module_id = resolved.stem
        replaced_previous = module_id in self._registry

        try:
            self._validate_syntax(resolved)
        except Exception as exc:
            failure = self._make_failure(str(resolved), phase="syntax_check", exc=exc)
            self._failures.append(failure)
            logger.error(
                "Syntax check rejected for %s\n%s",
                resolved,
                failure.traceback,
            )
            return InjectionResult(
                success=False,
                file_path=str(resolved),
                failure=failure,
            )

        module_name = self._build_module_name(resolved)
        module: Any = None
        routers: List[APIRouter] = []

        try:
            module = self._load_module_from_file(resolved, module_name)
            routers = self._extract_routers(module)
            if not routers:
                raise ValueError(
                    "进化模块未导出可挂载的路由：需要 `router`（APIRouter）、"
                    "`routers`（APIRouter 列表）或 `register(app)` 函数"
                )
        except Exception as exc:
            failure = self._make_failure(str(resolved), phase="import_and_extract", exc=exc)
            self._failures.append(failure)
            logger.error(
                "Import/extract rejected for %s\n%s",
                resolved,
                failure.traceback,
            )
            self._purge_failed_module(module_name)
            return InjectionResult(
                success=False,
                file_path=str(resolved),
                failure=failure,
            )

        route_objects: List[BaseRoute] = []
        try:
            if replaced_previous:
                self._unregister_bundle(self._registry[module_id])

            route_objects = self._mount_routers(routers)
        except Exception as exc:
            failure = self._make_failure(str(resolved), phase="mount_routes", exc=exc)
            self._failures.append(failure)
            logger.error(
                "Mount rejected for %s\n%s",
                resolved,
                failure.traceback,
            )
            self._purge_failed_module(module_name)
            return InjectionResult(
                success=False,
                file_path=str(resolved),
                failure=failure,
            )

        bundle = _LoadedModuleBundle(
            module_id=module_id,
            file_path=resolved,
            module_name=module_name,
            module=module,
            routers=routers,
            route_objects=route_objects,
        )
        self._registry[module_id] = bundle

        injected_at = datetime.now(timezone.utc).isoformat()
        record = InjectionRecord(
            module_id=module_id,
            file_path=str(resolved),
            module_name=module_name,
            routers_count=len(routers),
            routes_count=len(route_objects),
            injected_at=injected_at,
            router_prefixes=[getattr(r, "prefix", "") or "" for r in routers],
        )

        logger.info(
            "Injected module %s from %s (%d routers, %d routes)",
            module_name,
            resolved,
            len(routers),
            len(route_objects),
        )

        return InjectionResult(
            success=True,
            file_path=str(resolved),
            module_id=module_id,
            module_name=module_name,
            routers_mounted=len(routers),
            routes_mounted=len(route_objects),
            replaced_previous=replaced_previous,
            record=record,
        )

    def unregister_module(self, module_id: str) -> bool:
        """卸载已注入模块的路由并从注册表移除。"""
        bundle = self._registry.pop(module_id, None)
        if bundle is None:
            return False
        self._unregister_bundle(bundle)
        logger.info("Unregistered module_id=%s from registry", module_id)
        return True

    def inject_all_existing_modules(self) -> List[InjectionResult]:
        """启动时扫描 sandbox 目录下全部 .py 并尝试注入（跳过 __ 开头文件）。"""
        results: List[InjectionResult] = []
        if not self._sandbox_dir.is_dir():
            return results
        for py_file in sorted(self._sandbox_dir.glob("*.py")):
            if py_file.name.startswith("__"):
                continue
            results.append(self.inject_new_route(py_file))
        return results

    def _resolve_and_validate_path(self, file_path: PathLike) -> Optional[Path]:
        """将路径解析为绝对路径，并强制限制在 sandbox_modules_dir 内。"""
        raw = Path(file_path)
        candidates: List[Path] = []

        try:
            if raw.is_absolute():
                candidates.append(raw.resolve())
            else:
                candidates.append((self._sandbox_dir / raw.name).resolve())
                candidates.append((self._sandbox_dir / raw).resolve())
                candidates.append((_PROJECT_ROOT / raw).resolve())
        except (OSError, RuntimeError, ValueError):
            return None

        seen: set[str] = set()
        for candidate in candidates:
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)

            if candidate.suffix.lower() != ".py":
                continue

            try:
                candidate.relative_to(self._sandbox_dir)
            except ValueError:
                continue

            if candidate.is_file():
                return candidate

        return None

    def _validate_syntax(self, path: Path) -> None:
        """使用 ast.parse 在 import 之前做语法预检。"""
        source = path.read_text(encoding="utf-8")
        ast.parse(source, filename=str(path))

    def _build_module_name(self, path: Path) -> str:
        """为 importlib 生成唯一模块名，避免与 sys.modules 中已有模块冲突。"""
        mtime_ns = path.stat().st_mtime_ns
        safe_stem = "".join(c if c.isalnum() or c == "_" else "_" for c in path.stem)
        return f"genesis_evolved_{safe_stem}_{mtime_ns}"

    def _load_module_from_file(self, path: Path, module_name: str) -> Any:
        """通过 importlib 从文件路径加载模块并执行。"""
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"无法为文件创建 module spec: {path}")

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module

        try:
            spec.loader.exec_module(module)
        except Exception:
            self._purge_failed_module(module_name)
            raise

        return module

    def _extract_routers(self, module: Any) -> List[APIRouter]:
        """
        从进化模块中提取 APIRouter 列表。

        支持:
          - router: APIRouter
          - routers: Sequence[APIRouter]
          - register: Callable[[FastAPI], None]  （通过临时子应用收集路由）
        """
        routers: List[APIRouter] = []

        single = getattr(module, "router", None)
        if single is not None:
            if not isinstance(single, APIRouter):
                raise TypeError(
                    f"module.router 必须是 APIRouter，实际为 {type(single).__name__}"
                )
            routers.append(single)

        many = getattr(module, "routers", None)
        if many is not None:
            if not isinstance(many, (list, tuple)):
                raise TypeError("module.routers 必须是 APIRouter 的列表或元组")
            for idx, item in enumerate(many):
                if not isinstance(item, APIRouter):
                    raise TypeError(
                        f"module.routers[{idx}] 必须是 APIRouter，"
                        f"实际为 {type(item).__name__}"
                    )
                routers.append(item)

        register_fn = getattr(module, "register", None)
        if register_fn is not None:
            if not callable(register_fn):
                raise TypeError("module.register 必须是可调用对象")
            collected = self._collect_routers_via_register(register_fn)
            routers.extend(collected)

        deduped: List[APIRouter] = []
        seen_ids: set[int] = set()
        for router in routers:
            rid = id(router)
            if rid not in seen_ids:
                seen_ids.add(rid)
                deduped.append(router)

        return deduped

    def _collect_routers_via_register(
        self,
        register_fn: Callable[[FastAPI], None],
    ) -> List[APIRouter]:
        """
        调用 module.register(app) 时，通过记录 include_router 调用收集 APIRouter。

        进化模块若使用 register(app) 模式，应使用:
            def register(app: FastAPI) -> None:
                app.include_router(router)
        """
        collected: List[APIRouter] = []
        probe_app = FastAPI()

        original_include = probe_app.include_router

        def capturing_include(router: APIRouter, *args: Any, **kwargs: Any) -> None:
            if not isinstance(router, APIRouter):
                raise TypeError(
                    f"register(app) 仅允许 include_router(APIRouter)，"
                    f"实际为 {type(router).__name__}"
                )
            collected.append(router)
            original_include(router, *args, **kwargs)

        probe_app.include_router = capturing_include  # type: ignore[method-assign]

        try:
            register_fn(probe_app)
        except Exception:
            raise

        return collected

    def _mount_routers(self, routers: Sequence[APIRouter]) -> List[BaseRoute]:
        """将 APIRouter 挂载到主 FastAPI 应用，返回新增的路由对象列表。"""
        before_count = len(self._app.router.routes)
        before_ids = {id(route) for route in self._app.router.routes}

        for router in routers:
            self._app.include_router(router)

        after_routes = self._app.router.routes
        new_routes: List[BaseRoute] = [
            route for route in after_routes if id(route) not in before_ids
        ]

        expected_min = before_count + sum(len(r.routes) for r in routers)
        if len(after_routes) < expected_min:
            logger.warning(
                "挂载后路由数量低于预期（before=%d, after=%d, expected_min=%d）",
                before_count,
                len(after_routes),
                expected_min,
            )

        return new_routes

    def _unregister_bundle(self, bundle: _LoadedModuleBundle) -> None:
        """从主应用路由表中移除某次注入挂载的路由对象。"""
        removed = 0
        for route in bundle.route_objects:
            try:
                self._app.router.routes.remove(route)
                removed += 1
            except ValueError:
                logger.warning("路由对象已不在 app.router.routes 中: %s", route)

        self._purge_failed_module(bundle.module_name)
        logger.info(
            "Unregistered module %s (%d/%d routes removed)",
            bundle.module_name,
            removed,
            len(bundle.route_objects),
        )

    def _purge_failed_module(self, module_name: str) -> None:
        """清理加载失败或已卸载模块在 sys.modules 中的残留。"""
        if module_name in sys.modules:
            del sys.modules[module_name]

    def _make_failure(self, file_path: str, phase: str, exc: BaseException) -> InjectionFailure:
        return InjectionFailure(
            file_path=file_path,
            phase=phase,
            error_type=type(exc).__name__,
            message=str(exc),
            traceback="".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)
            ),
            rejected_at=datetime.now(timezone.utc).isoformat(),
        )


_manager_instance: Optional[RouterManager] = None


def get_router_manager(app: FastAPI) -> RouterManager:
    """获取或创建全局 RouterManager 单例。"""
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = RouterManager(app)
    return _manager_instance


def inject_new_route(app: FastAPI, file_path: PathLike) -> dict[str, Any]:
    """
    模块级便捷函数：对指定 FastAPI 应用热注入新路由。

    参数:
        app: 主 FastAPI 应用实例。
        file_path: app_sandbox/modules/ 下的 .py 文件路径。

    返回:
        可 JSON 序列化的结果字典。
    """
    manager = get_router_manager(app)
    return manager.inject_new_route(file_path).to_dict()
