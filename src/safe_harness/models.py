from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4


class ActionKind(str, Enum):
    LIST_FILES = "list_files"
    READ_FILE = "read_file"
    WRITE_FILE = "write_file"
    RUN_TESTS = "run_tests"
    RUN_COMMAND = "run_command"
    FINISH = "finish"


class RunStatus(str, Enum):
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"
    DENIED = "denied"
    MAX_STEPS = "max_steps"


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    summary: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunState:
    task: str
    trace_id: str = field(default_factory=lambda: uuid4().hex[:12])
    status: RunStatus = RunStatus.RUNNING
    step: int = 0
    history: list[dict[str, Any]] = field(default_factory=list)
    pending_action: Action | None = None
    relevant_memories: list[dict[str, Any]] = field(default_factory=list)
    memory_saved: bool = False
