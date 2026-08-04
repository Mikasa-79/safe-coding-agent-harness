"""Parsing and validation for model-produced JSON actions."""
from __future__ import annotations

import json
from typing import Any

from .action_schema import ACTION_SCHEMAS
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
    unknown_top_level = set(payload) - {"kind", "arguments"}
    if unknown_top_level:
        names = ", ".join(sorted(unknown_top_level))
        raise ActionParseError(f"unknown top-level field(s): {names}")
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
    specification = ACTION_SCHEMAS[kind]
    unknown = set(arguments) - set(specification.arguments)
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ActionParseError(f"unknown argument(s) for {kind.value!r}: {names}")

    for name, rule in specification.arguments.items():
        if rule.required and name not in arguments:
            raise ActionParseError(f"missing required argument {name!r}")
        if name not in arguments:
            continue
        value = arguments[name]
        if not isinstance(value, rule.value_type):
            raise ActionParseError(f"{name!r} must be a {rule.value_type.__name__}")
        if isinstance(value, str) and not rule.allow_empty and not value.strip():
            raise ActionParseError(f"{name!r} must not be empty")
