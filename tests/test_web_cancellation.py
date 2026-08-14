from pathlib import Path

import pytest

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.memory import MemoryStore
from safe_harness.models import Action, ActionKind, RunState, RunStatus
from safe_harness.tools import ToolDispatcher


def test_cancellation_stops_before_the_next_llm_decision(tmp_path: Path) -> None:
    requested = False
    memory = MemoryStore(tmp_path)

    def observer(event: dict) -> None:
        nonlocal requested
        if event["event"] == "tool_result":
            requested = True

    llm = ScriptedMockLLM([
        Action(ActionKind.READ_FILE, {"path": "missing.txt"}),
        Action(ActionKind.FINISH),
    ])
    harness = AgentHarness(
        llm,
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        observer=observer,
        memory=memory,
        should_cancel=lambda: requested,
    )

    state = harness.run("stop after the first tool")

    assert state.status == RunStatus.CANCELLED
    assert len(llm.contexts) == 1
    assert [event["event"] for event in state.history].count("cancelled") == 1
    assert state.memory_saved is True
    assert len(memory.path.read_text(encoding="utf-8").splitlines()) == 1


def test_cancel_clears_a_pending_approval(tmp_path: Path) -> None:
    memory = MemoryStore(tmp_path)
    harness = AgentHarness(
        ScriptedMockLLM([Action(ActionKind.RUN_COMMAND, {"command": "python --version"})]),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        memory=memory,
    )
    pending = harness.run("inspect Python")

    cancelled = harness.cancel(pending)

    assert cancelled.status == RunStatus.CANCELLED
    assert cancelled.pending_action is None
    assert [event["event"] for event in cancelled.history].count("cancelled") == 1
    assert cancelled.memory_saved is True
    assert len(memory.path.read_text(encoding="utf-8").splitlines()) == 1


def test_cancel_running_run_records_once_and_persists_memory_once(tmp_path: Path) -> None:
    memory = MemoryStore(tmp_path)
    harness = AgentHarness(
        ScriptedMockLLM([]),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        memory=memory,
    )
    running = RunState(task="cancel a running run")

    cancelled = harness.cancel(running)

    assert cancelled.status == RunStatus.CANCELLED
    assert cancelled.pending_action is None
    assert [event["event"] for event in cancelled.history].count("cancelled") == 1
    assert cancelled.memory_saved is True
    assert len(memory.path.read_text(encoding="utf-8").splitlines()) == 1
    with pytest.raises(ValueError, match="^run is already terminal$"):
        harness.cancel(cancelled)
    assert [event["event"] for event in cancelled.history].count("cancelled") == 1


@pytest.mark.parametrize(
    "terminal_status",
    [RunStatus.CANCELLED, RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.DENIED, RunStatus.MAX_STEPS],
)
def test_cancel_rejects_every_terminal_status(tmp_path: Path, terminal_status: RunStatus) -> None:
    harness = AgentHarness(ScriptedMockLLM([]), Guardrail(tmp_path), ToolDispatcher(tmp_path))
    terminal = RunState(task="already terminal", status=terminal_status)

    with pytest.raises(ValueError, match="^run is already terminal$"):
        harness.cancel(terminal)

    assert not any(event["event"] == "cancelled" for event in terminal.history)
