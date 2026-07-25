from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import re

from .models import Action, ActionKind
from .policy import DEFAULT_POLICY, HarnessPolicy


class Decision(str, Enum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


@dataclass(frozen=True)
class GuardResult:
    decision: Decision
    reason: str = ""


class Guardrail:
    """Deterministic governance for paths and shell commands."""

    def __init__(self, workspace: Path, policy: HarnessPolicy = DEFAULT_POLICY) -> None:
        self.workspace = workspace.resolve()
        self.policy = policy

    def evaluate(self, action: Action) -> GuardResult:
        if action.kind in {ActionKind.LIST_FILES, ActionKind.READ_FILE, ActionKind.WRITE_FILE}:
            return self._check_path(str(action.arguments.get("path", "")))
        if action.kind == ActionKind.RUN_COMMAND:
            return self._check_command(str(action.arguments.get("command", "")))
        return GuardResult(Decision.ALLOW)

    def _check_path(self, raw_path: str) -> GuardResult:
        candidate = (self.workspace / raw_path).resolve()
        if candidate != self.workspace and self.workspace not in candidate.parents:
            return GuardResult(Decision.DENY, "path escapes workspace")
        if candidate.name in self.policy.secret_file_names or any(part in self.policy.secret_file_names for part in candidate.parts):
            return GuardResult(Decision.DENY, "secret file access is forbidden")
        return GuardResult(Decision.ALLOW)

    def _check_command(self, command: str) -> GuardResult:
        lowered = command.lower()
        for rule in self.policy.deny_command_rules:
            if re.search(rule.pattern, lowered):
                return GuardResult(Decision.DENY, rule.reason)
        if command in self.policy.command_allowlist:
            return GuardResult(Decision.ALLOW)
        return GuardResult(Decision.ASK, "command is outside allowlist")
