"""Loopback-only standard-library HTTP server for the local Web interface."""
from __future__ import annotations

import argparse
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .web_api import MAX_REQUEST_BODY_BYTES, WebApplication, WebRequest
from .web_runtime import LocalRuntimeFactory
from .web_sessions import SessionManager


def _handler_for(application: WebApplication) -> type[BaseHTTPRequestHandler]:
    class LocalWebHandler(BaseHTTPRequestHandler):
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
            body = self._read_bounded_body()
            request = WebRequest(
                method=self.command,
                target=self.path,
                headers={name: value for name, value in self.headers.items()},
                body=body,
            )
            response = application.handle(request)
            self.send_response(response.status)
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(response.body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(response.body)

        def _read_bounded_body(self) -> bytes:
            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                return b""
            try:
                content_length = int(raw_length, 10)
            except ValueError:
                return b""
            if content_length <= 0:
                return b""
            return self.rfile.read(min(content_length, MAX_REQUEST_BODY_BYTES + 1))

        def log_message(self, format: str, *args: Any) -> None:
            del format, args
            sys.stderr.write("safe-harness local HTTP request\n")

    return LocalWebHandler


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
