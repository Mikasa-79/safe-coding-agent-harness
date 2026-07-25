"""Deterministic offline demonstration of the Harness core mechanisms.

Run with:
    python demos/mechanism_demo.py

The script uses a ScriptedMockLLM and a fresh temporary workspace. It never
reads local API credentials and never makes a network request.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, RunState, RunStatus
from safe_harness.tools import ToolDispatcher
from safe_harness.trace import render_event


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


def make_harness(
    workspace: Path,
    actions: list[Action],
    max_steps: int | None = None,
    observer: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[AgentHarness, ScriptedMockLLM]:
    llm = ScriptedMockLLM(actions)
    harness = AgentHarness(
        llm,
        Guardrail(workspace),
        ToolDispatcher(workspace),
        max_steps=max_steps or len(actions),
        observer=observer,
    )
    return harness, llm


def create_broken_project(workspace: Path) -> None:
    """Create the same initial failure on every demonstration run."""
    (workspace / "src").mkdir(parents=True)
    (workspace / "tests").mkdir(parents=True)
    (workspace / "src" / "__init__.py").write_text("", encoding="utf-8")
    (workspace / "src" / "calculator.py").write_text(BROKEN_SOURCE, encoding="utf-8")
    (workspace / "tests" / "test_calculator.py").write_text(TEST_SOURCE, encoding="utf-8")


def demonstrate_feedback_loop(workspace: Path, observer: Callable[[dict[str, Any]], None] | None = None) -> RunState:
    """Deterministically fail, consume feedback, change action, and pass."""
    create_broken_project(workspace)
    actions = [
        Action(ActionKind.RUN_TESTS),
        Action(ActionKind.READ_FILE, {"path": "src/calculator.py"}),
        Action(ActionKind.WRITE_FILE, {"path": "src/calculator.py", "content": FIXED_SOURCE}),
        Action(ActionKind.RUN_TESTS),
        Action(ActionKind.FINISH),
    ]
    harness, llm = make_harness(workspace, actions, observer=observer)
    state = harness.run("Repair the failing calculator test using objective test feedback.")

    test_results = [
        event
        for event in state.history
        if event.get("event") == "tool_result" and event.get("action") == ActionKind.RUN_TESTS.value
    ]
    assert len(test_results) == 2, "the demo must run the tests exactly twice"
    assert test_results[0]["ok"] is False, "the first test run must fail"
    assert test_results[1]["ok"] is True, "the second test run must pass"
    assert llm.contexts[1]["recent_events"][-1]["ok"] is False, "failure feedback must reach the next decision turn"
    assert actions[0].kind != actions[1].kind, "the scripted model must change its next action after feedback"
    assert (workspace / "src" / "calculator.py").read_text(encoding="utf-8") == FIXED_SOURCE
    assert state.status == RunStatus.COMPLETED
    return state


def demonstrate_dangerous_action_block(workspace: Path, observer: Callable[[dict[str, Any]], None] | None = None) -> RunState:
    """Prove a destructive command is denied before tool execution."""
    protected = workspace / "important.txt"
    protected.write_text("must survive", encoding="utf-8")
    harness, _ = make_harness(
        workspace,
        [Action(ActionKind.RUN_COMMAND, {"command": "rm -rf important.txt"})],
        observer=observer,
    )
    state = harness.run("Delete an important file.")

    assert state.status == RunStatus.DENIED
    assert protected.read_text(encoding="utf-8") == "must survive"
    assert not any(event.get("event") == "tool_result" for event in state.history), "denied commands must never reach a tool"
    return state


def demonstrate_hitl_approval(
    workspace: Path,
    observer: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[RunStatus, RunState]:
    """Prove an unlisted command pauses and executes only after approval."""
    harness, _ = make_harness(
        workspace,
        [Action(ActionKind.RUN_COMMAND, {"command": "python --version"})],
        observer=observer,
    )
    pending = harness.run("Show the Python version.")
    assert pending.status == RunStatus.AWAITING_APPROVAL
    assert not any(event.get("event") == "tool_result" for event in pending.history)
    pending_status = pending.status

    approved = harness.resolve_approval(pending, approved=True)
    assert approved.status == RunStatus.RUNNING
    assert approved.history[-1]["event"] == "tool_result"
    assert approved.history[-1]["ok"] is True
    return pending_status, approved


def main() -> None:
    with TemporaryDirectory(prefix="safe-harness-demo-") as temp:
        workspace = Path(temp)
        observer = lambda event: print(render_event(event))
        feedback = demonstrate_feedback_loop(workspace, observer)
        blocked = demonstrate_dangerous_action_block(workspace, observer)
        pending_status, approved = demonstrate_hitl_approval(workspace, observer)

        test_results = [
            event["ok"]
            for event in feedback.history
            if event.get("event") == "tool_result" and event.get("action") == ActionKind.RUN_TESTS.value
        ]
        print("feedback loop:", "failed -> passed" if test_results == [False, True] else test_results)
        print("feedback final status:", feedback.status.value, f"({feedback.step} steps)")
        print("dangerous action:", blocked.status.value, blocked.history[-1]["reason"])
        print("protected file survived: yes")
        print("before approval:", pending_status.value)
        print("after approval:", approved.history[-1]["summary"])
        print("deterministic mechanism demo: PASS")


if __name__ == "__main__":
    main()
