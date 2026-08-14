"""Thread-safe in-memory session state for the local Web interface."""
from __future__ import annotations

import secrets
import threading
import time
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .models import RunState, RunStatus
from .web_events import project_event, project_pending_action
from .web_runtime import RuntimeFactory, RuntimeHandle


class SessionError(Exception):
    """Base class for typed session errors."""


class SessionNotFound(SessionError):
    """Raised when a session ID is unknown."""


class SessionConflict(SessionError):
    """Raised when a session operation conflicts with current state."""


@dataclass(frozen=True)
class SessionView:
    session_id: str
    trace_id: str
    status: str
    step: int
    workspace_label: str
    pending_approval: dict[str, Any] | None
    created_at: str
    updated_at: str


@dataclass
class _SessionRecord:
    session_id: str
    runtime: RuntimeHandle
    created_at: str
    updated_at: str
    status: str = "running"
    trace_id: str = ""
    step: int = 0
    state: RunState | None = None
    pending_approval: dict[str, Any] | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    worker: threading.Thread | None = None
    worker_ready: threading.Event | None = None
    cancel_event: threading.Event | None = None
    closed: bool = False
    approval_in_progress: bool = False
    lifecycle: str = "active"
    pending_terminal_status: str | None = None
    finalization_done: threading.Event = field(default_factory=threading.Event)


class SessionManager:
    def __init__(self, factory: RuntimeFactory) -> None:
        self._factory = factory
        self._lock = threading.RLock()
        self._sessions: dict[str, _SessionRecord] = {}

    def create_real(self, task: str, max_steps: int) -> SessionView:
        return self._create(
            lambda observer, should_cancel: self._factory.create_real(
                task, max_steps, observer, should_cancel,
            )
        )

    def create_scripted(self, scenario_id: str) -> SessionView:
        return self._create(
            lambda observer, should_cancel: self._factory.create_scripted(
                scenario_id, observer, should_cancel,
            )
        )

    def _create(self, build_runtime: Any) -> SessionView:
        session_id = secrets.token_urlsafe(18)
        cancel_event = threading.Event()
        runtime: RuntimeHandle | None = None
        record: _SessionRecord | None = None

        def observer(event: dict[str, Any]) -> None:
            self._record_event(session_id, event)

        try:
            with self._lock:
                if any(current.lifecycle != "terminal" for current in self._sessions.values()):
                    raise SessionConflict("another session is active")
                self._evict_oldest_terminal()
                runtime = build_runtime(observer, cancel_event.is_set)
                now = _timestamp()
                record = _SessionRecord(session_id, runtime, now, now, cancel_event=cancel_event)
                worker = threading.Thread(
                    target=self._run_initial,
                    args=(record,),
                    daemon=True,
                    name=f"web-session-{session_id}",
                )
                record.worker = worker
                record.worker_ready = threading.Event()
                self._sessions[session_id] = record
                worker.start()
                record.worker_ready.set()
        except SessionError:
            raise
        except Exception:
            if runtime is not None:
                with self._lock:
                    self._sessions.pop(session_id, None)
                    if record is not None:
                        record.closed = True
                try:
                    runtime.close()
                except Exception:
                    pass
            raise
        return self.get(session_id)

    def get(self, session_id: str) -> SessionView:
        with self._lock:
            return self._view(self._record_for(session_id))

    def events(self, session_id: str, after_sequence: int) -> list[dict[str, Any]]:
        with self._lock:
            record = self._record_for(session_id)
            return deepcopy([
                event for event in record.events if event["sequence"] > after_sequence
            ])

    def wait(self, session_id: str, timeout_seconds: float) -> SessionView:
        deadline = time.monotonic() + timeout_seconds
        while True:
            with self._lock:
                record = self._record_for(session_id)
                worker_ready = record.worker_ready
                worker = record.worker
            if (
                worker_ready is not None
                and not worker_ready.wait(max(0.0, deadline - time.monotonic()))
            ):
                raise TimeoutError("session is still running")
            with self._lock:
                record = self._record_for(session_id)
                if record.worker_ready is worker_ready:
                    worker = record.worker
                    break
        if worker is not None:
            worker.join(max(0.0, deadline - time.monotonic()))
            if worker.is_alive():
                raise TimeoutError("session is still running")
        with self._lock:
            record = self._record_for(session_id)
            finalization_done = (
                record.finalization_done if record.lifecycle == "finalizing" else None
            )
        if (
            finalization_done is not None
            and not finalization_done.wait(max(0.0, deadline - time.monotonic()))
        ):
            raise TimeoutError("session is still running")
        return self.get(session_id)

    def resolve_approval(self, session_id: str, approval_id: str, approved: bool) -> SessionView:
        worker: threading.Thread | None = None
        try:
            with self._lock:
                record = self._record_for(session_id)
                pending = record.pending_approval
                if (
                    record.status != RunStatus.AWAITING_APPROVAL.value
                    or pending is None
                    or pending.get("approval_id") != approval_id
                ):
                    raise SessionConflict("approval is no longer pending")
                record.pending_approval = None
                if record.state is None:
                    raise SessionConflict("approval is no longer pending")
                record.approval_in_progress = True
                state = record.state
            state = record.runtime.harness.resolve_approval(state, approved)
            with self._lock:
                record.approval_in_progress = False
                self._apply_state_locked(record, state)
                if state.status == RunStatus.RUNNING:
                    worker = threading.Thread(
                        target=self._run_continuation,
                        args=(record,),
                        daemon=True,
                        name=f"web-session-{session_id}",
                    )
                    record.worker = worker
                    record.worker_ready = threading.Event()
                view = self._view(record)
        except SessionError:
            raise
        except Exception as exc:
            self._fail_record(record, exc)
            self._close_if_terminal(record)
            return self.get(session_id)
        if worker is not None:
            try:
                worker.start()
            except Exception as exc:
                with self._lock:
                    if record.worker is worker:
                        record.worker = None
                    worker_ready = record.worker_ready
                self._fail_record(record, exc)
                self._close_if_terminal(record)
                if worker_ready is not None:
                    worker_ready.set()
                return self.get(session_id)
            with self._lock:
                if record.worker_ready is not None:
                    record.worker_ready.set()
        else:
            self._close_if_terminal(record)
            return self.get(session_id)
        return view

    def cancel(self, session_id: str) -> SessionView:
        try:
            with self._lock:
                record = self._record_for(session_id)
                if record.approval_in_progress:
                    if record.cancel_event is not None:
                        record.cancel_event.set()
                    return self._view(record)
                if record.status == RunStatus.RUNNING.value:
                    if record.cancel_event is not None:
                        record.cancel_event.set()
                    return self._view(record)
                if record.status != RunStatus.AWAITING_APPROVAL.value or record.state is None:
                    raise SessionConflict("session is already terminal")
                record.pending_approval = None
                state = record.runtime.harness.cancel(record.state)
                self._apply_state_locked(record, state)
                view = self._view(record)
        except SessionError:
            raise
        except Exception as exc:
            self._fail_record(record, exc)
            self._close_if_terminal(record)
            return self.get(session_id)
        self._close_if_terminal(record)
        return self.get(session_id)

    def _run_initial(self, record: _SessionRecord) -> None:
        self._run_worker(record, lambda: record.runtime.harness.run(record.runtime.task))

    def _run_continuation(self, record: _SessionRecord) -> None:
        if record.state is None:
            return
        self._run_worker(record, lambda: record.runtime.harness.continue_run(record.state))

    def _run_worker(self, record: _SessionRecord, operation: Any) -> None:
        try:
            state = operation()
            with self._lock:
                self._apply_state_locked(record, state)
        except Exception as exc:
            self._fail_record(record, exc)
        self._close_if_terminal(record)

    def _apply_state_locked(self, record: _SessionRecord, state: RunState) -> None:
        if record.lifecycle == "terminal":
            return
        record.state = state
        record.trace_id = state.trace_id
        record.step = state.step
        if state.status == RunStatus.AWAITING_APPROVAL and state.pending_action is not None:
            record.status = state.status.value
            pending = project_pending_action(
                state.pending_action,
                trace_id=state.trace_id,
                step=state.step,
                approval_id=secrets.token_urlsafe(18),
            )
            record.pending_approval = self._append_projected_locked(record, pending)
        elif state.status == RunStatus.RUNNING:
            record.status = state.status.value
        else:
            self._begin_finalization_locked(record, state.status.value)
        record.updated_at = _timestamp()

    def _fail_record(self, record: _SessionRecord, exc: Exception) -> None:
        safe_error = project_event({
            "trace_id": record.trace_id,
            "event": "error",
            "reason": "session execution failed",
            "data": {"error_type": type(exc).__name__},
        })
        with self._lock:
            if record.lifecycle == "terminal":
                return
            record.pending_approval = None
            record.approval_in_progress = False
            self._append_projected_locked(record, safe_error)
            self._begin_finalization_locked(record, RunStatus.FAILED.value)
            record.updated_at = _timestamp()

    def _close_if_terminal(self, record: _SessionRecord) -> None:
        with self._lock:
            if record.lifecycle != "finalizing":
                return
            if record.closed:
                return
            record.closed = True
        try:
            record.runtime.close()
        except Exception as exc:
            self._fail_record(record, exc)
        with self._lock:
            terminal_status = record.pending_terminal_status
            if terminal_status is None:
                terminal_status = RunStatus.FAILED.value
            record.status = terminal_status
            record.pending_terminal_status = None
            record.lifecycle = "terminal"
            record.updated_at = _timestamp()
            record.finalization_done.set()

    @staticmethod
    def _begin_finalization_locked(record: _SessionRecord, terminal_status: str) -> None:
        if record.lifecycle == "terminal":
            return
        if record.lifecycle == "finalizing":
            if terminal_status == RunStatus.FAILED.value:
                record.pending_terminal_status = terminal_status
            return
        record.lifecycle = "finalizing"
        record.pending_terminal_status = terminal_status
        record.status = RunStatus.RUNNING.value
        record.pending_approval = None
        record.approval_in_progress = False
        record.finalization_done.clear()

    def _record_event(self, session_id: str, event: dict[str, Any]) -> None:
        projected = project_event(event)
        with self._lock:
            record = self._record_for(session_id)
            self._append_projected_locked(record, projected)
            trace_id = projected.get("trace_id")
            if isinstance(trace_id, str):
                record.trace_id = trace_id
            step = projected.get("step")
            if type(step) is int:
                record.step = step
            record.updated_at = _timestamp()

    @staticmethod
    def _append_projected_locked(
        record: _SessionRecord, projected: dict[str, Any],
    ) -> dict[str, Any]:
        sequenced = {"sequence": len(record.events) + 1, **projected}
        record.events.append(sequenced)
        return sequenced

    def _record_for(self, session_id: str) -> _SessionRecord:
        try:
            return self._sessions[session_id]
        except KeyError as exc:
            raise SessionNotFound("session not found") from exc

    def _evict_oldest_terminal(self) -> None:
        terminal_ids = [
            session_id
            for session_id, record in self._sessions.items()
            if record.lifecycle == "terminal"
        ]
        while len(terminal_ids) >= 20:
            oldest_id = terminal_ids.pop(0)
            del self._sessions[oldest_id]

    @staticmethod
    def _view(record: _SessionRecord) -> SessionView:
        pending = dict(record.pending_approval) if record.pending_approval is not None else None
        return SessionView(
            session_id=record.session_id,
            trace_id=record.trace_id,
            status=record.status,
            step=record.step,
            workspace_label=record.runtime.workspace_label,
            pending_approval=pending,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
