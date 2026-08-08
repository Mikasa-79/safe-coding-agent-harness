from collections.abc import Callable
import json
from pathlib import Path
import threading
from typing import Any

import pytest

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind
from safe_harness.tools import ToolDispatcher
from safe_harness.web_runtime import RuntimeHandle
from safe_harness.web_sessions import SessionConflict, SessionManager, SessionNotFound


class BlockingLLM:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def decide(self, context: dict[str, Any]) -> Action:
        self.entered.set()
        if not self.release.wait(2):
            raise RuntimeError("test did not release BlockingLLM")
        return Action(ActionKind.FINISH)


class FailingLLM:
    def __init__(self, message: str) -> None:
        self.message = message

    def decide(self, context: dict[str, Any]) -> Action:
        raise RuntimeError(self.message)


class FakeRuntimeFactory:
    def __init__(self, workspace: Path, real_llm: Any | None = None) -> None:
        self.workspace = workspace
        self.real_llm = real_llm
        self.close_calls: list[str] = []
        self.last_should_cancel: Callable[[], bool] | None = None

    def create_real(
        self,
        task: str,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        return self._create(
            task,
            self.real_llm or ScriptedMockLLM([Action(ActionKind.FINISH)]),
            max_steps,
            observer,
            should_cancel,
        )

    def create_scripted(
        self,
        scenario_id: str,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        actions = (
            [
                Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
                Action(ActionKind.FINISH),
            ]
            if scenario_id == "approval"
            else [Action(ActionKind.FINISH)]
        )
        return self._create(
            scenario_id,
            ScriptedMockLLM(actions),
            5,
            observer,
            should_cancel,
        )

    def _create(
        self,
        task: str,
        llm: Any,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        self.last_should_cancel = should_cancel
        harness = AgentHarness(
            llm,
            Guardrail(self.workspace),
            ToolDispatcher(self.workspace),
            max_steps=max_steps,
            observer=observer,
            should_cancel=should_cancel,
        )
        return RuntimeHandle(
            task,
            harness,
            self.workspace.name,
            lambda: self.close_calls.append(task),
        )


@pytest.fixture
def factory(tmp_path: Path) -> FakeRuntimeFactory:
    return FakeRuntimeFactory(tmp_path)


def test_scripted_session_finishes_and_exposes_cursor_events(factory: FakeRuntimeFactory) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("test-repair")
    final = manager.wait(created.session_id, timeout_seconds=2)

    assert final.status == "completed"
    events = manager.events(created.session_id, after_sequence=0)
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert events[-1]["event"] == "finished"


def test_create_rejects_a_second_session_while_one_is_running(tmp_path: Path) -> None:
    llm = BlockingLLM()
    manager = SessionManager(FakeRuntimeFactory(tmp_path, real_llm=llm))
    created = manager.create_real("first task", max_steps=5)
    assert llm.entered.wait(1)

    try:
        with pytest.raises(SessionConflict, match="^another session is active$"):
            manager.create_scripted("second-task")
    finally:
        llm.release.set()
        manager.wait(created.session_id, timeout_seconds=2)


def test_create_rejects_a_second_session_while_one_awaits_approval(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    assert manager.wait(created.session_id, timeout_seconds=2).status == "awaiting_approval"

    try:
        with pytest.raises(SessionConflict, match="^another session is active$"):
            manager.create_scripted("second-task")
    finally:
        manager.cancel(created.session_id)


def test_create_evicts_only_the_oldest_terminal_session_after_twenty(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    session_ids = []
    for index in range(21):
        created = manager.create_scripted(str(index))
        manager.wait(created.session_id, timeout_seconds=2)
        session_ids.append(created.session_id)

    with pytest.raises(SessionNotFound, match="^session not found$"):
        manager.get(session_ids[0])
    assert [manager.get(session_id).status for session_id in session_ids[1:]] == ["completed"] * 20


def test_awaiting_approval_emits_an_id_and_rejects_the_wrong_id(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)

    approval_events = [
        event for event in manager.events(created.session_id, after_sequence=0)
        if event["event"] == "approval_required"
    ]
    assert pending.status == "awaiting_approval"
    assert len(approval_events) == 1
    assert approval_events[0]["approval_id"]
    assert pending.pending_approval == approval_events[0]

    try:
        with pytest.raises(SessionConflict):
            manager.resolve_approval(created.session_id, "wrong-id", approved=True)
        assert manager.get(created.session_id).pending_approval == approval_events[0]
    finally:
        manager.cancel(created.session_id)


def test_correct_approval_id_continues_once_and_cannot_be_reused(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None
    approval_id = pending.pending_approval["approval_id"]

    manager.resolve_approval(created.session_id, approval_id, approved=True)
    final = manager.wait(created.session_id, timeout_seconds=2)
    assert final.status == "completed"

    with pytest.raises(SessionConflict):
        manager.resolve_approval(created.session_id, approval_id, approved=True)
    events = manager.events(created.session_id, after_sequence=0)
    assert [event["event"] for event in events].count("tool_result") == 1


def test_rejected_approval_becomes_denied_without_executing_the_tool(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    rejected = manager.resolve_approval(
        created.session_id,
        pending.pending_approval["approval_id"],
        approved=False,
    )

    assert rejected.status == "denied"
    assert rejected.pending_approval is None
    events = manager.events(created.session_id, after_sequence=0)
    assert [event["event"] for event in events].count("tool_result") == 0
    assert events[-1]["event"] == "approval_rejected"
    assert factory.close_calls == ["approval"]


def test_wait_times_out_while_the_current_worker_is_alive(tmp_path: Path) -> None:
    llm = BlockingLLM()
    manager = SessionManager(FakeRuntimeFactory(tmp_path, real_llm=llm))
    created = manager.create_real("slow task", max_steps=5)
    assert llm.entered.wait(1)

    try:
        with pytest.raises(TimeoutError, match="^session is still running$"):
            manager.wait(created.session_id, timeout_seconds=0.01)
    finally:
        llm.release.set()
        manager.wait(created.session_id, timeout_seconds=2)


def test_cancel_running_session_sets_the_cooperative_event(tmp_path: Path) -> None:
    llm = BlockingLLM()
    factory = FakeRuntimeFactory(tmp_path, real_llm=llm)
    manager = SessionManager(factory)
    created = manager.create_real("cancel task", max_steps=5)
    assert llm.entered.wait(1)
    assert factory.last_should_cancel is not None

    try:
        manager.cancel(created.session_id)
        assert factory.last_should_cancel()
    finally:
        llm.release.set()
        manager.wait(created.session_id, timeout_seconds=2)


def test_cancel_awaiting_approval_is_immediate_and_clears_the_prompt(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    cancelled = manager.cancel(created.session_id)

    assert cancelled.status == "cancelled"
    assert cancelled.pending_approval is None
    assert manager.events(created.session_id, after_sequence=0)[-1]["event"] == "cancelled"


def test_worker_failure_emits_only_a_safe_error_and_marks_the_session_failed(
    tmp_path: Path,
) -> None:
    secret = "private-runtime-detail"
    factory = FakeRuntimeFactory(tmp_path, real_llm=FailingLLM(secret))
    manager = SessionManager(factory)
    created = manager.create_real("failing task", max_steps=5)

    failed = manager.wait(created.session_id, timeout_seconds=2)
    events = manager.events(created.session_id, after_sequence=0)
    error_events = [event for event in events if event["event"] == "error"]

    assert failed.status == "failed"
    assert error_events == [{
        "sequence": 3,
        "trace_id": failed.trace_id,
        "event": "error",
        "reason": "session execution failed",
        "data": {"error_type": "RuntimeError"},
    }]
    serialized = json.dumps(error_events)
    assert secret not in serialized
    assert "traceback" not in serialized.lower()
    assert factory.close_calls == ["failing task"]


def test_runtime_closes_once_after_terminal_state_but_not_while_awaiting_approval(
    factory: FakeRuntimeFactory,
) -> None:
    manager = SessionManager(factory)
    completed = manager.create_scripted("finish")
    manager.wait(completed.session_id, timeout_seconds=2)
    assert factory.close_calls == ["finish"]

    pending = manager.create_scripted("approval")
    manager.wait(pending.session_id, timeout_seconds=2)
    assert factory.close_calls == ["finish"]

    manager.cancel(pending.session_id)
    assert factory.close_calls == ["finish", "approval"]


def test_cursor_events_do_not_expose_mutable_internal_data(factory: FakeRuntimeFactory) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None
    manager.resolve_approval(
        created.session_id,
        pending.pending_approval["approval_id"],
        approved=True,
    )
    manager.wait(created.session_id, timeout_seconds=2)

    returned = manager.events(created.session_id, after_sequence=0)
    tool_result = next(event for event in returned if event["event"] == "tool_result")
    tool_result["data"]["stdout"] = "tampered"

    stored = manager.events(created.session_id, after_sequence=0)
    stored_result = next(event for event in stored if event["event"] == "tool_result")
    assert stored_result["data"]["stdout"] != "tampered"
