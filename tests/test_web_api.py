import json
from pathlib import Path

import pytest

from safe_harness.web_api import WebApplication, WebRequest
from safe_harness.web_sessions import SessionConflict, SessionNotFound, SessionView


class FakeSessionManager:
    def __init__(self) -> None:
        self.conflict_on_create = False
        self.stale_approval = False

    def create_real(self, task: str, max_steps: int) -> SessionView:
        if self.conflict_on_create:
            raise SessionConflict("another session is active")
        assert (task, max_steps) == ("repair tests", 8)
        return self._view()

    def create_scripted(self, scenario_id: str) -> SessionView:
        if self.conflict_on_create:
            raise SessionConflict("another session is active")
        assert scenario_id == "test-repair"
        return self._view()

    def get(self, session_id: str) -> SessionView:
        self._require_session(session_id)
        return self._view()

    def events(self, session_id: str, after_sequence: int) -> list[dict[str, object]]:
        self._require_session(session_id)
        assert after_sequence in {0, 7}
        return [{"sequence": 8, "event": "finished", "status": "completed"}]

    def resolve_approval(
        self, session_id: str, approval_id: str, approved: bool,
    ) -> SessionView:
        self._require_session(session_id)
        if self.stale_approval:
            raise SessionConflict("approval is no longer pending")
        assert (approval_id, approved) == ("approval-1", True)
        return self._view(status="running", pending_approval=None)

    def cancel(self, session_id: str) -> SessionView:
        self._require_session(session_id)
        return self._view(status="running")

    @staticmethod
    def _require_session(session_id: str) -> None:
        if session_id != "session-1":
            raise SessionNotFound("session not found")

    @staticmethod
    def _view(
        *, status: str = "awaiting_approval", pending_approval: dict[str, object] | None = None,
    ) -> SessionView:
        if pending_approval is None and status == "awaiting_approval":
            pending_approval = {
                "sequence": 2,
                "event": "approval_required",
                "approval_id": "approval-1",
                "action": "write_file",
                "target": "src/app.py",
            }
        return SessionView(
            session_id="session-1",
            trace_id="trace-1",
            status=status,
            step=2,
            workspace_label="workspace",
            pending_approval=pending_approval,
            created_at="2026-08-08T00:00:00+00:00",
            updated_at="2026-08-08T00:00:01+00:00",
        )


class FakeConfigProvider:
    def safe_config(self) -> dict[str, object]:
        return {
            "workspace_label": "workspace",
            "real_llm_configured": True,
            "max_steps_min": 1,
            "max_steps_max": 50,
        }


class UnsafeConfigProvider(FakeConfigProvider):
    def safe_config(self) -> dict[str, object]:
        return {
            **super().safe_config(),
            "api_key": "sk-not-a-real-secret-123456789",
            "env_file": "C:/Users/alice/workspace/.env.local",
        }


@pytest.fixture
def manager() -> FakeSessionManager:
    return FakeSessionManager()


@pytest.fixture
def app(tmp_path: Path, manager: FakeSessionManager) -> WebApplication:
    return WebApplication(manager, FakeConfigProvider(), tmp_path)


def test_health_is_public_but_config_requires_the_process_token(
    app: WebApplication,
) -> None:
    health = app.handle(
        WebRequest("GET", "/api/v1/health", {"host": "127.0.0.1:8765"}, b"")
    )
    denied = app.handle(
        WebRequest("GET", "/api/v1/config", {"host": "127.0.0.1:8765"}, b"")
    )
    allowed = app.handle(WebRequest(
        "GET",
        "/api/v1/config",
        {"host": "127.0.0.1:8765", "x-safe-harness-token": app.request_token},
        b"",
    ))

    assert health.status == 200
    assert json.loads(health.body)["mode"] == "local"
    assert denied.status == 403
    assert allowed.status == 200
    assert "api_key" not in allowed.body.decode("utf-8").lower()


def test_config_response_enforces_its_public_allowlist(tmp_path: Path) -> None:
    app = WebApplication(FakeSessionManager(), UnsafeConfigProvider(), tmp_path)

    response = app.handle(WebRequest(
        "GET",
        "/api/v1/config",
        {"host": "localhost", "x-safe-harness-token": app.request_token},
        b"",
    ))

    assert response.status == 200
    assert json.loads(response.body) == {
        "workspace_label": "workspace",
        "real_llm_configured": True,
        "max_steps_min": 1,
        "max_steps_max": 50,
    }
    assert b"sk-not-a-real-secret" not in response.body
    assert b"C:/Users" not in response.body


def _request(
    app: WebApplication,
    method: str,
    target: str,
    *,
    body: bytes = b"",
    headers: dict[str, str] | None = None,
) -> WebRequest:
    complete = {
        "host": "localhost:8765",
        "x-safe-harness-token": app.request_token,
        **(headers or {}),
    }
    return WebRequest(method, target, complete, body)


def _assert_error(response: object, status: int, code: str) -> None:
    assert getattr(response, "status") == status
    payload = json.loads(getattr(response, "body"))
    assert set(payload) == {"error"}
    assert set(payload["error"]) == {"code", "message"}
    assert payload["error"]["code"] == code
    assert isinstance(payload["error"]["message"], str)


@pytest.mark.parametrize("host", [
    "evil.example",
    "127.0.0.1.evil.example:8765",
    "localhost:abc",
    "localhost:8765:9",
    "",
])
def test_request_gate_rejects_non_loopback_hosts_without_reflection(
    app: WebApplication,
    host: str,
) -> None:
    response = app.handle(WebRequest(
        "GET", "/api/v1/health", {"host": host, "x-request-secret": "do-not-reflect"}, b""
    ))

    _assert_error(response, 403, "invalid_host")
    if host:
        assert host.encode() not in response.body
    assert b"do-not-reflect" not in response.body


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.1:0", "localhost", "LOCALHOST:65535"])
def test_request_gate_accepts_loopback_hosts_with_optional_numeric_port(
    app: WebApplication,
    host: str,
) -> None:
    response = app.handle(WebRequest("GET", "/api/v1/health", {"host": host}, b""))

    assert response.status == 200


def test_request_gate_rejects_cross_origin_requests(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "GET",
        "/api/v1/config",
        headers={"origin": "https://evil.example"},
    ))

    _assert_error(response, 403, "invalid_origin")
    assert b"evil.example" not in response.body


@pytest.mark.parametrize("token", [None, "", "wrong-token"])
def test_protected_api_routes_reject_missing_or_wrong_tokens(
    app: WebApplication,
    token: str | None,
) -> None:
    headers = {"host": "127.0.0.1:8765"}
    if token is not None:
        headers["x-safe-harness-token"] = token

    response = app.handle(WebRequest("GET", "/api/v1/config", headers, b""))

    _assert_error(response, 403, "forbidden")
    assert app.request_token.encode() not in response.body


def test_options_is_rejected_without_cors_headers(app: WebApplication) -> None:
    response = app.handle(_request(app, "OPTIONS", "/api/v1/config"))

    _assert_error(response, 405, "method_not_allowed")
    assert not any(name.lower().startswith("access-control-") for name in response.headers)


def test_json_post_requires_application_json(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=b'{"mode":"scripted","scenario_id":"test-repair"}',
    ))

    _assert_error(response, 415, "unsupported_media_type")


def test_request_body_is_limited_to_65536_bytes(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=b"x" * 65537,
        headers={"content-type": "application/json"},
    ))

    _assert_error(response, 413, "request_too_large")
    assert b"xxx" not in response.body


def test_json_requests_reject_unknown_fields_without_reflection(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=b'{"mode":"scripted","scenario_id":"test-repair","secret":"do-not-reflect"}',
        headers={"content-type": "application/json; charset=utf-8"},
    ))

    _assert_error(response, 400, "invalid_request")
    assert b"secret" not in response.body
    assert b"do-not-reflect" not in response.body


def test_json_requests_reject_duplicate_fields(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=(
            b'{"mode":"scripted","mode":"scripted",'
            b'"scenario_id":"test-repair"}'
        ),
        headers={"content-type": "application/json"},
    ))

    _assert_error(response, 400, "invalid_request")


def test_deeply_nested_json_returns_fixed_error_without_reflection(
    app: WebApplication,
) -> None:
    body = b'{"mode":' + b"[" * 20_000 + b"0" + b"]" * 20_000 + b"}"
    assert len(body) == 40_010

    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=body,
        headers={"content-type": "application/json"},
    ))

    _assert_error(response, 400, "invalid_request")
    assert body[:100] not in response.body


def test_malformed_request_target_returns_fixed_json_error(app: WebApplication) -> None:
    response = app.handle(WebRequest(
        "GET", "http://[", {"host": "localhost"}, b""
    ))

    _assert_error(response, 400, "invalid_request")


@pytest.mark.parametrize("headers", [
    {object(): "do-not-reflect"},
    {"host": ["localhost", "do-not-reflect"]},
])
def test_non_string_header_names_and_values_return_fixed_json_error(
    app: WebApplication,
    headers: dict[object, object],
) -> None:
    response = app.handle(WebRequest("GET", "/api/v1/health", headers, b""))

    _assert_error(response, 400, "invalid_request")
    assert b"do-not-reflect" not in response.body


def test_non_string_mode_returns_fixed_json_error(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=b'{"mode":[],"scenario_id":"do-not-reflect"}',
        headers={"content-type": "application/json"},
    ))

    _assert_error(response, 400, "invalid_request")
    assert b"do-not-reflect" not in response.body


def test_oversized_json_integer_returns_fixed_json_error(app: WebApplication) -> None:
    response = app.handle(_request(
        app,
        "POST",
        "/api/v1/sessions",
        body=(
            b'{"mode":"real","task":"do-not-reflect","max_steps":'
            + b"9" * 5000
            + b"}"
        ),
        headers={"content-type": "application/json"},
    ))

    _assert_error(response, 400, "invalid_request")
    assert b"do-not-reflect" not in response.body


@pytest.mark.parametrize(("body", "status"), [
    (b'{"mode":"real","task":"repair tests","max_steps":8}', "awaiting_approval"),
    (b'{"mode":"scripted","scenario_id":"test-repair"}', "awaiting_approval"),
])
def test_create_session_maps_the_two_approved_request_shapes(
    app: WebApplication,
    body: bytes,
    status: str,
) -> None:
    response = app.handle(_request(
        app, "POST", "/api/v1/sessions", body=body,
        headers={"content-type": "application/json"},
    ))

    assert response.status == 201
    payload = json.loads(response.body)
    assert payload["session_id"] == "session-1"
    assert payload["status"] == status
    assert "state" not in payload
    assert "api_key" not in response.body.decode().lower()


def test_session_get_events_and_audit_have_versioned_safe_shapes(app: WebApplication) -> None:
    session = app.handle(_request(app, "GET", "/api/v1/sessions/session-1"))
    events = app.handle(_request(app, "GET", "/api/v1/sessions/session-1/events?after=7"))
    audit = app.handle(_request(app, "GET", "/api/v1/sessions/session-1/audit"))

    assert session.status == 200
    assert json.loads(session.body)["pending_approval"]["approval_id"] == "approval-1"
    assert events.status == 200
    assert json.loads(events.body) == {
        "session_id": "session-1",
        "events": [{"sequence": 8, "event": "finished", "status": "completed"}],
    }
    assert audit.status == 200
    assert json.loads(audit.body) == {
        "version": 1,
        "session_id": "session-1",
        "events": [{"sequence": 8, "event": "finished", "status": "completed"}],
    }


def test_approval_and_cancel_map_to_session_manager(app: WebApplication) -> None:
    approval = app.handle(_request(
        app, "POST", "/api/v1/sessions/session-1/approval",
        body=b'{"approval_id":"approval-1","approved":true}',
        headers={"content-type": "application/json"},
    ))
    cancel = app.handle(_request(
        app, "POST", "/api/v1/sessions/session-1/cancel", body=b"{}",
        headers={"content-type": "application/json"},
    ))

    assert approval.status == 200
    assert json.loads(approval.body)["pending_approval"] is None
    assert cancel.status == 202
    assert json.loads(cancel.body)["session_id"] == "session-1"


def test_unknown_session_maps_to_not_found(app: WebApplication) -> None:
    response = app.handle(_request(app, "GET", "/api/v1/sessions/missing"))

    _assert_error(response, 404, "not_found")


def test_active_session_and_stale_approval_map_to_conflict(
    app: WebApplication,
    manager: FakeSessionManager,
) -> None:
    manager.conflict_on_create = True
    active = app.handle(_request(
        app, "POST", "/api/v1/sessions",
        body=b'{"mode":"scripted","scenario_id":"test-repair"}',
        headers={"content-type": "application/json"},
    ))
    manager.stale_approval = True
    stale = app.handle(_request(
        app, "POST", "/api/v1/sessions/session-1/approval",
        body=b'{"approval_id":"approval-1","approved":true}',
        headers={"content-type": "application/json"},
    ))

    _assert_error(active, 409, "conflict")
    _assert_error(stale, 409, "conflict")


@pytest.mark.parametrize("body", [
    b'{"mode":"unknown","scenario_id":"test-repair"}',
    b'{"mode":"real","task":"repair tests","max_steps":0}',
    b'{"mode":"real","task":"repair tests","max_steps":51}',
    b'{"mode":"real","task":"repair tests","max_steps":true}',
])
def test_create_session_rejects_invalid_mode_and_max_steps(
    app: WebApplication,
    body: bytes,
) -> None:
    response = app.handle(_request(
        app, "POST", "/api/v1/sessions", body=body,
        headers={"content-type": "application/json"},
    ))

    _assert_error(response, 400, "invalid_request")


@pytest.mark.parametrize("query", ["after=-1", "after=abc", "after=true", "before=1", "after=1&after=2"])
def test_events_rejects_invalid_or_unknown_query_parameters(
    app: WebApplication,
    query: str,
) -> None:
    response = app.handle(_request(
        app, "GET", f"/api/v1/sessions/session-1/events?{query}"
    ))

    _assert_error(response, 400, "invalid_request")


def test_static_index_injects_token_only_into_response_and_sets_security_headers(
    tmp_path: Path,
    manager: FakeSessionManager,
) -> None:
    source = (
        '<!doctype html><html><head><meta content="" '
        'name="safe-harness-token"></head><body>local</body></html>'
    ).encode()
    index = tmp_path / "index.html"
    index.write_bytes(source)
    app = WebApplication(manager, FakeConfigProvider(), tmp_path)

    response = app.handle(WebRequest("GET", "/", {"host": "localhost:8765"}, b""))

    assert response.status == 200
    assert app.request_token.encode() in response.body
    assert b'content=""' not in response.body
    assert index.read_bytes() == source
    assert app.request_token.encode() not in index.read_bytes()
    assert response.headers["Content-Type"] == "text/html; charset=utf-8"
    assert response.headers["Content-Security-Policy"] == (
        "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("target", [
    "/../.env",
    "/%2e%2e/.env.local",
    "/private.txt",
    "/nested/app.js",
])
def test_static_serving_rejects_traversal_and_non_allowlisted_assets(
    tmp_path: Path,
    manager: FakeSessionManager,
    target: str,
) -> None:
    (tmp_path / "private.txt").write_text("private", encoding="utf-8")
    app = WebApplication(manager, FakeConfigProvider(), tmp_path)

    response = app.handle(WebRequest("GET", target, {"host": "127.0.0.1"}, b""))

    _assert_error(response, 404, "not_found")
    assert b"private" not in response.body


@pytest.mark.parametrize(("name", "content_type"), [
    ("styles.css", "text/css; charset=utf-8"),
    ("app.js", "application/javascript; charset=utf-8"),
    ("scenarios.json", "application/json; charset=utf-8"),
])
def test_static_allowlist_uses_explicit_content_types_and_no_cache(
    tmp_path: Path,
    manager: FakeSessionManager,
    name: str,
    content_type: str,
) -> None:
    (tmp_path / name).write_text("safe asset", encoding="utf-8")
    app = WebApplication(manager, FakeConfigProvider(), tmp_path)

    response = app.handle(WebRequest("GET", f"/{name}", {"host": "localhost"}, b""))

    assert response.status == 200
    assert response.body == b"safe asset"
    assert response.headers["Content-Type"] == content_type
    assert response.headers["Cache-Control"] == "no-cache"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
