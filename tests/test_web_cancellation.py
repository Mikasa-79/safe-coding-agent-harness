from pathlib import Path

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, RunStatus
from safe_harness.tools import ToolDispatcher


def test_cancellation_stops_before_the_next_llm_decision(tmp_path: Path) -> None:
    requested = False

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
        should_cancel=lambda: requested,
    )

    state = harness.run("stop after the first tool")

    assert state.status == RunStatus.CANCELLED
    assert len(llm.contexts) == 1
    assert state.history[-1]["event"] == "cancelled"


def test_cancel_clears_a_pending_approval(tmp_path: Path) -> None:
    harness = AgentHarness(
        ScriptedMockLLM([Action(ActionKind.RUN_COMMAND, {"command": "python --version"})]),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
    )
    pending = harness.run("inspect Python")

    cancelled = harness.cancel(pending)

    assert cancelled.status == RunStatus.CANCELLED
    assert cancelled.pending_action is None
    assert cancelled.history[-1]["event"] == "cancelled"
