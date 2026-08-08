import json
import http.client
import queue
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer as RealThreadingHTTPServer
from pathlib import Path

import pytest

from safe_harness import web_server
from safe_harness.web_api import WebResponse
from safe_harness.web_sessions import SessionView


def _start_server(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[RealThreadingHTTPServer, threading.Thread]:
    created: queue.Queue[RealThreadingHTTPServer] = queue.Queue()

    def capture_server(
        address: tuple[str, int], handler: type,
    ) -> RealThreadingHTTPServer:
        server = RealThreadingHTTPServer(address, handler)
        created.put(server)
        return server

    monkeypatch.setattr(web_server, "ThreadingHTTPServer", capture_server)
    thread = threading.Thread(
        target=web_server.serve,
        args=(tmp_path, tmp_path / "policy.json", tmp_path / ".env.local", 0),
        daemon=True,
    )
    thread.start()
    return created.get(timeout=5), thread


def _stop_server(server: RealThreadingHTTPServer, thread: threading.Thread) -> None:
    server.shutdown()
    thread.join(timeout=5)
    assert not thread.is_alive()


def _raw_response(
    server: RealThreadingHTTPServer, request: bytes,
) -> tuple[int, bytes]:
    with socket.create_connection(("127.0.0.1", server.server_port), timeout=5) as client:
        client.sendall(request)
        client.shutdown(socket.SHUT_WR)
        chunks: list[bytes] = []
        while True:
            chunk = client.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
    response = b"".join(chunks)
    head, body = response.split(b"\r\n\r\n", 1)
    status = int(head.split(b" ", 2)[1])
    return status, body


def _raw_request(server: RealThreadingHTTPServer, request: bytes) -> tuple[int, dict[str, object]]:
    status, body = _raw_response(server, request)
    return status, json.loads(body)


def test_serve_binds_loopback_and_serves_health_over_a_real_socket(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: queue.Queue[RealThreadingHTTPServer] = queue.Queue()

    def capture_server(
        address: tuple[str, int], handler: type,
    ) -> RealThreadingHTTPServer:
        server = RealThreadingHTTPServer(address, handler)
        created.put(server)
        return server

    monkeypatch.setattr(web_server, "ThreadingHTTPServer", capture_server)
    thread = threading.Thread(
        target=web_server.serve,
        args=(tmp_path, tmp_path / "policy.json", tmp_path / ".env.local", 0),
        daemon=True,
    )
    thread.start()
    server = created.get(timeout=5)
    try:
        assert server.server_address[0] == "127.0.0.1"
        with urllib.request.urlopen(
            f"http://127.0.0.1:{server.server_port}/api/v1/health", timeout=5
        ) as response:
            assert response.status == 200
            assert json.load(response)["mode"] == "local"
    finally:
        server.shutdown()
        thread.join(timeout=5)

    assert not thread.is_alive()


@pytest.mark.parametrize(("headers", "path", "expected_code"), [
    (
        b"Host: evil.example\r\nHost: localhost\r\n",
        "/api/v1/health",
        "invalid_host",
    ),
    (
        b"Host: localhost\r\nOrigin: https://evil.example\r\nOrigin: http://localhost\r\n",
        "/api/v1/health",
        "invalid_origin",
    ),
    (
        b"Host: localhost\r\nX-Safe-Harness-Token: wrong\r\n"
        b"X-Safe-Harness-Token: known-token\r\n",
        "/api/v1/config",
        "forbidden",
    ),
])
def test_duplicate_singleton_security_headers_are_rejected_before_dict_collapse(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    headers: bytes,
    path: str,
    expected_code: str,
) -> None:
    monkeypatch.setattr(
        "safe_harness.web_api.secrets.token_urlsafe", lambda count: "known-token"
    )
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(
            server,
            f"GET {path} HTTP/1.1\r\n".encode() + headers + b"Connection: close\r\n\r\n",
        )
    finally:
        _stop_server(server, thread)

    assert status == 403
    assert payload["error"]["code"] == expected_code
    assert "evil.example" not in json.dumps(payload)
    assert "known-token" not in json.dumps(payload)


@pytest.mark.parametrize("framing_headers", [
    b"Content-Length: 0\r\nContent-Length: 0\r\n",
    b"Content-Length: +1\r\n",
    b"Content-Length: 1_0\r\n",
    b"Content-Length: -1\r\n",
    b"Content-Length: malformed\r\n",
    b"Transfer-Encoding: chunked\r\n",
])
def test_invalid_http_body_framing_is_rejected_with_fixed_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    framing_headers: bytes,
) -> None:
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(
            server,
            b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n"
            + framing_headers
            + b"Connection: close\r\n\r\n",
        )
    finally:
        _stop_server(server, thread)

    assert status == 400
    assert payload == {
        "error": {"code": "invalid_request", "message": "request framing is invalid"}
    }


@pytest.mark.parametrize("declared_length", [b"65537", b"9" * 5000])
def test_declared_oversize_body_is_rejected_without_waiting_for_body(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    declared_length: bytes,
) -> None:
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(
            server,
            b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n"
            b"Content-Length: " + declared_length + b"\r\nConnection: close\r\n\r\n",
        )
    finally:
        _stop_server(server, thread)

    assert status == 413
    assert payload["error"]["code"] == "request_too_large"


def test_eof_before_declared_body_length_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(
            server,
            b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n"
            b"Content-Length: 100\r\nConnection: close\r\n\r\nshort",
        )
    finally:
        _stop_server(server, thread)

    assert status == 400
    assert payload["error"]["code"] == "invalid_request"


def test_post_requires_one_declared_content_length(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(
            server,
            b"POST /api/v1/sessions HTTP/1.1\r\nHost: localhost\r\n"
            b"Content-Type: application/json\r\nConnection: close\r\n\r\n{}",
        )
    finally:
        _stop_server(server, thread)

    assert status == 400
    assert payload == {
        "error": {"code": "invalid_request", "message": "request framing is invalid"}
    }


def test_exactly_65536_body_bytes_are_read_and_accepted_by_framing_gate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = b"x" * 65536
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(
            server,
            b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n"
            b"Content-Length: 65536\r\nConnection: close\r\n\r\n" + body,
        )
    finally:
        _stop_server(server, thread)

    assert status == 200
    assert payload == {"mode": "local"}


def test_hostile_target_and_json_parse_failures_stay_json_over_socket(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "safe_harness.web_api.secrets.token_urlsafe", lambda count: "known-token"
    )
    mode_body = b'{"mode":[],"scenario_id":"do-not-reflect"}'
    integer_body = (
        b'{"mode":"real","task":"do-not-reflect","max_steps":'
        + b"9" * 5000
        + b"}"
    )
    requests = [
        b"GET http://[ HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n",
        (
            b"POST /api/v1/sessions HTTP/1.1\r\nHost: localhost\r\n"
            b"X-Safe-Harness-Token: known-token\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(mode_body)}\r\n".encode()
            + b"Connection: close\r\n\r\n"
            + mode_body
        ),
        (
            b"POST /api/v1/sessions HTTP/1.1\r\nHost: localhost\r\n"
            b"X-Safe-Harness-Token: known-token\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(integer_body)}\r\n".encode()
            + b"Connection: close\r\n\r\n"
            + integer_body
        ),
    ]

    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        responses = [_raw_request(server, request) for request in requests]
    finally:
        _stop_server(server, thread)

    assert [status for status, payload in responses] == [400, 400, 400]
    assert all(payload["error"]["code"] == "invalid_request" for _, payload in responses)
    assert "do-not-reflect" not in json.dumps(responses)


def test_deeply_nested_json_returns_fixed_error_over_socket(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "safe_harness.web_api.secrets.token_urlsafe", lambda count: "known-token"
    )
    body = b'{"mode":' + b"[" * 20_000 + b"0" + b"]" * 20_000 + b"}"
    assert len(body) == 40_010
    request = (
        b"POST /api/v1/sessions HTTP/1.1\r\nHost: localhost\r\n"
        b"X-Safe-Harness-Token: known-token\r\nContent-Type: application/json\r\n"
        + f"Content-Length: {len(body)}\r\n".encode()
        + b"Connection: close\r\n\r\n"
        + body
    )
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        status, payload = _raw_request(server, request)
    finally:
        _stop_server(server, thread)

    assert status == 400
    assert payload == {
        "error": {"code": "invalid_request", "message": "request body is invalid"}
    }
    assert body[:100].decode() not in json.dumps(payload)


@pytest.mark.parametrize("partial_request", [
    b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n",
    (
        b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n"
        b"Content-Length: 100\r\n\r\nx"
    ),
])
def test_header_and_body_slow_clients_are_disconnected_within_bounded_time(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    partial_request: bytes,
) -> None:
    monkeypatch.setattr(web_server, "REQUEST_TIMEOUT_SECONDS", 0.1, raising=False)
    server, thread = _start_server(tmp_path, monkeypatch)
    client = socket.create_connection(("127.0.0.1", server.server_port), timeout=1)
    client.settimeout(1)
    started = time.monotonic()
    try:
        client.sendall(partial_request)
        assert client.recv(4096) == b""
        assert time.monotonic() - started < 0.8
    finally:
        client.close()
        _stop_server(server, thread)


@pytest.mark.parametrize("chunks", [
    [
        b"GET /api/v1/health HTTP/1.1\r\n",
        b"Ho", b"st", b": ", b"lo", b"ca", b"lh", b"os", b"t\r\n",
        b"Connection: close\r\n", b"\r\n",
    ],
    [
        (
            b"GET /api/v1/health HTTP/1.1\r\nHost: localhost\r\n"
            b"Content-Length: 10\r\nConnection: close\r\n\r\n"
        ),
        *[bytes([value]) for value in b"0123456789"],
    ],
])
def test_drip_header_and_body_cannot_reset_the_absolute_request_deadline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    chunks: list[bytes],
) -> None:
    monkeypatch.setattr(web_server, "REQUEST_TIMEOUT_SECONDS", 0.2)
    server, thread = _start_server(tmp_path, monkeypatch)
    pace = threading.Event()
    response = b""
    started = time.monotonic()
    with socket.create_connection(("127.0.0.1", server.server_port), timeout=1) as client:
        client.settimeout(1)
        try:
            for index, chunk in enumerate(chunks):
                client.sendall(chunk)
                if index != len(chunks) - 1:
                    pace.wait(0.06)
            client.shutdown(socket.SHUT_WR)
            response = client.recv(4096)
        except OSError:
            pass
    elapsed = time.monotonic() - started
    _stop_server(server, thread)
    captured = capsys.readouterr()

    assert b" 200 " not in response
    assert elapsed < 0.45
    assert "Traceback" not in captured.err
    assert str(Path.cwd()) not in captured.err


def test_read_completion_prevents_an_already_running_timer_from_closing_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    callback_entered = threading.Event()
    release_callback = threading.Event()
    callback_done = threading.Event()
    cancel_called = threading.Event()
    dispatch_started = threading.Event()

    class PausedTimer:
        def __init__(self, interval: float, function: object) -> None:
            del interval
            self.daemon = False
            self._function = function
            self._thread = threading.Thread(target=self._run, daemon=True)

        def _run(self) -> None:
            callback_entered.set()
            assert release_callback.wait(2)
            self._function()
            callback_done.set()

        def start(self) -> None:
            self._thread.start()

        def cancel(self) -> None:
            cancel_called.set()

        def join(self) -> None:
            self._thread.join(timeout=2)
            assert not self._thread.is_alive()

    class BlockingApplication:
        def handle(self, request: object) -> WebResponse:
            del request
            dispatch_started.set()
            assert callback_done.wait(2)
            return WebResponse(
                200,
                {"Content-Type": "application/json; charset=utf-8"},
                b'{"mode":"local"}',
            )

    monkeypatch.setattr(web_server.threading, "Timer", PausedTimer)
    server = RealThreadingHTTPServer(
        ("127.0.0.1", 0), web_server._handler_for(BlockingApplication())
    )
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    response = b""
    try:
        with socket.create_connection(
            ("127.0.0.1", server.server_port), timeout=2
        ) as client:
            client.settimeout(2)
            assert callback_entered.wait(2)
            client.sendall(
                b"GET /api/v1/health HTTP/1.1\r\n"
                b"Host: localhost\r\nConnection: close\r\n\r\n"
            )
            assert cancel_called.wait(2)
            release_callback.set()
            assert callback_done.wait(2)
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
    finally:
        release_callback.set()
        _stop_server(server, thread)

    assert dispatch_started.is_set()
    assert b" 200 " in response
    assert response.endswith(b'{"mode":"local"}')


def test_non_deadline_oserror_keeps_socketserver_diagnostics(
    capsys: pytest.CaptureFixture[str],
) -> None:
    class FailingApplication:
        def handle(self, request: object) -> WebResponse:
            del request
            raise OSError("unrelated-transport-diagnostic")

    server = RealThreadingHTTPServer(
        ("127.0.0.1", 0), web_server._handler_for(FailingApplication())
    )
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with socket.create_connection(
            ("127.0.0.1", server.server_port), timeout=2
        ) as client:
            client.settimeout(2)
            client.sendall(
                b"GET /api/v1/health HTTP/1.1\r\n"
                b"Host: localhost\r\nConnection: close\r\n\r\n"
            )
            assert client.recv(4096) == b""
    finally:
        _stop_server(server, thread)
    captured = capsys.readouterr()

    assert "Traceback" in captured.err
    assert "unrelated-transport-diagnostic" in captured.err


def test_module_help_exposes_only_fixed_loopback_server_options() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "safe_harness.web_server", "--help"],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 0
    assert "--workspace" in result.stdout
    assert "--policy" in result.stdout
    assert "--env-file" in result.stdout
    assert "--port" in result.stdout
    assert "--host" not in result.stdout


@pytest.mark.parametrize(
    "method", ["OPTIONS", "PUT", "PATCH", "DELETE", "TRACE", "PROPFIND", "CONNECT"]
)
def test_unsupported_socket_methods_use_safe_application_error_and_logging(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    method: str,
) -> None:
    created: queue.Queue[RealThreadingHTTPServer] = queue.Queue()

    def capture_server(
        address: tuple[str, int], handler: type,
    ) -> RealThreadingHTTPServer:
        server = RealThreadingHTTPServer(address, handler)
        created.put(server)
        return server

    monkeypatch.setattr(web_server, "ThreadingHTTPServer", capture_server)
    thread = threading.Thread(
        target=web_server.serve,
        args=(tmp_path, tmp_path / "policy.json", tmp_path / ".env.local", 0),
        daemon=True,
    )
    thread.start()
    server = created.get(timeout=5)
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    try:
        connection.request(method, "/api/v1/health?secret=do-not-log")
        response = connection.getresponse()
        payload = json.loads(response.read())

        assert response.status == 405
        assert payload["error"]["code"] == "method_not_allowed"
        assert response.getheader("Access-Control-Allow-Origin") is None
    finally:
        connection.close()
        server.shutdown()
        thread.join(timeout=5)

    captured = capsys.readouterr()
    assert "do-not-log" not in captured.err


def test_lowercase_standard_methods_are_fixed_405_while_uppercase_head_stays_head(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "safe_harness.web_api.secrets.token_urlsafe", lambda count: "known-token"
    )

    class FakeSessionManager:
        def create_scripted(self, scenario_id: str) -> SessionView:
            assert scenario_id == "test-repair"
            return SessionView(
                session_id="session-1",
                trace_id="trace-1",
                status="completed",
                step=1,
                workspace_label="workspace",
                pending_approval=None,
                created_at="2026-08-08T00:00:00+00:00",
                updated_at="2026-08-08T00:00:01+00:00",
            )

    monkeypatch.setattr(
        web_server, "SessionManager", lambda factory: FakeSessionManager()
    )
    body = b'{"mode":"scripted","scenario_id":"test-repair"}'
    requests = [
        b"get /api/v1/health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n",
        b"head /api/v1/health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n",
        (
            b"post /api/v1/sessions HTTP/1.1\r\nHost: localhost\r\n"
            b"X-Safe-Harness-Token: known-token\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(body)}\r\n".encode()
            + b"Connection: close\r\n\r\n"
            + body
        ),
    ]
    server, thread = _start_server(tmp_path, monkeypatch)
    try:
        raw_responses = [_raw_response(server, request) for request in requests]
        connection = http.client.HTTPConnection(
            "127.0.0.1", server.server_port, timeout=5
        )
        connection.request("HEAD", "/api/v1/health")
        uppercase_head = connection.getresponse()
        uppercase_body = uppercase_head.read()
        connection.close()
    finally:
        _stop_server(server, thread)

    assert [status for status, body in raw_responses] == [405, 405, 405]
    responses = [json.loads(body) for status, body in raw_responses]
    assert all(
        payload["error"]["code"] == "method_not_allowed"
        for payload in responses
    )
    assert uppercase_head.status == 200
    assert uppercase_body == b""


def test_main_resolves_local_paths_and_prints_no_absolute_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    policy = tmp_path / "policy.json"
    env_file = tmp_path / ".env.local"
    captured: list[tuple[Path, Path, Path, int]] = []

    def stop_after_capture(
        workspace_arg: Path, policy_arg: Path, env_arg: Path, port: int,
    ) -> None:
        captured.append((workspace_arg, policy_arg, env_arg, port))

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(web_server, "serve", stop_after_capture)
    monkeypatch.setattr(sys, "argv", [
        "safe-harness-web",
        "--workspace", "workspace",
        "--policy", "policy.json",
        "--env-file", ".env.local",
        "--port", "8765",
    ])

    assert web_server.main() == 0
    assert captured == [(workspace.resolve(), policy.resolve(), env_file.resolve(), 8765)]
    output = capsys.readouterr().out
    assert output == "Safe Harness: http://127.0.0.1:8765/ (workspace: workspace)\n"
    assert str(tmp_path) not in output
    assert ".env.local" not in output
