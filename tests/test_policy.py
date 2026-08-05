import json

import pytest

from safe_harness.governance import Decision, Guardrail
from safe_harness.models import Action, ActionKind
from safe_harness.policy import PolicyError, load_policy


def write_policy(tmp_path, **overrides):
    payload = {
        "version": 1,
        "max_steps": 3,
        "writable_dirs": ["src"],
        "command_allowlist": ["python --version"],
        "secret_file_names": [".env", ".env.local"],
        "deny_command_rules": [{"pattern": "\\bdanger\\b", "reason": "configured dangerous command"}],
    }
    payload.update(overrides)
    path = tmp_path / "policy.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_policy_drives_command_allow_and_deny_rules(tmp_path) -> None:
    policy = load_policy(write_policy(tmp_path))
    guardrail = Guardrail(tmp_path, policy)

    allowed = guardrail.evaluate(Action(ActionKind.RUN_COMMAND, {"command": "python --version"}))
    denied = guardrail.evaluate(Action(ActionKind.RUN_COMMAND, {"command": "danger now"}))
    asked = guardrail.evaluate(Action(ActionKind.RUN_COMMAND, {"command": "echo hello"}))

    assert allowed.decision == Decision.ALLOW
    assert denied.decision == Decision.DENY
    assert denied.reason == "configured dangerous command"
    assert asked.decision == Decision.ASK


def test_policy_rejects_an_unsafe_writable_directory_definition(tmp_path) -> None:
    path = write_policy(tmp_path, writable_dirs=["../outside"])

    with pytest.raises(PolicyError, match="simple workspace-relative"):
        load_policy(path)


@pytest.mark.parametrize("version", [0, 2, "1", True])
def test_policy_rejects_unsupported_versions(tmp_path, version) -> None:
    with pytest.raises(PolicyError, match="unsupported policy version"):
        load_policy(write_policy(tmp_path, version=version))


def test_policy_rejects_unknown_and_missing_fields(tmp_path) -> None:
    with pytest.raises(PolicyError, match="unknown policy field.*max_stepz"):
        load_policy(write_policy(tmp_path, max_stepz=3))

    payload = json.loads(write_policy(tmp_path).read_text(encoding="utf-8"))
    del payload["command_allowlist"]
    path = tmp_path / "missing.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(PolicyError, match="missing policy field.*command_allowlist"):
        load_policy(path)


def test_policy_rejects_unknown_deny_rule_fields(tmp_path) -> None:
    rules = [{"pattern": "danger", "reason": "unsafe", "typo": True}]

    with pytest.raises(PolicyError, match="unknown deny_command_rule field.*typo"):
        load_policy(write_policy(tmp_path, deny_command_rules=rules))
