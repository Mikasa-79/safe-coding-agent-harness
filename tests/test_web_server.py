import json
import http.client
import queue
import subprocess
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer as RealThreadingHTTPServer
from pathlib import Path

import pytest

from safe_harness import web_server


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


@pytest.mark.parametrize("method", ["OPTIONS", "PUT", "PATCH", "DELETE", "TRACE"])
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
