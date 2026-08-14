"""Loopback-only standard-library HTTP server for the local Web interface."""
from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .web_api import MAX_REQUEST_BODY_BYTES, WebApplication, WebRequest, WebResponse
from .web_runtime import LocalRuntimeFactory
from .web_sessions import SessionManager


REQUEST_TIMEOUT_SECONDS = 5.0


def _handler_for(application: WebApplication) -> type[BaseHTTPRequestHandler]:
    class LocalWebHandler(BaseHTTPRequestHandler):
        def __getattr__(self, name: str) -> Any:
            if name.startswith("do_"):
                return self._handle_request
            raise AttributeError(name)

        def setup(self) -> None:
            self.request.settimeout(REQUEST_TIMEOUT_SECONDS)
            super().setup()

        def handle(self) -> None:
            self._request_read_lock = threading.Lock()
            self._request_read_state = "reading"
            read_deadline = time.monotonic() + REQUEST_TIMEOUT_SECONDS
            self._deadline_timer = threading.Timer(
                max(0.0, read_deadline - time.monotonic()),
                self._expire_request_read,
            )
            self._deadline_timer.daemon = True
            self._deadline_timer.start()
            try:
                super().handle()
            except OSError:
                if not self._request_read_expired():
                    raise
            finally:
                self._complete_request_read()

        def _expire_request_read(self) -> None:
            with self._request_read_lock:
                if self._request_read_state != "reading":
                    return
                self._request_read_state = "expired"
                try:
                    self.request.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        def _request_read_expired(self) -> bool:
            with self._request_read_lock:
                return self._request_read_state == "expired"

        def _complete_request_read(self) -> bool:
            with self._request_read_lock:
                completed = self._request_read_state == "reading"
                if completed:
                    self._request_read_state = "complete"
            self._cancel_read_deadline()
            return completed

        def _cancel_read_deadline(self) -> None:
            timer = getattr(self, "_deadline_timer", None)
            if timer is not None:
                timer.cancel()
                if timer is not threading.current_thread():
                    timer.join()
                self._deadline_timer = None

        def do_GET(self) -> None:
            self._handle_request()

        def do_POST(self) -> None:
            self._handle_request()

        def do_HEAD(self) -> None:
            self._handle_request()

        def do_OPTIONS(self) -> None:
            self._handle_request()

        def do_PUT(self) -> None:
            self._handle_request()

        def do_PATCH(self) -> None:
            self._handle_request()

        def do_DELETE(self) -> None:
            self._handle_request()

        def do_TRACE(self) -> None:
            self._handle_request()

        def _handle_request(self) -> None:
            headers, content_length, header_error = self._validated_headers()
            if header_error is not None:
                if not self._complete_request_read():
                    self.close_connection = True
                    return
                self._write_response(header_error)
                return
            body, body_error = self._read_exact_body(content_length)
            if not self._complete_request_read():
                self.close_connection = True
                return
            if body_error is not None:
                self._write_response(body_error)
                return
            if body is None:
                self.close_connection = True
                return
            request = WebRequest(
                method=self.command,
                target=self.path,
                headers=headers,
                body=body,
            )
            self._write_response(application.handle(request))

        def _write_response(self, response: WebResponse) -> None:
            self.close_connection = True
            self.send_response(response.status)
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(response.body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(response.body)

        def _validated_headers(
            self,
        ) -> tuple[dict[str, str], int, WebResponse | None]:
            host_values = self.headers.get_all("Host", [])
            if len(host_values) != 1:
                return {}, 0, _fixed_error(
                    403, "invalid_host", "request host is not allowed"
                )
            origin_values = self.headers.get_all("Origin", [])
            if len(origin_values) > 1:
                return {}, 0, _fixed_error(
                    403, "invalid_origin", "request origin is not allowed"
                )
            token_values = self.headers.get_all("X-Safe-Harness-Token", [])
            if len(token_values) > 1:
                return {}, 0, _fixed_error(403, "forbidden", "request is forbidden")
            if self.headers.get_all("Transfer-Encoding", []):
                return {}, 0, _framing_error()
            length_values = self.headers.get_all("Content-Length", [])
            if len(length_values) > 1:
                return {}, 0, _framing_error()
            if not length_values:
                if self.command == "POST":
                    return {}, 0, _framing_error()
                content_length = 0
            else:
                raw_length = length_values[0]
                if not raw_length.isascii() or not raw_length.isdecimal():
                    return {}, 0, _framing_error()
                normalized_length = raw_length.lstrip("0") or "0"
                maximum_length = str(MAX_REQUEST_BODY_BYTES)
                if (
                    len(normalized_length) > len(maximum_length)
                    or (
                        len(normalized_length) == len(maximum_length)
                        and normalized_length > maximum_length
                    )
                ):
                    return {}, 0, _fixed_error(
                        413, "request_too_large", "request body is too large"
                    )
                content_length = int(normalized_length, 10)
            return (
                {name: value for name, value in self.headers.items()},
                content_length,
                None,
            )

        def _read_exact_body(
            self, content_length: int,
        ) -> tuple[bytes | None, WebResponse | None]:
            try:
                body = self.rfile.read(content_length)
            except TimeoutError:
                return None, None
            if len(body) != content_length:
                return None, _framing_error()
            return body, None

        def log_message(self, format: str, *args: Any) -> None:
            del format, args
            sys.stderr.write("safe-harness local HTTP request\n")

    return LocalWebHandler


def _fixed_error(status: int, code: str, message: str) -> WebResponse:
    return WebResponse(
        status,
        {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"},
        json.dumps(
            {"error": {"code": code, "message": message}},
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8"),
    )


def _framing_error() -> WebResponse:
    return _fixed_error(400, "invalid_request", "request framing is invalid")


def serve(workspace: Path, policy_path: Path, env_file: Path, port: int) -> None:
    factory = LocalRuntimeFactory(workspace, policy_path, env_file)
    application = WebApplication(
        SessionManager(factory),
        factory,
        Path(__file__).with_name("web_assets"),
    )
    server = ThreadingHTTPServer(("127.0.0.1", port), _handler_for(application))
    server.daemon_threads = True
    try:
        server.serve_forever()
    finally:
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Serve the Safe Harness Web interface on the local machine."
    )
    parser.add_argument(
        "--workspace", type=Path, default=Path.cwd(),
        help="Workspace available to real local sessions (default: current directory).",
    )
    parser.add_argument(
        "--policy", type=Path, default=Path("config/policy.json"),
        help="Path to the governance policy JSON file.",
    )
    parser.add_argument(
        "--env-file", type=Path, default=Path(".env.local"),
        help="Path to local LLM settings.",
    )
    parser.add_argument(
        "--port", type=_port_number, default=8765,
        help="Loopback TCP port (default: 8765).",
    )
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    policy_path = args.policy.resolve()
    env_file = args.env_file.resolve()
    print(
        f"Safe Harness: http://127.0.0.1:{args.port}/ "
        f"(workspace: {workspace.name})",
        flush=True,
    )
    try:
        serve(workspace, policy_path, env_file, args.port)
    except KeyboardInterrupt:
        pass
    return 0


def _port_number(value: str) -> int:
    try:
        port = int(value, 10)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("port must be an integer") from exc
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 0 and 65535")
    return port


if __name__ == "__main__":
    raise SystemExit(main())
