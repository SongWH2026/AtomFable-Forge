"""通用 Agent 执行器。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from backend.factory.agent_memory import AgentMemoryStore
from backend.llm.client import LLMClient, extract_json_from_text

logger = logging.getLogger("genesis.factory.agents")


@dataclass
class AgentRunResult:
    agent_name: str
    prompt_file: str
    raw_content: str
    parsed: dict[str, Any]
    model: str
    provider: str


class BaseAgent:
    def __init__(
        self,
        name: str,
        prompt_filename: str,
        memory: AgentMemoryStore,
        llm: LLMClient,
    ) -> None:
        self.name = name
        self.prompt_filename = prompt_filename
        self.memory = memory
        self.llm = llm

    def get_system_prompt(self) -> str:
        return self.memory.get(self.prompt_filename)

    async def run(self, user_prompt: str) -> AgentRunResult:
        system_prompt = self.get_system_prompt()
        response = await self.llm.chat(system_prompt, user_prompt)
        parsed = extract_json_from_text(response.content)
        logger.info(
            "Agent %s finished (provider=%s model=%s)",
            self.name,
            response.provider,
            response.model,
        )
        return AgentRunResult(
            agent_name=self.name,
            prompt_file=self.prompt_filename,
            raw_content=response.content,
            parsed=parsed,
            model=response.model,
            provider=response.provider,
        )


class CEOAgent(BaseAgent):
    def __init__(self, memory: AgentMemoryStore, llm: LLMClient) -> None:
        super().__init__("CyberCEO", "CEO_Agent.md", memory, llm)


class CoderAgent(BaseAgent):
    def __init__(self, memory: AgentMemoryStore, llm: LLMClient) -> None:
        super().__init__("Coder", "Coder_Agent.md", memory, llm)


class TesterAgent(BaseAgent):
    def __init__(self, memory: AgentMemoryStore, llm: LLMClient) -> None:
        super().__init__("Tester", "Tester_Agent.md", memory, llm)
