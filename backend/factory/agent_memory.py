"""动态 Agent 提示词内存与持久化存储。"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("genesis.factory.memory")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RUNTIME_DIR = _PROJECT_ROOT / "app_sandbox" / ".genesis" / "agents" / "runtime"
DEFAULT_TEMPLATES_DIR = _PROJECT_ROOT / "backend" / "agents" / "templates"


class AgentMemoryStore:
    """
    在内存中维护 Agent 提示词，并同步写入 runtime 目录。

    CEO 动态生成的 Coder_Agent.md / Tester_Agent.md 等均通过此存储。
    """

    def __init__(
        self,
        runtime_dir: Optional[Path] = None,
        templates_dir: Optional[Path] = None,
    ) -> None:
        self.runtime_dir = (runtime_dir or DEFAULT_RUNTIME_DIR).resolve()
        self.templates_dir = (templates_dir or DEFAULT_TEMPLATES_DIR).resolve()
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self._memory: Dict[str, str] = {}

    def load_template(self, filename: str) -> str:
        path = self.templates_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"内置模板不存在: {path}")
        return path.read_text(encoding="utf-8")

    def set(self, filename: str, content: str, *, source: str = "dynamic") -> None:
        self._memory[filename] = content
        target = self.runtime_dir / filename
        target.write_text(content, encoding="utf-8")
        logger.info("Agent prompt saved: %s (source=%s)", filename, source)

    def get(self, filename: str) -> str:
        if filename in self._memory:
            return self._memory[filename]
        runtime_path = self.runtime_dir / filename
        if runtime_path.is_file():
            content = runtime_path.read_text(encoding="utf-8")
            self._memory[filename] = content
            return content
        return self.load_template(filename)

    def list_agents(self) -> List[dict]:
        agents: List[dict] = []
        seen = set()
        for path in sorted(self.runtime_dir.glob("*_Agent.md")):
            seen.add(path.name)
            agents.append(
                {
                    "filename": path.name,
                    "path": str(path),
                    "updated_at": datetime.fromtimestamp(
                        path.stat().st_mtime, tz=timezone.utc
                    ).isoformat(),
                    "chars": path.stat().st_size,
                    "source": "runtime",
                }
            )
        for name in sorted(self._memory.keys()):
            if name not in seen:
                agents.append(
                    {
                        "filename": name,
                        "path": str(self.runtime_dir / name),
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                        "chars": len(self._memory[name]),
                        "source": "memory",
                    }
                )
        return agents

    def reset_runtime(self) -> None:
        self._memory.clear()
        for path in self.runtime_dir.glob("*_Agent.md"):
            if path.name != "CEO_Agent.md":
                path.unlink(missing_ok=True)
