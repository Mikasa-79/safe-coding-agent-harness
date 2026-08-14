"""Runtime construction boundary used by the Web session manager."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .agent import AgentHarness
from .audit import AuditLogWriter
from .demo_scenarios import create_demo_runtime
from .governance import Guardrail
from .memory import MemoryStore
from .openai_compatible import LLMRequestError, OpenAICompatibleLLM, load_settings
from .policy import load_policy
from .tools import ToolDispatcher


@dataclass
class RuntimeHandle:
    task: str
    harness: AgentHarness
    workspace_label: str
    close: Callable[[], None]


class RuntimeFactory(Protocol):
    def create_real(
        self,
        task: str,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle: ...

    def create_scripted(
        self,
        scenario_id: str,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle: ...


class LocalRuntimeFactory:
    def __init__(self, workspace: Path, policy_path: Path, env_file: Path) -> None:
        self.workspace = workspace.resolve()
        self.policy_path = policy_path
        self.env_file = env_file

    def safe_config(self) -> dict[str, Any]:
        try:
            load_settings(env_file=self.env_file)
            configured = True
        except LLMRequestError:
            configured = False
        return {
            "workspace_label": self.workspace.name,
            "real_llm_configured": configured,
            "max_steps_min": 1,
            "max_steps_max": 50,
        }

    def real_llm_configured(self) -> bool:
        return bool(self.safe_config()["real_llm_configured"])

    def create_real(
        self,
        task: str,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        if not 1 <= max_steps <= 50:
            raise ValueError("max_steps must be between 1 and 50")
        policy = load_policy(self.policy_path)
        settings = load_settings(env_file=self.env_file)
        combined_observer = _combine_observers([
            observer,
            AuditLogWriter(self.workspace),
        ])
        harness = AgentHarness(
            OpenAICompatibleLLM(settings),
            Guardrail(self.workspace, policy),
            ToolDispatcher(self.workspace, policy),
            max_steps=max_steps,
            memory=MemoryStore(self.workspace),
            observer=combined_observer,
            should_cancel=should_cancel,
        )
        return RuntimeHandle(
            task=task,
            harness=harness,
            workspace_label=self.workspace.name,
            close=lambda: None,
        )

    def create_scripted(
        self,
        scenario_id: str,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        runtime = create_demo_runtime(scenario_id, observer, should_cancel)
        return RuntimeHandle(
            task=runtime.task,
            harness=runtime.harness,
            workspace_label="temporary demo",
            close=runtime.close,
        )


def _combine_observers(
    observers: list[Callable[[dict[str, Any]], None]],
) -> Callable[[dict[str, Any]], None]:
    def notify(event: dict[str, Any]) -> None:
        last_error: Exception | None = None
        for observer in observers:
            try:
                observer(dict(event))
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            raise last_error

    return notify
