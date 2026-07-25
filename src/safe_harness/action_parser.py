"""Parsing and validation for model-produced JSON actions."""
from __future__ import annotations

import json
from typing import Any

from .models import Action, ActionKind


class ActionParseError(ValueError):
    """The model response cannot safely be converted to an Action."""


def parse_action(response_text: str) -> Action:
    """Convert one JSON object into a validated internal Action."""
    try:
        payload: Any = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise ActionParseError("model response is not valid JSON") from exc

    if not isinstance(payload, dict):
        raise ActionParseError("model response must be a JSON object")
    kind_value = payload.get("kind")
    arguments = payload.get("arguments")
    if not isinstance(kind_value, str):
        raise ActionParseError("action requires a string 'kind'")
    if not isinstance(arguments, dict):
        raise ActionParseError("action requires an object 'arguments'")
    try:
        kind = ActionKind(kind_value)
    except ValueError as exc:
        allowed = ", ".join(item.value for item in ActionKind)
        raise ActionParseError(f"unknown action kind {kind_value!r}; allowed: {allowed}") from exc

    _validate_arguments(kind, arguments)
    return Action(kind=kind, arguments=arguments)


def _validate_arguments(kind: ActionKind, arguments: dict[str, Any]) -> None:
    if kind in {ActionKind.LIST_FILES, ActionKind.READ_FILE}:
        _require_nonempty_string(arguments, "path")
    elif kind == ActionKind.WRITE_FILE:
        _require_nonempty_string(arguments, "path")
        _require_string(arguments, "content")
    elif kind == ActionKind.RUN_COMMAND:
        _require_nonempty_string(arguments, "command")


def _require_string(arguments: dict[str, Any], name: str) -> None:
    if not isinstance(arguments.get(name), str):
        raise ActionParseError(f"{name!r} must be a string")


def _require_nonempty_string(arguments: dict[str, Any], name: str) -> None:
    _require_string(arguments, name)
    if not arguments[name].strip():
        raise ActionParseError(f"{name!r} must not be empty")
