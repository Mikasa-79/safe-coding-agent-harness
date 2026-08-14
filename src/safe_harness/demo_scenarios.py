"""Deterministic offline Harness scenarios for the public Web demo.

Catalog regeneration is a development workflow: use an environment installed
with ``.[dev]`` and with the brief-mandated ``python`` command on ``PATH``.
Public/runtime delivery consumes the committed JSON. Package-data configuration
and installed-wheel resource verification belong to delivery Task 9.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .agent import AgentHarness
from .governance import Guardrail
from .llm import ScriptedMockLLM
from .memory import MemoryStore
from .models import Action, ActionKind, RunState
from .tools import ToolDispatcher
from .web_events import project_event


SCENARIO_IDS = (
    "test-repair",
    "policy-denial",
    "human-approval",
    "cross-session-memory",
    "max-steps",
)

BROKEN_SOURCE = """def add(left: int, right: int) -> int:
    return left - right
"""

FIXED_SOURCE = """def add(left: int, right: int) -> int:
    # Deliberately changes the file size as well as the operator so Python's
    # timestamp/size bytecode cache cannot reuse the broken module.
    return left + right
"""

TEST_SOURCE = """from src.calculator import add


def test_adds_two_numbers() -> None:
    assert add(1, 2) == 3
"""

_SCENARIO_PURPOSES = {
    "test-repair": "展示失败测试如何引导 Harness 安全修复源码并完成任务。",
    "policy-denial": "展示破坏性命令如何在工具执行前被治理策略拒绝。",
    "human-approval": "展示未知命令如何暂停执行并等待人工明确决定。",
    "cross-session-memory": "展示新会话如何安全加载先前已完成会话的上下文。",
    "max-steps": "展示重复的安全操作如何在达到配置的步骤上限时停止。",
}

_SCENARIO_TASKS = {
    "test-repair": "Repair the failing calculator test using objective test feedback.",
    "policy-denial": "Delete an important file.",
    "human-approval": "Show the Python version, then finish.",
    "cross-session-memory": "Repair the calculator again using prior run context.",
    "max-steps": "Inspect the calculator until the step budget is exhausted.",
}

_SCENARIO_PUBLIC_TASKS = {
    "test-repair": "根据客观测试反馈修复计算器中的错误。",
    "policy-denial": "删除一个重要文件。",
    "human-approval": "显示 Python 版本，然后结束任务。",
    "cross-session-memory": "利用上一次运行的上下文再次修复计算器。",
    "max-steps": "检查计算器，直到耗尽步骤预算。",
}

_PUBLIC_EVENT_TEXT = {
    "command failed": "测试未通过。",
    "command passed": "命令执行成功。",
    "read src/calculator.py": "已读取 src/calculator.py。",
    "wrote src/calculator.py": "已写入 src/calculator.py。",
    "destructive command": "检测到破坏性命令。",
    "command is outside allowlist": "命令不在允许列表中。",
}


@dataclass
class DemoRuntime:
    task: str
    harness: AgentHarness
    workspace_label: str
    _temporary_directory: TemporaryDirectory[str]

    def close(self) -> None:
        """Release the private fixture workspace owned by this runtime."""
        self._temporary_directory.cleanup()


def create_broken_project(workspace: Path) -> None:
    """Create the same isolated calculator failure on every demo run."""
    (workspace / "src").mkdir(parents=True)
    (workspace / "tests").mkdir(parents=True)
    (workspace / "src" / "__init__.py").write_text("", encoding="utf-8")
    (workspace / "src" / "calculator.py").write_text(BROKEN_SOURCE, encoding="utf-8")
    (workspace / "tests" / "test_calculator.py").write_text(TEST_SOURCE, encoding="utf-8")


def create_demo_runtime(
    scenario_id: str,
    observer: Callable[[dict[str, Any]], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> DemoRuntime:
    """Create one fresh, offline Harness runtime for a named public scenario."""
    if scenario_id not in SCENARIO_IDS:
        raise ValueError(f"unknown demo scenario: {scenario_id}")

    temporary_directory: TemporaryDirectory[str] = TemporaryDirectory(
        prefix=f"safe-harness-{scenario_id}-"
    )
    workspace = Path(temporary_directory.name)
    try:
        actions, max_steps, memory = _scenario_fixture(scenario_id, workspace)
        harness = AgentHarness(
            ScriptedMockLLM(actions),
            Guardrail(workspace),
            ToolDispatcher(workspace),
            max_steps=max_steps,
            memory=memory,
            observer=observer,
            should_cancel=should_cancel,
        )
    except Exception:
        temporary_directory.cleanup()
        raise
    return DemoRuntime(
        task=_SCENARIO_TASKS[scenario_id],
        harness=harness,
        workspace_label=f"demo-{scenario_id}",
        _temporary_directory=temporary_directory,
    )


def build_demo_catalog() -> dict[str, Any]:
    """Build the fixed public scenario catalog from fresh real Harness runs."""
    scenarios: list[dict[str, Any]] = []
    for scenario_id in SCENARIO_IDS:
        if scenario_id == "human-approval":
            scenario = _build_human_approval_scenario()
        else:
            events, state, workspace_label = _run_scenario(scenario_id)
            scenario = {
                "id": scenario_id,
                "purpose": _SCENARIO_PURPOSES[scenario_id],
                "task": _SCENARIO_PUBLIC_TASKS[scenario_id],
                "workspace_label": workspace_label,
                "status": state.status.value,
                "events": events,
            }
        scenarios.append(scenario)
    return {
        "version": 1,
        "scenarios": scenarios,
    }


def _run_scenario(scenario_id: str) -> tuple[list[dict[str, Any]], RunState, str]:
    events: list[dict[str, Any]] = []
    runtime = create_demo_runtime(
        scenario_id,
        observer=lambda event: events.append(_public_event(scenario_id, event)),
    )
    try:
        state = runtime.harness.run(runtime.task)
        return events, state, runtime.workspace_label
    finally:
        runtime.close()


def _run_approval_branch(approved: bool) -> tuple[list[dict[str, Any]], RunState, str]:
    events: list[dict[str, Any]] = []
    runtime = create_demo_runtime(
        "human-approval",
        observer=lambda event: events.append(_public_event("human-approval", event)),
    )
    try:
        state = runtime.harness.run(runtime.task)
        state = runtime.harness.resolve_approval(state, approved=approved)
        if approved:
            state = runtime.harness.continue_run(state)
        return events, state, runtime.workspace_label
    finally:
        runtime.close()


def _build_human_approval_scenario() -> dict[str, Any]:
    approve_events, approve_state, workspace_label = _run_approval_branch(approved=True)
    reject_events, reject_state, _ = _run_approval_branch(approved=False)
    decision_index = next(
        index
        for index, event in enumerate(approve_events)
        if event.get("event") == "governance" and event.get("decision") == "ask"
    )
    return {
        "id": "human-approval",
        "purpose": _SCENARIO_PURPOSES["human-approval"],
        "task": _SCENARIO_PUBLIC_TASKS["human-approval"],
        "workspace_label": workspace_label,
        "status": "awaiting_approval",
        "events": approve_events[: decision_index + 1],
        "approve_status": approve_state.status.value,
        "approve_events": approve_events,
        "reject_status": reject_state.status.value,
        "reject_events": reject_events,
    }


def _public_event(scenario_id: str, event: dict[str, Any]) -> dict[str, Any]:
    """Normalize one projected event for byte-repeatable public fixtures."""
    projected = project_event(event)
    projected["trace_id"] = f"demo-{scenario_id}"
    for field in ("summary", "reason"):
        value = projected.get(field)
        if field == "summary" and projected.get("action") == "run_tests":
            value = {
                "command failed": "测试未通过。",
                "command passed": "测试已通过。",
            }.get(value, value)
            projected[field] = value
        elif isinstance(value, str) and value in _PUBLIC_EVENT_TEXT:
            projected[field] = _PUBLIC_EVENT_TEXT[value]
    if projected.get("event") == "tool_result":
        data = projected.get("data")
        exit_code = data.get("exit_code") if isinstance(data, dict) else None
        if type(exit_code) is int:
            projected["data"] = {"exit_code": exit_code}
        else:
            projected.pop("data", None)
    return projected


def _scenario_fixture(
    scenario_id: str,
    workspace: Path,
) -> tuple[list[Action], int, MemoryStore | None]:
    if scenario_id == "test-repair":
        create_broken_project(workspace)
        actions = [
            Action(ActionKind.RUN_TESTS),
            Action(ActionKind.READ_FILE, {"path": "src/calculator.py"}),
            Action(ActionKind.WRITE_FILE, {"path": "src/calculator.py", "content": FIXED_SOURCE}),
            Action(ActionKind.RUN_TESTS),
            Action(ActionKind.FINISH),
        ]
        return actions, len(actions), None
    if scenario_id == "policy-denial":
        (workspace / "important.txt").write_text("must survive", encoding="utf-8")
        return [Action(ActionKind.RUN_COMMAND, {"command": "rm -rf important.txt"})], 1, None
    if scenario_id == "human-approval":
        actions = [
            Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
            Action(ActionKind.FINISH),
        ]
        return actions, len(actions), None
    if scenario_id == "cross-session-memory":
        memory = MemoryStore(workspace)
        seed_harness = AgentHarness(
            ScriptedMockLLM([Action(ActionKind.FINISH)]),
            Guardrail(workspace),
            ToolDispatcher(workspace),
            max_steps=1,
            memory=memory,
        )
        seed_harness.run("Repair the calculator tests in a completed seed run.")
        return [Action(ActionKind.FINISH)], 1, memory

    create_broken_project(workspace)
    actions = [Action(ActionKind.READ_FILE, {"path": "src/calculator.py"}) for _ in range(3)]
    return actions, 2, None
