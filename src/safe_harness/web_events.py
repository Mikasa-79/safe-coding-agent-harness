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
_TOOL_OUTPUT_FIELDS = frozenset({"stdout", "stderr"})
_TOOL_INTEGER_FIELDS = frozenset({"exit_code"})
_TOOL_BOOLEAN_FIELDS = frozenset({"stdout_truncated", "stderr_truncated", "truncated"})
_COMMAND_BOUNDARY_CHARS = frozenset("`'\"=:(),<;[{|&>")
_OUTPUT_PATH_TERMINATORS = frozenset("`'\"<>|;,)]}")
_URL_LOCAL_PATH_TERMINATORS = frozenset("&#?)]}")
_ANSI_CSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_SAFE_WEB_URL_RE = re.compile(r"https?://[^\s\x1b`'\"<>|]+", re.IGNORECASE)


def _safe_text(value: str) -> str:
    secret_safe = redact_sensitive_text(value)
    return _redact_output_paths(secret_safe)[:MAX_WEB_TEXT_CHARS]


def _is_absolute_path(value: str) -> bool:
    path = _normalized_path(value)
    if path is None:
        return True
    return path.startswith("\\") or PurePosixPath(path).is_absolute() or PureWindowsPath(path).is_absolute()


def _normalized_path(value: str) -> str | None:
    path = value.strip()
    while len(path) >= 2 and path[0] == path[-1] and path[0] in {"'", '"'}:
        path = path[1:-1].strip()
    if path.startswith(("'", '"')) or path.endswith(("'", '"')):
        return None
    return path


def _safe_path(value: str) -> str | None:
    if _is_absolute_path(value):
        return None
    return _safe_text(value)


def _safe_command(value: str) -> str:
    if _contains_absolute_command_path(value):
        return _safe_text("[REDACTED]")
    return _safe_text(value)


def _safe_output(value: str) -> str:
    return _safe_text(value)


def _redact_output_paths(value: str) -> str:
    projected: list[str] = []
    unchanged_start = 0
    index = 0
    previous_visible: str | None = None
    after_ansi = False
    while index < len(value):
        ansi = _ANSI_CSI_RE.match(value, index)
        if ansi is not None:
            index = ansi.end()
            after_ansi = True
            continue

        boundary = after_ansi or _is_output_boundary(previous_visible)
        safe_url = _SAFE_WEB_URL_RE.match(value, index) if boundary else None
        if safe_url is not None:
            projected.extend((value[unchanged_start:index], _redact_url_local_paths(safe_url.group())))
            unchanged_start = safe_url.end()
            previous_visible = value[safe_url.end() - 1]
            index = safe_url.end()
            after_ansi = False
            continue

        if boundary and _starts_absolute_output_path(value, index):
            path_end = _output_path_end(value, index)
            projected.extend((value[unchanged_start:index], "[REDACTED]"))
            unchanged_start = path_end
            index = path_end
            previous_visible = "]"
            after_ansi = False
            continue

        previous_visible = value[index]
        index += 1
        after_ansi = False

    projected.append(value[unchanged_start:])
    return "".join(projected)


def _redact_url_local_paths(value: str) -> str:
    projected: list[str] = []
    unchanged_start = 0
    index = value.find("://") + 3
    while index < len(value):
        if _starts_clear_local_url_path(value, index):
            path_end = _url_local_path_end(value, index)
            projected.extend((value[unchanged_start:index], "[REDACTED]"))
            unchanged_start = path_end
            index = path_end
            continue
        index += 1
    projected.append(value[unchanged_start:])
    return "".join(projected)


def _starts_clear_local_url_path(value: str, index: int) -> bool:
    character = value[index]
    return (
        character == "/" and _is_url_component_value_start(value, index)
    ) or character == "\\" or (
        character.isascii()
        and character.isalpha()
        and value[index + 1:index + 3] in {":/", ":\\"}
    )


def _is_url_component_value_start(value: str, index: int) -> bool:
    query_start = value.find("?")
    fragment_start = value.find("#")
    if fragment_start >= 0 and index > fragment_start:
        component_start = fragment_start + 1
    elif query_start >= 0 and index > query_start and (
        fragment_start < 0 or index < fragment_start
    ):
        component_start = query_start + 1
    else:
        return False
    previous_visible = None if index == component_start else value[index - 1]
    return _is_output_boundary(previous_visible)


def _url_local_path_end(value: str, start: int) -> int:
    index = start
    while index < len(value) and value[index] not in _URL_LOCAL_PATH_TERMINATORS:
        index += 1
    return index


def _is_output_boundary(previous_visible: str | None) -> bool:
    return (
        previous_visible is None
        or previous_visible.isspace()
        or not (previous_visible.isalnum() or previous_visible in "._-")
    )


def _starts_absolute_output_path(value: str, index: int) -> bool:
    character = value[index]
    return character in {"/", "\\"} or (
        character.isascii()
        and character.isalpha()
        and value[index + 1:index + 3] in {":/", ":\\"}
    )


def _output_path_end(value: str, start: int) -> int:
    index = start
    while index < len(value):
        if value[index] in "\r\n\x1b" or value[index] in _OUTPUT_PATH_TERMINATORS:
            break
        index += 1
    return index


def _contains_absolute_command_path(value: str) -> bool:
    return _absolute_path_start(value) is not None


def _absolute_path_start(value: str) -> int | None:
    index = 0
    after_ansi = False
    while index < len(value):
        ansi = _ANSI_CSI_RE.match(value, index)
        if ansi is not None:
            index = ansi.end()
            after_ansi = True
            continue
        character = value[index]
        if not (after_ansi or _is_command_boundary(value, index)):
            index += 1
            after_ansi = False
            continue
        if character in {"/", "\\"}:
            return index
        if (
            character.isascii()
            and character.isalpha()
            and value[index + 1:index + 3] in {":/", ":\\"}
        ):
            return index
        index += 1
        after_ansi = False
    return None


def _is_command_boundary(value: str, index: int) -> bool:
    return index == 0 or value[index - 1].isspace() or value[index - 1] in _COMMAND_BOUNDARY_CHARS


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
            projected[field] = (
                _safe_output(value) if field in _TOOL_OUTPUT_FIELDS else _safe_text(value)
            )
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
