"""Runtime construction boundary used by the Web session manager."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from .agent import AgentHarness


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
