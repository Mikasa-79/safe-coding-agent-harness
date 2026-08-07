import json

import pytest

from safe_harness.models import Action, ActionKind
from safe_harness.web_events import project_event
from safe_harness.web_events import project_pending_action


def test_project_event_redacts_bounds_and_drops_raw_content() -> None:
    secret = "sk-not-a-real-secret-123456789"
    projected = project_event({
        "trace_id": "trace-1",
        "event": "tool_result",
        "step": 2,
        "action": "run_tests",
        "ok": False,
        "summary": f"token={secret}",
        "data": {
            "exit_code": 1,
            "stdout": "x" * 9000 + secret,
            "stderr": "failure",
            "content": "private file body",
            "authorization": f"Bearer {secret}",
        },
    })

    serialized = str(projected)
    assert secret not in serialized
    assert "[REDACTED]" in serialized
    assert projected["data"]["exit_code"] == 1
    assert len(projected["data"]["stdout"]) == 8000
    assert "content" not in projected["data"]
    assert "authorization" not in projected["data"]


def test_project_event_rejects_bool_values_for_integer_fields() -> None:
    projected = project_event({
        "event": "tool_result",
        "step": True,
        "count": False,
        "data": {"exit_code": True},
    })

    assert "step" not in projected
    assert "count" not in projected
    assert "exit_code" not in projected["data"]


def test_project_event_list_entries_keep_only_name_and_type() -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {
            "entries": [{
                "name": "src",
                "type": "directory",
                "content": "private file body",
                "authorization": "Bearer sk-not-a-real-secret-123456789",
            }],
        },
    })

    assert projected["data"]["entries"] == [{"name": "src", "type": "directory"}]


def test_project_event_keeps_unknown_events_json_serializable_without_unknown_fields() -> None:
    projected = project_event({
        "event": "future_event",
        "request": object(),
        "authorization": "Bearer sk-not-a-real-secret-123456789",
    })

    assert projected == {"event": "future_event"}
    assert json.dumps(projected) == '{"event": "future_event"}'


def test_pending_action_uses_one_time_id_without_write_content() -> None:
    event = project_pending_action(
        Action(ActionKind.WRITE_FILE, {"path": "src/app.py", "content": "private body"}),
        trace_id="trace-1",
        step=3,
        approval_id="approval-1",
    )

    assert event == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "action": "write_file",
        "target": "src/app.py",
        "approval_id": "approval-1",
    }


def test_project_event_projects_the_complete_tool_data_allowlist() -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {
            "exit_code": 7,
            "error_type": "timeout",
            "stdout": "out",
            "stderr": "err",
            "stdout_truncated": True,
            "stderr_truncated": False,
            "path": "src/app.py",
            "entries": [{"name": "app.py", "type": "file", "headers": {"secret": "no"}}],
            "truncated": True,
            "content": "private",
            "authorization": "Bearer sk-not-a-real-secret-123456789",
            "request": object(),
            "unknown": object(),
        },
    })

    assert projected == {
        "event": "tool_result",
        "data": {
            "exit_code": 7,
            "error_type": "timeout",
            "stdout": "out",
            "stderr": "err",
            "stdout_truncated": True,
            "stderr_truncated": False,
            "path": "src/app.py",
            "entries": [{"name": "app.py", "type": "file"}],
            "truncated": True,
        },
    }


@pytest.mark.parametrize(("field", "value"), [
    ("exit_code", True),
    ("error_type", 1),
    ("stdout", object()),
    ("stderr", 1),
    ("stdout_truncated", 1),
    ("stderr_truncated", "false"),
    ("path", object()),
    ("entries", object()),
    ("truncated", 0),
])
def test_project_event_rejects_wrong_types_for_every_tool_data_field(field: str, value: object) -> None:
    projected = project_event({"event": "tool_result", "data": {field: value}})

    assert projected == {"event": "tool_result", "data": {}}


@pytest.mark.parametrize("path", [
    "/home/alice/workspace/secret.txt",
    "C:\\Users\\alice\\workspace\\secret.txt",
    "\\\\server\\share\\workspace\\secret.txt",
    "\\Users\\alice\\workspace\\secret.txt",
])
def test_project_event_omits_all_absolute_path_forms(path: str) -> None:
    projected = project_event({"event": "decision", "action": "read_file", "target": path, "data": {"path": path}})

    assert projected == {"event": "decision", "action": "read_file", "data": {}}


@pytest.mark.parametrize(("command", "expected"), [
    ("python -m pytest tests", "python -m pytest tests"),
    ("/usr/bin/python script.py", "[REDACTED] script.py"),
    ("python /home/alice/workspace/secret.py", "python [REDACTED]"),
    ("python C:\\Users\\alice\\workspace\\secret.py", "python [REDACTED]"),
    ("python \\Users\\alice\\workspace\\secret.py", "python [REDACTED]"),
    ("python \\\\server\\share\\workspace\\secret.py", "python [REDACTED]"),
])
def test_project_event_projects_commands_without_absolute_path_tokens(command: str, expected: str) -> None:
    projected = project_event({"event": "decision", "action": "run_command", "target": command})

    assert projected == {"event": "decision", "action": "run_command", "target": expected}


@pytest.mark.parametrize(("action", "expected"), [
    (
        Action(ActionKind.LIST_FILES, {"path": "src"}),
        {"action": "list_files", "target": "src"},
    ),
    (
        Action(ActionKind.READ_FILE, {"path": "src/app.py"}),
        {"action": "read_file", "target": "src/app.py"},
    ),
    (
        Action(ActionKind.WRITE_FILE, {"path": "src/app.py", "content": "private"}),
        {"action": "write_file", "target": "src/app.py"},
    ),
    (
        Action(ActionKind.RUN_COMMAND, {"command": "python -m pytest"}),
        {"action": "run_command", "target": "python -m pytest"},
    ),
    (Action(ActionKind.RUN_TESTS), {"action": "run_tests"}),
    (Action(ActionKind.FINISH), {"action": "finish"}),
])
def test_project_pending_action_projects_each_action_specific_target(
    action: Action, expected: dict[str, str],
) -> None:
    projected = project_pending_action(action, trace_id="trace-1", step=3, approval_id="approval-1")

    assert projected == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "approval_id": "approval-1",
        **expected,
    }


def test_project_pending_action_redacts_embedded_absolute_command_paths() -> None:
    projected = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": "python C:\\Users\\alice\\workspace\\secret.py"}),
        trace_id="trace-1",
        step=3,
        approval_id="approval-1",
    )

    assert projected == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "action": "run_command",
        "target": "python [REDACTED]",
        "approval_id": "approval-1",
    }


def test_project_pending_action_rejects_bool_step() -> None:
    with pytest.raises(TypeError, match="^step must be an integer$"):
        project_pending_action(Action(ActionKind.RUN_TESTS), trace_id="trace-1", step=True, approval_id="approval-1")


def test_projected_dynamic_strings_are_redacted_and_bounded_everywhere() -> None:
    secret = "sk-not-a-real-secret-123456789"
    long_secret = secret + "x" * 9000
    projected = project_event({
        "trace_id": long_secret,
        "event": "tool_result",
        "action": "run_tests",
        "target": long_secret,
        "summary": long_secret,
        "decision": long_secret,
        "reason": long_secret,
        "status": long_secret,
        "data": {
            "error_type": long_secret,
            "stdout": long_secret,
            "stderr": long_secret,
            "path": long_secret,
            "entries": [{"name": long_secret, "type": long_secret}],
        },
    })
    pending = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": f"python {long_secret}"}),
        trace_id=long_secret,
        step=3,
        approval_id=long_secret,
    )
    pending_path = project_pending_action(
        Action(ActionKind.READ_FILE, {"path": long_secret}),
        trace_id=long_secret,
        step=3,
        approval_id=long_secret,
    )

    serialized = json.dumps({"event": projected, "pending": pending, "pending_path": pending_path})
    assert secret not in serialized
    assert "[REDACTED]" in serialized
    assert all(
        len(value) <= 8000
        for value in _strings_in({"event": projected, "pending": pending, "pending_path": pending_path})
    )


def _strings_in(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings_in(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings_in(item)]
    return []
