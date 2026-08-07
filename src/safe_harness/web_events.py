"""Safe, bounded projections of Harness events for browser consumers."""
from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

from .memory import redact_sensitive_text
from .models import Action, ActionKind


MAX_WEB_TEXT_CHARS = 8000

_STRING_FIELDS = frozenset({
    "trace_id",
    "event",
    "action",
    "target",
    "summary",
    "decision",
    "reason",
    "status",
})
_INTEGER_FIELDS = frozenset({"step", "count"})
_BOOLEAN_FIELDS = frozenset({"ok", "enabled"})
_TOOL_STRING_FIELDS = frozenset({"error_type", "stdout", "stderr"})
_TOOL_INTEGER_FIELDS = frozenset({"exit_code"})
_TOOL_BOOLEAN_FIELDS = frozenset({"stdout_truncated", "stderr_truncated", "truncated"})
_ABSOLUTE_COMMAND_PATH = re.compile(
    r"(?:[A-Za-z]:[\\/]|\\\\|\\[A-Za-z]|(?:^|[\s'\"=:(,])/(?!/)|(?:^|[\s'\"=:(,])//)"
)


def _safe_text(value: str) -> str:
    return redact_sensitive_text(value)[:MAX_WEB_TEXT_CHARS]


def _is_absolute_path(value: str) -> bool:
    path = _strip_balanced_quotes(value)
    return path.startswith("\\") or PurePosixPath(path).is_absolute() or PureWindowsPath(path).is_absolute()


def _strip_balanced_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _safe_path(value: str) -> str | None:
    if _is_absolute_path(value):
        return None
    return _safe_text(value)


def _safe_command(value: str) -> str:
    if _ABSOLUTE_COMMAND_PATH.search(value):
        return _safe_text("[REDACTED]")
    return _safe_text(value)


def _project_entries(value: object) -> list[dict[str, str]] | None:
    if not isinstance(value, list):
        return None
    entries: list[dict[str, str]] = []
    for entry in value:
        if not isinstance(entry, Mapping):
            continue
        name, entry_type = entry.get("name"), entry.get("type")
        if not isinstance(name, str) or not isinstance(entry_type, str):
            continue
        if _is_absolute_path(name):
            continue
        entries.append({"name": _safe_text(name), "type": _safe_text(entry_type)})
    return entries


def _project_tool_data(data: object) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        return {}
    projected: dict[str, Any] = {}
    for field in _TOOL_STRING_FIELDS:
        value = data.get(field)
        if isinstance(value, str):
            projected[field] = _safe_text(value)
    for field in _TOOL_INTEGER_FIELDS:
        value = data.get(field)
        if type(value) is int:
            projected[field] = value
    for field in _TOOL_BOOLEAN_FIELDS:
        value = data.get(field)
        if type(value) is bool:
            projected[field] = value
    path = data.get("path")
    if isinstance(path, str):
        safe_path = _safe_path(path)
        if safe_path is not None:
            projected["path"] = safe_path
    entries = _project_entries(data.get("entries"))
    if entries is not None:
        projected["entries"] = entries
    return projected


def project_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Return only browser-safe, JSON-serializable event fields."""
    projected: dict[str, Any] = {}
    for field in _STRING_FIELDS:
        value = event.get(field)
        if not isinstance(value, str):
            continue
        if field == "target":
            if event.get("action") == ActionKind.RUN_COMMAND.value:
                projected[field] = _safe_command(value)
            else:
                safe_path = _safe_path(value)
                if safe_path is not None:
                    projected[field] = safe_path
        else:
            projected[field] = _safe_text(value)
    for field in _INTEGER_FIELDS:
        value = event.get(field)
        if type(value) is int:
            projected[field] = value
    for field in _BOOLEAN_FIELDS:
        value = event.get(field)
        if type(value) is bool:
            projected[field] = value
    if "data" in event:
        projected["data"] = _project_tool_data(event["data"])
    return projected


def project_pending_action(action: Action, trace_id: str, step: int, approval_id: str) -> dict[str, Any]:
    """Build the browser-safe one-time approval prompt for an action."""
    if type(step) is not int:
        raise TypeError("step must be an integer")
    projected: dict[str, Any] = {
        "trace_id": _safe_text(trace_id),
        "event": _safe_text("approval_required"),
        "step": step,
        "action": _safe_text(action.kind.value),
        "approval_id": _safe_text(approval_id),
    }
    if action.kind in {ActionKind.LIST_FILES, ActionKind.READ_FILE, ActionKind.WRITE_FILE}:
        target = action.arguments.get("path")
    elif action.kind == ActionKind.RUN_COMMAND:
        target = action.arguments.get("command")
    else:
        target = None
    if isinstance(target, str):
        if action.kind == ActionKind.RUN_COMMAND:
            projected["target"] = _safe_command(target)
        else:
            safe_target = _safe_path(target)
            if safe_target is not None:
                projected["target"] = safe_target
    return projected
