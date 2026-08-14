"""Authenticated local HTTP application boundary for the Web interface."""
from __future__ import annotations

import hmac
import json
import re
import secrets
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .web_sessions import SessionConflict, SessionNotFound, SessionView


MAX_REQUEST_BODY_BYTES = 65536
LOCAL_CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; img-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)
_LOCAL_HOST = re.compile(r"^(?:127\.0\.0\.1|localhost)(?::[0-9]+)?$", re.IGNORECASE)
_TOKEN_META = re.compile(
    r"<meta\b(?=[^>]*\bname\s*=\s*(['\"])safe-harness-token\1)[^>]*>",
    re.IGNORECASE,
)
_EMPTY_CONTENT = re.compile(r"\bcontent\s*=\s*(['\"])\1", re.IGNORECASE)
_STATIC_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "scenarios.json": "application/json; charset=utf-8",
}


class _DuplicateJsonField(ValueError):
    pass


@dataclass(frozen=True)
class WebRequest:
    method: str
    target: str
    headers: Mapping[str, str]
    body: bytes


@dataclass(frozen=True)
class WebResponse:
    status: int
    headers: Mapping[str, str]
    body: bytes


class WebApplication:
    def __init__(self, sessions: Any, config_provider: Any, asset_root: Path) -> None:
        self._sessions = sessions
        self._config_provider = config_provider
        self._asset_root = asset_root.resolve()
        self.request_token = secrets.token_urlsafe(32)

    def handle(self, request: WebRequest) -> WebResponse:
        try:
            return self._handle_untrusted(request)
        except (AttributeError, TypeError, ValueError, UnicodeError, OverflowError):
            return _error(400, "invalid_request", "request is invalid")

    def _handle_untrusted(self, request: WebRequest) -> WebResponse:
        if (
            not isinstance(request.method, str)
            or not isinstance(request.target, str)
            or not isinstance(request.headers, Mapping)
            or not isinstance(request.body, bytes)
        ):
            return _error(400, "invalid_request", "request is invalid")
        if any(
            not isinstance(name, str) or not isinstance(value, str)
            for name, value in request.headers.items()
        ):
            return _error(400, "invalid_request", "request is invalid")
        headers = {name.lower(): value for name, value in request.headers.items()}
        host = headers.get("host", "")
        if _LOCAL_HOST.fullmatch(host) is None:
            return _error(403, "invalid_host", "request host is not allowed")
        origin = headers.get("origin")
        if origin is not None and origin.lower() != f"http://{host.lower()}":
            return _error(403, "invalid_origin", "request origin is not allowed")
        method = request.method
        if method not in {"GET", "POST", "HEAD"}:
            return _error(405, "method_not_allowed", "request method is not allowed")
        target = urlsplit(request.target)
        if not request.target.startswith("/") or target.scheme or target.netloc or target.fragment:
            return _error(404, "not_found", "resource not found")
        path = target.path
        if len(request.body) > MAX_REQUEST_BODY_BYTES:
            return _error(413, "request_too_large", "request body is too large")
        if path.startswith("/api/") and path != "/api/v1/health":
            supplied = headers.get("x-safe-harness-token", "")
            if not hmac.compare_digest(supplied, self.request_token):
                return _error(403, "forbidden", "request is forbidden")
        route = _match_route(path)
        if route is None:
            return _error(404, "not_found", "resource not found")
        route_name, session_id = route
        allowed_method = "POST" if route_name in {"create", "approval", "cancel"} else "GET"
        if method not in {allowed_method, "HEAD" if allowed_method == "GET" else ""}:
            return _error(405, "method_not_allowed", "request method is not allowed")
        if target.query and route_name != "events":
            return _error(400, "invalid_request", "request target is invalid")
        payload: dict[str, Any] | None = None
        if allowed_method == "POST":
            media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
            if media_type != "application/json":
                return _error(
                    415,
                    "unsupported_media_type",
                    "content type must be application/json",
                )
            payload = _parse_json_object(request.body)
            if payload is None or not _valid_payload(route_name, payload):
                return _error(400, "invalid_request", "request body is invalid")
        try:
            response = self._dispatch(route_name, session_id, target.query, payload)
        except SessionNotFound:
            response = _error(404, "not_found", "session not found")
        except SessionConflict:
            response = _error(409, "conflict", "session state conflict")
        except ValueError:
            response = _error(400, "invalid_request", "request body is invalid")
        except Exception:
            response = _error(500, "internal_error", "request could not be completed")
        if method == "HEAD":
            return WebResponse(response.status, response.headers, b"")
        return response

    def _dispatch(
        self,
        route_name: str,
        session_id: str | None,
        query: str,
        payload: dict[str, Any] | None,
    ) -> WebResponse:
        if route_name == "health":
            return _json_response(200, {"mode": "local"})
        if route_name == "config":
            return _json_response(200, _public_config(self._config_provider.safe_config()))
        if route_name == "static" and session_id is not None:
            return self._static_response(session_id)
        if route_name == "create" and payload is not None:
            if payload["mode"] == "real":
                view = self._sessions.create_real(payload["task"], payload["max_steps"])
            else:
                view = self._sessions.create_scripted(payload["scenario_id"])
            return _json_response(201, _session_payload(view))
        if session_id is None:
            return _error(404, "not_found", "resource not found")
        if route_name == "session":
            return _json_response(200, _session_payload(self._sessions.get(session_id)))
        if route_name == "events":
            after = _parse_after(query)
            if after is None:
                return _error(400, "invalid_request", "request target is invalid")
            events = self._sessions.events(session_id, after_sequence=after)
            return _json_response(200, {"session_id": session_id, "events": events})
        if route_name == "audit":
            events = self._sessions.events(session_id, after_sequence=0)
            return _json_response(200, {
                "version": 1,
                "session_id": session_id,
                "events": events,
            })
        if route_name == "approval" and payload is not None:
            view = self._sessions.resolve_approval(
                session_id, payload["approval_id"], payload["approved"]
            )
            return _json_response(200, _session_payload(view))
        if route_name == "cancel":
            return _json_response(202, _session_payload(self._sessions.cancel(session_id)))
        return _error(404, "not_found", "resource not found")

    def _static_response(self, name: str) -> WebResponse:
        asset_path = (self._asset_root / name).resolve()
        try:
            asset_path.relative_to(self._asset_root)
        except ValueError:
            return _error(404, "not_found", "resource not found")
        if not asset_path.is_file():
            return _error(404, "not_found", "resource not found")
        try:
            body = asset_path.read_bytes()
        except OSError:
            return _error(404, "not_found", "resource not found")
        headers = {
            "Content-Type": _STATIC_TYPES[name],
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-cache",
        }
        if name == "index.html":
            try:
                html = body.decode("utf-8")
            except UnicodeDecodeError:
                return _error(500, "internal_error", "asset could not be served")
            match = _TOKEN_META.search(html)
            if match is None:
                return _error(500, "internal_error", "asset could not be served")
            tag = match.group(0)
            injected, count = _EMPTY_CONTENT.subn(
                f'content="{self.request_token}"', tag, count=1
            )
            if count != 1:
                return _error(500, "internal_error", "asset could not be served")
            body = (html[:match.start()] + injected + html[match.end():]).encode("utf-8")
            headers["Content-Security-Policy"] = LOCAL_CONTENT_SECURITY_POLICY
            headers["Cache-Control"] = "no-store"
        return WebResponse(200, headers, body)


def _json_response(status: int, value: object) -> WebResponse:
    return WebResponse(
        status,
        {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"},
        json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8"),
    )


def _error(status: int, code: str, message: str) -> WebResponse:
    return _json_response(status, {"error": {"code": code, "message": message}})


def _parse_json_object(body: bytes) -> dict[str, Any] | None:
    try:
        value = json.loads(body, object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(value, dict):
        return None
    return value


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for name, item in pairs:
        if name in value:
            raise _DuplicateJsonField
        value[name] = item
    return value


def _public_config(config: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "workspace_label": config["workspace_label"],
        "real_llm_configured": config["real_llm_configured"],
        "max_steps_min": config["max_steps_min"],
        "max_steps_max": config["max_steps_max"],
    }


def _valid_payload(route_name: str, payload: Mapping[str, Any]) -> bool:
    if route_name == "create":
        mode = payload.get("mode")
        if not isinstance(mode, str):
            return False
        expected = {
            "real": {"mode", "task", "max_steps"},
            "scripted": {"mode", "scenario_id"},
        }.get(mode)
        if expected is None or set(payload) != expected:
            return False
        if mode == "real":
            return (
                isinstance(payload["task"], str)
                and bool(payload["task"].strip())
                and type(payload["max_steps"]) is int
                and 1 <= payload["max_steps"] <= 50
            )
        return isinstance(payload["scenario_id"], str) and bool(payload["scenario_id"])
    if route_name == "approval":
        return (
            set(payload) == {"approval_id", "approved"}
            and isinstance(payload["approval_id"], str)
            and bool(payload["approval_id"])
            and type(payload["approved"]) is bool
        )
    if route_name == "cancel":
        return not payload
    return False


def _match_route(path: str) -> tuple[str, str | None] | None:
    static_name = "index.html" if path == "/" else path.removeprefix("/")
    if path in {"/", "/index.html", "/styles.css", "/app.js", "/scenarios.json"}:
        return "static", static_name
    fixed = {
        "/api/v1/health": "health",
        "/api/v1/config": "config",
        "/api/v1/sessions": "create",
    }.get(path)
    if fixed is not None:
        return fixed, None
    match = re.fullmatch(
        r"/api/v1/sessions/([A-Za-z0-9_-]+)(?:/(events|audit|approval|cancel))?",
        path,
    )
    if match is None:
        return None
    return match.group(2) or "session", match.group(1)


def _parse_after(query: str) -> int | None:
    if not query:
        return 0
    values = parse_qs(query, keep_blank_values=True, strict_parsing=True)
    if set(values) != {"after"} or len(values["after"]) != 1:
        return None
    value = values["after"][0]
    if not value.isascii() or not value.isdecimal():
        return None
    return int(value)


def _session_payload(view: SessionView) -> dict[str, Any]:
    return asdict(view)
