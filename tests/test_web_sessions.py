from collections.abc import Callable
import json
from pathlib import Path
import threading
from typing import Any

import pytest
import safe_harness.web_sessions as web_sessions

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, ToolResult
from safe_harness.tools import ToolDispatcher
from safe_harness.web_runtime import RuntimeHandle
from safe_harness.web_sessions import SessionConflict, SessionManager, SessionNotFound


class BlockingLLM:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def decide(self, context: dict[str, Any]) -> Action:
        self.entered.set()
        if not self.release.wait(5):
            raise RuntimeError("test did not release BlockingLLM")
        return Action(ActionKind.FINISH)


class FailingLLM:
    def __init__(self, message: str) -> None:
        self.message = message

    def decide(self, context: dict[str, Any]) -> Action:
        raise RuntimeError(self.message)


class BlockingToolDispatcher:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def execute(self, action: Action) -> ToolResult:
        self.entered.set()
        if not self.release.wait(2):
            raise RuntimeError("test did not release BlockingToolDispatcher")
        return ToolResult(True, "blocked tool completed")


class FakeRuntimeFactory:
    def __init__(
        self,
        workspace: Path,
        real_llm: Any | None = None,
        real_tools: Any | None = None,
        close_error: Exception | None = None,
        close_entered: threading.Event | None = None,
        close_release: threading.Event | None = None,
    ) -> None:
        self.workspace = workspace
        self.real_llm = real_llm
        self.real_tools = real_tools
        self.close_error = close_error
        self.close_entered = close_entered
        self.close_release = close_release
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
            self.real_tools or ToolDispatcher(self.workspace),
            max_steps=max_steps,
            observer=observer,
            should_cancel=should_cancel,
        )
        def close() -> None:
            if self.close_entered is not None:
                self.close_entered.set()
            if self.close_release is not None and not self.close_release.wait(5):
                raise RuntimeError("test did not release runtime cleanup")
            self.close_calls.append(task)
            if self.close_error is not None:
                raise self.close_error

        return RuntimeHandle(
            task,
            harness,
            self.workspace.name,
            close,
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


def test_initial_terminal_status_stays_hidden_until_runtime_cleanup_finishes(
    tmp_path: Path,
) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    factory = FakeRuntimeFactory(
        tmp_path,
        close_entered=close_entered,
        close_release=close_release,
    )
    manager = SessionManager(factory)
    created = manager.create_scripted("finish")
    assert close_entered.wait(1)

    try:
        assert manager.get(created.session_id).status == "running"
        with pytest.raises(TimeoutError, match="^session is still running$"):
            manager.wait(created.session_id, timeout_seconds=0.01)
    finally:
        close_release.set()

    final = manager.wait(created.session_id, timeout_seconds=2)
    assert final.status == "completed"
    assert manager.get(created.session_id).status == "completed"
    assert factory.close_calls == ["finish"]


def test_create_rejects_a_second_session_while_runtime_cleanup_is_blocked(
    tmp_path: Path,
) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    factory = FakeRuntimeFactory(
        tmp_path,
        close_entered=close_entered,
        close_release=close_release,
    )
    manager = SessionManager(factory)
    first = manager.create_scripted("first")
    assert close_entered.wait(1)
    second = None

    try:
        with pytest.raises(SessionConflict, match="^another session is active$"):
            second = manager.create_scripted("second")
    finally:
        close_release.set()
        manager.wait(first.session_id, timeout_seconds=2)
        if second is not None:
            manager.wait(second.session_id, timeout_seconds=2)


def test_continuation_terminal_status_stays_hidden_until_cleanup_finishes(
    tmp_path: Path,
) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    factory = FakeRuntimeFactory(
        tmp_path,
        close_entered=close_entered,
        close_release=close_release,
    )
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    manager.resolve_approval(
        created.session_id,
        pending.pending_approval["approval_id"],
        approved=True,
    )
    assert close_entered.wait(1)

    try:
        assert manager.get(created.session_id).status == "running"
        with pytest.raises(SessionConflict, match="^another session is active$"):
            manager.create_scripted("second")
        with pytest.raises(TimeoutError, match="^session is still running$"):
            manager.wait(created.session_id, timeout_seconds=0.01)
    finally:
        close_release.set()

    assert manager.wait(created.session_id, timeout_seconds=2).status == "completed"
    assert factory.close_calls == ["approval"]


@pytest.mark.parametrize(("terminal_operation", "terminal_status"), [
    ("deny", "denied"),
    ("cancel", "cancelled"),
])
def test_synchronous_terminal_paths_publish_only_after_cleanup(
    tmp_path: Path,
    terminal_operation: str,
    terminal_status: str,
) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    factory = FakeRuntimeFactory(
        tmp_path,
        close_entered=close_entered,
        close_release=close_release,
    )
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None
    returned = []
    errors = []

    def finish_synchronously() -> None:
        try:
            if terminal_operation == "deny":
                returned.append(manager.resolve_approval(
                    created.session_id,
                    pending.pending_approval["approval_id"],
                    approved=False,
                ))
            else:
                returned.append(manager.cancel(created.session_id))
        except Exception as exc:
            errors.append(exc)

    finisher = threading.Thread(target=finish_synchronously)
    finisher.start()
    assert close_entered.wait(1)

    try:
        assert manager.get(created.session_id).status == "running"
        with pytest.raises(SessionConflict, match="^another session is active$"):
            manager.create_scripted("second")
        with pytest.raises(TimeoutError, match="^session is still running$"):
            manager.wait(created.session_id, timeout_seconds=0.01)
    finally:
        close_release.set()
        finisher.join(2)

    assert not finisher.is_alive()
    assert errors == []
    assert returned[0].status == terminal_status
    assert manager.get(created.session_id).status == terminal_status
    assert factory.close_calls == ["approval"]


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


def test_get_remains_responsive_while_an_approved_tool_is_running(tmp_path: Path) -> None:
    manager, tools, _, created, approval_id = _blocking_approval_session(tmp_path)
    resolve_done = threading.Event()
    get_done = threading.Event()
    returned_views = []

    resolver = threading.Thread(
        target=lambda: (manager.resolve_approval(created.session_id, approval_id, True), resolve_done.set()),
    )
    resolver.start()
    assert tools.entered.wait(1)
    reader = threading.Thread(
        target=lambda: (returned_views.append(manager.get(created.session_id)), get_done.set()),
    )
    reader.start()

    try:
        assert get_done.wait(1)
        assert returned_views[0].session_id == created.session_id
    finally:
        tools.release.set()
        resolver.join(2)
        reader.join(2)
    assert resolve_done.is_set()


def test_cancel_during_approved_tool_is_seen_at_the_next_harness_boundary(
    tmp_path: Path,
) -> None:
    manager, tools, llm, created, approval_id = _blocking_approval_session(tmp_path)
    cancel_done = threading.Event()
    resolver = threading.Thread(
        target=lambda: manager.resolve_approval(created.session_id, approval_id, True),
    )
    resolver.start()
    assert tools.entered.wait(1)
    canceller = threading.Thread(
        target=lambda: (manager.cancel(created.session_id), cancel_done.set()),
    )
    canceller.start()

    try:
        assert cancel_done.wait(1)
    finally:
        tools.release.set()
        resolver.join(2)
        canceller.join(2)

    final = manager.wait(created.session_id, timeout_seconds=2)
    assert final.status == "cancelled"
    assert len(llm.contexts) == 1


def _blocking_approval_session(
    tmp_path: Path,
) -> tuple[SessionManager, BlockingToolDispatcher, ScriptedMockLLM, Any, str]:
    tools = BlockingToolDispatcher()
    llm = ScriptedMockLLM([
        Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
        Action(ActionKind.FINISH),
    ])
    manager = SessionManager(FakeRuntimeFactory(tmp_path, real_llm=llm, real_tools=tools))
    created = manager.create_real("approval task", max_steps=5)
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None
    return manager, tools, llm, created, pending.pending_approval["approval_id"]


@pytest.mark.parametrize("failure_stage", ["construct", "start"])
def test_initial_worker_startup_failure_closes_runtime_without_ghost_session(
    factory: FakeRuntimeFactory,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    manager = SessionManager(factory)
    with monkeypatch.context() as patch:
        _make_thread_creation_fail(patch, failure_stage)
        with pytest.raises(RuntimeError, match=f"^thread {failure_stage} failed$"):
            manager.create_scripted("broken")

    assert factory.close_calls == ["broken"]
    healthy = manager.create_scripted("healthy")
    assert manager.wait(healthy.session_id, timeout_seconds=2).status == "completed"


@pytest.mark.parametrize("failure_stage", ["construct", "start"])
def test_continuation_worker_startup_failure_is_safe_and_joinable(
    factory: FakeRuntimeFactory,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    tools = BlockingToolDispatcher()
    tools.release.set()
    llm = ScriptedMockLLM([
        Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
        Action(ActionKind.FINISH),
    ])
    runtime_factory = FakeRuntimeFactory(factory.workspace, real_llm=llm, real_tools=tools)
    manager = SessionManager(runtime_factory)
    created = manager.create_real("approval", max_steps=5)
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    with monkeypatch.context() as patch:
        _make_thread_creation_fail(patch, failure_stage)
        failed = manager.resolve_approval(
            created.session_id,
            pending.pending_approval["approval_id"],
            approved=True,
        )

    assert failed.status == "failed"
    assert manager.wait(created.session_id, timeout_seconds=0).status == "failed"
    assert runtime_factory.close_calls == ["approval"]
    error = manager.events(created.session_id, after_sequence=0)[-1]
    assert error["event"] == "error"
    assert error["reason"] == "session execution failed"
    assert error["data"]["error_type"] == "RuntimeError"


def _make_thread_creation_fail(
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    if failure_stage == "construct":
        def fail_construction(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError("thread construct failed")

        monkeypatch.setattr(web_sessions.threading, "Thread", fail_construction)
        return

    class StartFailingThread:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def start(self) -> None:
            raise RuntimeError("thread start failed")

        def join(self, timeout: float | None = None) -> None:
            raise RuntimeError("cannot join thread before it is started")

        def is_alive(self) -> bool:
            return False

    monkeypatch.setattr(web_sessions.threading, "Thread", StartFailingThread)


@pytest.mark.parametrize("terminal_operation", ["deny", "cancel"])
def test_close_failure_returns_the_final_failed_session_view(
    tmp_path: Path,
    terminal_operation: str,
) -> None:
    secret = "private close detail"
    factory = FakeRuntimeFactory(tmp_path, close_error=OSError(secret))
    manager = SessionManager(factory)
    created = manager.create_scripted("approval")
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    if terminal_operation == "deny":
        returned = manager.resolve_approval(
            created.session_id,
            pending.pending_approval["approval_id"],
            approved=False,
        )
    else:
        returned = manager.cancel(created.session_id)

    stored = manager.get(created.session_id)
    assert returned == stored
    assert returned.status == "failed"
    assert factory.close_calls == ["approval"]
    error = manager.events(created.session_id, after_sequence=0)[-1]
    assert error["event"] == "error"
    assert error["data"]["error_type"] == "OSError"
    assert secret not in json.dumps(error)


def test_close_failure_is_the_first_and_only_visible_terminal_status(
    tmp_path: Path,
) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    secret = "private close detail"
    factory = FakeRuntimeFactory(
        tmp_path,
        close_error=OSError(secret),
        close_entered=close_entered,
        close_release=close_release,
    )
    manager = SessionManager(factory)
    created = manager.create_scripted("finish")
    assert close_entered.wait(1)

    try:
        assert manager.get(created.session_id).status == "running"
    finally:
        close_release.set()

    first_terminal = manager.wait(created.session_id, timeout_seconds=2)
    later_view = manager.get(created.session_id)
    errors = [
        event for event in manager.events(created.session_id, after_sequence=0)
        if event["event"] == "error"
    ]

    assert first_terminal.status == "failed"
    assert later_view.status == "failed"
    assert len(errors) == 1
    assert errors[0]["data"] == {"error_type": "OSError"}
    assert secret not in json.dumps(errors)
    assert factory.close_calls == ["finish"]


def test_wait_during_continuation_start_never_joins_an_unstarted_worker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tools = BlockingToolDispatcher()
    tools.release.set()
    llm = ScriptedMockLLM([
        Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
        Action(ActionKind.FINISH),
    ])
    manager = SessionManager(FakeRuntimeFactory(tmp_path, real_llm=llm, real_tools=tools))
    created = manager.create_real("approval", max_steps=5)
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    real_thread = threading.Thread
    start_entered = threading.Event()
    allow_start = threading.Event()

    class BlockingStartThread:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            self.inner = real_thread(*args, **kwargs)
            self.started = False

        def start(self) -> None:
            start_entered.set()
            if not allow_start.wait(5):
                raise RuntimeError("test did not release worker start")
            self.inner.start()
            self.started = True

        def join(self, timeout: float | None = None) -> None:
            if not self.started:
                raise RuntimeError("cannot join thread before it is started")
            self.inner.join(timeout)

        def is_alive(self) -> bool:
            return self.inner.is_alive()

    resolve_errors = []
    wait_errors = []
    waited_views = []
    wait_entered = threading.Event()
    wait_done = threading.Event()

    def resolve() -> None:
        try:
            manager.resolve_approval(
                created.session_id,
                pending.pending_approval["approval_id"],
                approved=True,
            )
        except Exception as exc:
            resolve_errors.append(exc)

    def wait_for_session() -> None:
        wait_entered.set()
        try:
            waited_views.append(manager.wait(created.session_id, timeout_seconds=2))
        except Exception as exc:
            wait_errors.append(exc)
        finally:
            wait_done.set()

    resolver = real_thread(target=resolve)
    with monkeypatch.context() as patch:
        patch.setattr(web_sessions.threading, "Thread", BlockingStartThread)
        resolver.start()
        assert start_entered.wait(1)
        waiter = real_thread(target=wait_for_session)
        waiter.start()
        assert wait_entered.wait(1)
        try:
            assert not wait_done.wait(0.1)
        finally:
            allow_start.set()
            resolver.join(2)
            waiter.join(2)

    assert resolve_errors == []
    assert wait_errors == []
    assert waited_views[0].status == "completed"


def test_wait_during_continuation_start_failure_never_returns_running_without_worker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tools = BlockingToolDispatcher()
    tools.release.set()
    llm = ScriptedMockLLM([
        Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
        Action(ActionKind.FINISH),
    ])
    factory = FakeRuntimeFactory(tmp_path, real_llm=llm, real_tools=tools)
    manager = SessionManager(factory)
    created = manager.create_real("approval", max_steps=5)
    pending = manager.wait(created.session_id, timeout_seconds=2)
    assert pending.pending_approval is not None

    real_thread = threading.Thread
    failure_projection_entered = threading.Event()
    allow_failure_projection = threading.Event()
    original_fail_record = manager._fail_record

    def delayed_fail_record(record: Any, exc: Exception) -> None:
        failure_projection_entered.set()
        if not allow_failure_projection.wait(5):
            raise RuntimeError("test did not release failure projection")
        original_fail_record(record, exc)

    class StartFailingThread:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def start(self) -> None:
            raise RuntimeError("thread start failed")

        def join(self, timeout: float | None = None) -> None:
            raise RuntimeError("cannot join thread before it is started")

        def is_alive(self) -> bool:
            return False

    resolve_errors = []
    wait_errors = []
    waited_views = []
    wait_done = threading.Event()

    def resolve() -> None:
        try:
            manager.resolve_approval(
                created.session_id,
                pending.pending_approval["approval_id"],
                approved=True,
            )
        except Exception as exc:
            resolve_errors.append(exc)

    def wait_for_session() -> None:
        try:
            waited_views.append(manager.wait(created.session_id, timeout_seconds=2))
        except Exception as exc:
            wait_errors.append(exc)
        finally:
            wait_done.set()

    resolver = real_thread(target=resolve)
    with monkeypatch.context() as patch:
        patch.setattr(manager, "_fail_record", delayed_fail_record)
        patch.setattr(web_sessions.threading, "Thread", StartFailingThread)
        resolver.start()
        assert failure_projection_entered.wait(1)
        waiter = real_thread(target=wait_for_session)
        waiter.start()
        wait_done.wait(1)
        allow_failure_projection.set()
        resolver.join(2)
        waiter.join(2)

    assert resolve_errors == []
    assert wait_errors == []
    assert waited_views[0].status == "failed"
    assert factory.close_calls == ["approval"]
    assert manager.events(created.session_id, after_sequence=0)[-1]["event"] == "error"
