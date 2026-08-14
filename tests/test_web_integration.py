import json
import threading
import time
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import safe_harness
import pytest

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, ToolResult
from safe_harness.tools import ToolDispatcher
from safe_harness.web_api import WebApplication, WebRequest
from safe_harness.web_runtime import LocalRuntimeFactory, RuntimeHandle
from safe_harness.web_sessions import SessionManager


_HOST = "127.0.0.1:8765"
_TERMINAL_STATUSES = {"completed", "failed", "denied", "max_steps", "cancelled"}


class _TokenParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.token: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "meta" and attributes.get("name") == "safe-harness-token":
            self.token = attributes.get("content")


class _BlockingToolDispatcher:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def execute(self, action: Action) -> ToolResult:
        self.entered.set()
        if not self.release.wait(5):
            raise RuntimeError("integration test did not release the active tool step")
        return ToolResult(True, "controlled tool step completed")


class _ThrowingLLM:
    def __init__(self, message: str) -> None:
        self.message = message

    def decide(self, context: dict[str, Any]) -> Action:
        raise RuntimeError(self.message)


class _WrappedPosixUrlToolDispatcher:
    def execute(self, action: Action) -> ToolResult:
        return ToolResult(
            True,
            "wrapped URL path probe completed",
            {
                "stdout": (
                    "query=https://example.test/report"
                    "?workspace=[/private-authenticated-projection-root/workspace]"
                    "&view=summary\n"
                    "fragment=https://example.test/"
                    "#root={/private-authenticated-projection-root/workspace}\n"
                )
            },
        )


class _FakeRuntimeFactory:
    def __init__(
        self,
        workspace: Path,
        llm: Any,
        tools: Any,
        close_entered: threading.Event | None = None,
        close_release: threading.Event | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self.workspace = workspace
        self.llm = llm
        self.tools = tools
        self.close_entered = close_entered
        self.close_release = close_release
        self.close_error = close_error
        self.close_calls = 0

    def safe_config(self) -> dict[str, Any]:
        return {
            "workspace_label": self.workspace.name,
            "real_llm_configured": False,
            "max_steps_min": 1,
            "max_steps_max": 50,
        }

    def create_real(
        self,
        task: str,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        return self._runtime(task, max_steps, observer, should_cancel)

    def create_scripted(
        self,
        scenario_id: str,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        return self._runtime(scenario_id, 3, observer, should_cancel)

    def _runtime(
        self,
        task: str,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle:
        harness = AgentHarness(
            self.llm,
            Guardrail(self.workspace),
            self.tools,
            max_steps=max_steps,
            observer=observer,
            should_cancel=should_cancel,
        )

        def close() -> None:
            if self.close_entered is not None:
                self.close_entered.set()
            if self.close_release is not None and not self.close_release.wait(5):
                raise RuntimeError("integration test did not release runtime cleanup")
            self.close_calls += 1
            if self.close_error is not None:
                raise self.close_error

        return RuntimeHandle(task, harness, self.workspace.name, close)


def _application(tmp_path: Path) -> tuple[WebApplication, SessionManager]:
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(
        json.dumps({
            "version": 1,
            "max_steps": 8,
            "writable_dirs": ["src", "tests"],
            "command_allowlist": ["python -m pytest"],
            "secret_file_names": [".env", ".env.local"],
            "deny_command_rules": [],
        }),
        encoding="utf-8",
    )
    factory = LocalRuntimeFactory(
        tmp_path,
        policy_path,
        tmp_path / "missing.env",
    )
    manager = SessionManager(factory)
    app = WebApplication(
        manager,
        factory,
        Path(safe_harness.__file__).with_name("web_assets"),
    )
    return app, manager


def _fake_application(factory: _FakeRuntimeFactory) -> tuple[WebApplication, SessionManager]:
    manager = SessionManager(factory)
    app = WebApplication(
        manager,
        factory,
        Path(safe_harness.__file__).with_name("web_assets"),
    )
    return app, manager


def _json_request(
    app: WebApplication,
    method: str,
    target: str,
    token: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"host": _HOST, "x-safe-harness-token": token}
    if payload is not None:
        headers["content-type"] = "application/json"
    response = app.handle(WebRequest(method, target, headers, body))
    return response.status, json.loads(response.body)


def _injected_token(app: WebApplication) -> str:
    response = app.handle(WebRequest("GET", "/", {"host": _HOST}, b""))
    assert response.status == 200
    parser = _TokenParser()
    parser.feed(response.body.decode("utf-8"))
    assert parser.token
    return parser.token


def _poll_terminal(
    app: WebApplication,
    manager: SessionManager,
    session_id: str,
    token: str,
    timeout_seconds: float = 5.0,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    deadline = time.monotonic() + timeout_seconds
    cursor = 0
    events: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        event_status, event_payload = _json_request(
            app,
            "GET",
            f"/api/v1/sessions/{session_id}/events?after={cursor}",
            token,
        )
        assert event_status == 200
        batch = event_payload["events"]
        events.extend(batch)
        if batch:
            cursor = batch[-1]["sequence"]

        session_status, session = _json_request(
            app,
            "GET",
            f"/api/v1/sessions/{session_id}",
            token,
        )
        assert session_status == 200
        if session["status"] in _TERMINAL_STATUSES:
            tail_status, tail_payload = _json_request(
                app,
                "GET",
                f"/api/v1/sessions/{session_id}/events?after={cursor}",
                token,
            )
            assert tail_status == 200
            events.extend(tail_payload["events"])
            settled = manager.wait(
                session_id,
                timeout_seconds=max(0.0, deadline - time.monotonic()),
            )
            assert settled.status == session["status"]
            assert not _session_worker_is_alive(session_id)
            return session, events
        time.sleep(0.01)
    raise AssertionError(f"session {session_id} did not become terminal within {timeout_seconds}s")


def _poll_status(
    app: WebApplication,
    manager: SessionManager,
    session_id: str,
    token: str,
    expected: set[str],
    timeout_seconds: float = 5.0,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last_session: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        status, last_session = _json_request(
            app,
            "GET",
            f"/api/v1/sessions/{session_id}",
            token,
        )
        assert status == 200
        if last_session["status"] in expected:
            settled = manager.wait(
                session_id,
                timeout_seconds=max(0.0, deadline - time.monotonic()),
            )
            assert settled.status == last_session["status"]
            assert not _session_worker_is_alive(session_id)
            return last_session
        time.sleep(0.01)
    raise AssertionError(
        f"session {session_id} did not reach {sorted(expected)}; last={last_session}"
    )


def _pytest_rootdirs(events: list[dict[str, Any]]) -> list[str]:
    outputs = (
        event.get("data", {}).get(field, "")
        for event in events
        if event.get("event") == "tool_result" and event.get("action") == "run_tests"
        for field in ("stdout", "stderr")
    )
    return [
        line.removeprefix("rootdir:").strip()
        for output in outputs
        for line in output.splitlines()
        if line.startswith("rootdir:")
    ]


def _session_worker_is_alive(session_id: str) -> bool:
    expected_name = f"web-session-{session_id}"
    return any(
        worker.name == expected_name and worker.is_alive()
        for worker in threading.enumerate()
    )


def test_scripted_repair_runs_through_authenticated_api(tmp_path: Path) -> None:
    marker = tmp_path / "must-not-change.txt"
    marker.write_text("original", encoding="utf-8")
    app, _manager = _application(tmp_path)
    token = _injected_token(app)

    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "test-repair"},
    )
    assert status == 201

    final, events = _poll_terminal(app, _manager, created["session_id"], token)
    serialized_events = json.dumps(events)
    semantic_events = [
        (event["event"], event.get("action"), event.get("ok"), event.get("status"))
        for event in events
        if event["event"] in {"tool_result", "finished"}
    ]

    assert final["status"] == "completed"
    assert semantic_events == [
        ("tool_result", "run_tests", False, None),
        ("tool_result", "read_file", True, None),
        ("tool_result", "write_file", True, None),
        ("tool_result", "run_tests", True, None),
        ("finished", None, None, "completed"),
    ]
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert marker.read_text(encoding="utf-8") == "original"
    assert str(tmp_path.resolve()) not in serialized_events
    rootdirs = _pytest_rootdirs(events)
    assert rootdirs, "real pytest output did not expose a rootdir field to verify"
    assert all(
        not PurePosixPath(rootdir).is_absolute()
        and not PureWindowsPath(rootdir).is_absolute()
        and not rootdir.startswith("\\")
        for rootdir in rootdirs
    ), rootdirs
    assert token not in serialized_events
    assert '"content"' not in serialized_events


def test_real_missing_file_path_is_absent_from_events_and_audit_payload(
    tmp_path: Path,
) -> None:
    factory = _FakeRuntimeFactory(
        tmp_path,
        ScriptedMockLLM([
            Action(ActionKind.READ_FILE, {"path": "missing.txt"}),
            Action(ActionKind.FINISH),
        ]),
        ToolDispatcher(tmp_path),
    )
    app, manager = _fake_application(factory)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "real", "task": "read a missing file", "max_steps": 3},
    )
    assert status == 201

    final, events = _poll_terminal(app, manager, created["session_id"], token)
    audit_status, audit = _json_request(
        app,
        "GET",
        f"/api/v1/sessions/{created['session_id']}/audit",
        token,
    )
    serialized = json.dumps({"events": events, "audit": audit}, sort_keys=True)
    escaped_workspace = json.dumps(str(tmp_path.resolve()))[1:-1]
    escaped_temp_root = json.dumps(str(tmp_path.parent.resolve()))[1:-1]

    assert final["status"] == "completed"
    assert audit_status == 200
    assert escaped_workspace not in serialized
    assert escaped_temp_root not in serialized
    assert tmp_path.name not in serialized
    assert tmp_path.parent.name not in serialized
    assert "[REDACTED]" in serialized


def test_wrapped_posix_url_paths_are_absent_from_authenticated_events_and_audit(
    tmp_path: Path,
) -> None:
    distinctive_root = "/private-authenticated-projection-root"
    factory = _FakeRuntimeFactory(
        tmp_path,
        ScriptedMockLLM([
            Action(ActionKind.RUN_TESTS),
            Action(ActionKind.FINISH),
        ]),
        _WrappedPosixUrlToolDispatcher(),
    )
    app, manager = _fake_application(factory)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "real", "task": "project wrapped URL paths", "max_steps": 3},
    )
    assert status == 201

    final, _events = _poll_terminal(app, manager, created["session_id"], token)
    events_status, events_payload = _json_request(
        app,
        "GET",
        f"/api/v1/sessions/{created['session_id']}/events?after=0",
        token,
    )
    audit_status, audit = _json_request(
        app,
        "GET",
        f"/api/v1/sessions/{created['session_id']}/audit",
        token,
    )
    serialized_events = json.dumps(events_payload, sort_keys=True)
    serialized_audit = json.dumps(audit, sort_keys=True)

    assert final["status"] == "completed"
    assert events_status == 200
    assert audit_status == 200
    assert distinctive_root not in serialized_events
    assert distinctive_root not in serialized_audit
    assert "[REDACTED]" in serialized_events
    assert "[REDACTED]" in serialized_audit


def test_human_approval_executes_once_only_after_authenticated_approval(
    tmp_path: Path,
) -> None:
    app, _manager = _application(tmp_path)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "human-approval"},
    )
    assert status == 201
    session_id = created["session_id"]

    pending = _poll_status(app, _manager, session_id, token, {"awaiting_approval"})
    before_status, before_payload = _json_request(
        app,
        "GET",
        f"/api/v1/sessions/{session_id}/events?after=0",
        token,
    )
    assert before_status == 200
    assert not any(event["event"] == "tool_result" for event in before_payload["events"])
    assert pending["pending_approval"] is not None

    decision_status, _decision = _json_request(
        app,
        "POST",
        f"/api/v1/sessions/{session_id}/approval",
        token,
        {
            "approval_id": pending["pending_approval"]["approval_id"],
            "approved": True,
        },
    )
    assert decision_status == 200

    final, events = _poll_terminal(app, _manager, session_id, token)
    tool_results = [event for event in events if event["event"] == "tool_result"]
    assert final["status"] == "completed"
    assert len(tool_results) == 1
    assert tool_results[0]["action"] == "run_command"
    assert tool_results[0]["ok"] is True
    assert events[-1]["event"] == "finished"
    assert events[-1]["status"] == "completed"


def test_human_rejection_denies_without_executing_the_tool(tmp_path: Path) -> None:
    app, _manager = _application(tmp_path)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "human-approval"},
    )
    assert status == 201
    session_id = created["session_id"]

    pending = _poll_status(app, _manager, session_id, token, {"awaiting_approval"})
    before_status, before_payload = _json_request(
        app,
        "GET",
        f"/api/v1/sessions/{session_id}/events?after=0",
        token,
    )
    assert before_status == 200
    assert not any(event["event"] == "tool_result" for event in before_payload["events"])
    assert pending["pending_approval"] is not None

    decision_status, rejected = _json_request(
        app,
        "POST",
        f"/api/v1/sessions/{session_id}/approval",
        token,
        {
            "approval_id": pending["pending_approval"]["approval_id"],
            "approved": False,
        },
    )
    assert decision_status == 200
    assert rejected["status"] == "denied"

    final, events = _poll_terminal(app, _manager, session_id, token)
    assert final["status"] == "denied"
    assert events[-1]["event"] == "approval_rejected"
    assert not any(event["event"] == "tool_result" for event in events)


def test_authenticated_cancel_during_an_active_tool_step_becomes_cancelled(
    tmp_path: Path,
) -> None:
    tools = _BlockingToolDispatcher()
    factory = _FakeRuntimeFactory(
        tmp_path,
        ScriptedMockLLM([
            Action(ActionKind.READ_FILE, {"path": "controlled.txt"}),
            Action(ActionKind.FINISH),
        ]),
        tools,
    )
    app, _manager = _fake_application(factory)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "cancel-active-step"},
    )
    assert status == 201

    try:
        assert tools.entered.wait(2), "controlled tool step did not start"
        cancel_status, cancelling = _json_request(
            app,
            "POST",
            f"/api/v1/sessions/{created['session_id']}/cancel",
            token,
            {},
        )
        assert cancel_status == 202
        assert cancelling["status"] == "running"
    finally:
        tools.release.set()

    final, events = _poll_terminal(app, _manager, created["session_id"], token)
    assert final["status"] == "cancelled"
    assert [event["event"] for event in events].count("cancelled") == 1
    assert not any(event["event"] == "finished" for event in events)
    assert factory.close_calls == 1
    assert not _session_worker_is_alive(created["session_id"])


def test_throwing_llm_becomes_a_bounded_safe_api_error(tmp_path: Path) -> None:
    fake_secret = "private-integration-secret-never-project"
    factory = _FakeRuntimeFactory(
        tmp_path,
        _ThrowingLLM(f"provider exploded: {fake_secret}"),
        ToolDispatcher(tmp_path),
    )
    app, _manager = _fake_application(factory)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "throwing-llm"},
    )
    assert status == 201

    final, events = _poll_terminal(app, _manager, created["session_id"], token)
    errors = [event for event in events if event["event"] == "error"]
    serialized = json.dumps(events)

    assert final["status"] == "failed"
    assert len(errors) == 1
    assert set(errors[0]) == {"sequence", "trace_id", "event", "reason", "data"}
    assert errors[0]["reason"] == "session execution failed"
    assert errors[0]["data"] == {"error_type": "RuntimeError"}
    assert len(json.dumps(errors[0])) < 512
    assert fake_secret not in serialized
    assert "traceback" not in serialized.lower()
    assert str(tmp_path.resolve()) not in serialized
    assert factory.close_calls == 1
    assert not _session_worker_is_alive(created["session_id"])


def test_api_hides_terminal_and_rejects_create_while_cleanup_is_blocked(
    tmp_path: Path,
) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    factory = _FakeRuntimeFactory(
        tmp_path,
        ScriptedMockLLM([Action(ActionKind.FINISH)]),
        ToolDispatcher(tmp_path),
        close_entered,
        close_release,
    )
    app, manager = _fake_application(factory)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "cleanup-race"},
    )
    assert status == 201
    assert close_entered.wait(2), "runtime cleanup did not reach the controlled barrier"

    try:
        visible_status, visible = _json_request(
            app, "GET", f"/api/v1/sessions/{created['session_id']}", token,
        )
        second_status, second = _json_request(
            app,
            "POST",
            "/api/v1/sessions",
            token,
            {"mode": "scripted", "scenario_id": "second"},
        )
        with pytest.raises(TimeoutError, match="^session is still running$"):
            manager.wait(created["session_id"], timeout_seconds=0.01)

        assert visible_status == 200
        assert visible["status"] == "running"
        assert second_status == 409
        assert second == {
            "error": {"code": "conflict", "message": "session state conflict"}
        }
    finally:
        close_release.set()

    final, _events = _poll_terminal(
        app,
        manager,
        created["session_id"],
        token,
    )
    repeated_status, repeated = _json_request(
        app, "GET", f"/api/v1/sessions/{created['session_id']}", token,
    )

    assert final["status"] == "completed"
    assert repeated_status == 200
    assert repeated["status"] == "completed"
    assert factory.close_calls == 1
    assert not _session_worker_is_alive(created["session_id"])


def test_api_close_failure_is_the_first_visible_terminal_result(tmp_path: Path) -> None:
    close_entered = threading.Event()
    close_release = threading.Event()
    factory = _FakeRuntimeFactory(
        tmp_path,
        ScriptedMockLLM([Action(ActionKind.FINISH)]),
        ToolDispatcher(tmp_path),
        close_entered,
        close_release,
        OSError("private cleanup detail"),
    )
    app, manager = _fake_application(factory)
    token = _injected_token(app)
    status, created = _json_request(
        app,
        "POST",
        "/api/v1/sessions",
        token,
        {"mode": "scripted", "scenario_id": "cleanup-failure"},
    )
    assert status == 201
    assert close_entered.wait(2), "runtime cleanup did not reach the controlled barrier"

    try:
        visible_status, visible = _json_request(
            app, "GET", f"/api/v1/sessions/{created['session_id']}", token,
        )
        assert visible_status == 200
        assert visible["status"] == "running"
    finally:
        close_release.set()

    first_terminal, events = _poll_terminal(
        app,
        manager,
        created["session_id"],
        token,
    )
    repeated_status, repeated = _json_request(
        app, "GET", f"/api/v1/sessions/{created['session_id']}", token,
    )
    errors = [event for event in events if event["event"] == "error"]

    assert first_terminal["status"] == "failed"
    assert repeated_status == 200
    assert repeated["status"] == "failed"
    assert len(errors) == 1
    assert errors[0]["data"] == {"error_type": "OSError"}
    assert "private cleanup detail" not in json.dumps(events)
    assert factory.close_calls == 1
    assert not _session_worker_is_alive(created["session_id"])
