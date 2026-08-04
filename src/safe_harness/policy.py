"""Declarative, validated policy for a Harness run."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any


class PolicyError(ValueError):
    """The policy file is missing or unsafe to use."""


POLICY_VERSION = 1
_POLICY_FIELDS = {
    "version",
    "max_steps",
    "writable_dirs",
    "command_allowlist",
    "secret_file_names",
    "deny_command_rules",
}


@dataclass(frozen=True)
class DenyCommandRule:
    pattern: str
    reason: str


@dataclass(frozen=True)
class HarnessPolicy:
    version: int
    max_steps: int
    writable_dirs: tuple[str, ...]
    command_allowlist: frozenset[str]
    secret_file_names: frozenset[str]
    deny_command_rules: tuple[DenyCommandRule, ...]


DEFAULT_POLICY = HarnessPolicy(
    version=POLICY_VERSION,
    max_steps=5,
    writable_dirs=("src", "tests"),
    command_allowlist=frozenset({"python -m pytest"}),
    secret_file_names=frozenset({".env", ".env.local"}),
    deny_command_rules=(
        DenyCommandRule(r"\brm\s+-rf\b|\brmdir\b|\bdel\s+/[fq]", "destructive command"),
        DenyCommandRule(r"\b(curl|wget|invoke-webrequest|npm\s+install|pip\s+install)\b", "network or dependency installation command"),
    ),
)


def load_policy(path: Path) -> HarnessPolicy:
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PolicyError(f"cannot read policy file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise PolicyError("policy file is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise PolicyError("policy file must contain one JSON object")
    unknown_fields = set(payload) - _POLICY_FIELDS
    if unknown_fields:
        names = ", ".join(sorted(unknown_fields))
        raise PolicyError(f"unknown policy field(s): {names}")
    missing_fields = _POLICY_FIELDS - set(payload)
    if missing_fields:
        names = ", ".join(sorted(missing_fields))
        raise PolicyError(f"missing policy field(s): {names}")
    version = payload["version"]
    if not isinstance(version, int) or isinstance(version, bool) or version != POLICY_VERSION:
        raise PolicyError(f"unsupported policy version; expected {POLICY_VERSION}")

    max_steps = payload.get("max_steps")
    if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps < 1:
        raise PolicyError("max_steps must be a positive integer")
    writable_dirs = _string_list(payload, "writable_dirs", allow_empty=False)
    if any(Path(item).is_absolute() or "/" in item or "\\" in item or item in {".", ".."} for item in writable_dirs):
        raise PolicyError("writable_dirs must contain simple workspace-relative directory names")
    command_allowlist = _string_list(payload, "command_allowlist")
    secret_file_names = _string_list(payload, "secret_file_names", allow_empty=False)
    rules = _deny_rules(payload)
    return HarnessPolicy(
        version=version,
        max_steps=max_steps,
        writable_dirs=tuple(writable_dirs),
        command_allowlist=frozenset(command_allowlist),
        secret_file_names=frozenset(secret_file_names),
        deny_command_rules=tuple(rules),
    )


def _string_list(payload: dict[str, Any], key: str, allow_empty: bool = True) -> list[str]:
    values = payload.get(key)
    if not isinstance(values, list) or any(not isinstance(value, str) or not value.strip() for value in values):
        raise PolicyError(f"{key} must be a list of non-empty strings")
    if not allow_empty and not values:
        raise PolicyError(f"{key} must not be empty")
    return values


def _deny_rules(payload: dict[str, Any]) -> list[DenyCommandRule]:
    raw_rules = payload.get("deny_command_rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise PolicyError("deny_command_rules must be a non-empty list")
    rules: list[DenyCommandRule] = []
    for raw_rule in raw_rules:
        if not isinstance(raw_rule, dict):
            raise PolicyError("each deny_command_rule must be an object")
        unknown_fields = set(raw_rule) - {"pattern", "reason"}
        if unknown_fields:
            names = ", ".join(sorted(unknown_fields))
            raise PolicyError(f"unknown deny_command_rule field(s): {names}")
        pattern, reason = raw_rule.get("pattern"), raw_rule.get("reason")
        if not isinstance(pattern, str) or not pattern or not isinstance(reason, str) or not reason:
            raise PolicyError("each deny_command_rule requires non-empty pattern and reason")
        try:
            re.compile(pattern)
        except re.error as exc:
            raise PolicyError(f"invalid deny command regex: {pattern!r}") from exc
        rules.append(DenyCommandRule(pattern, reason))
    return rules
