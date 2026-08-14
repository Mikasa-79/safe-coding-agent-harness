import json

import pytest

from safe_harness.action_parser import ActionParseError, parse_action
from safe_harness.models import Action, ActionKind
from safe_harness.tools import ToolDispatcher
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


def test_project_event_redacts_real_missing_file_summary_path(tmp_path) -> None:
    result = ToolDispatcher(tmp_path).execute(
        Action(ActionKind.READ_FILE, {"path": "missing.txt"})
    )

    projected = project_event({
        "event": "tool_result",
        "action": "read_file",
        "ok": result.ok,
        "summary": result.summary,
        "data": result.data,
    })

    assert str(tmp_path.resolve()) not in projected["summary"]
    assert tmp_path.name not in json.dumps(projected)
    assert projected["summary"].startswith("cannot read missing.txt:")
    assert "[REDACTED]" in projected["summary"]


def test_project_event_redacts_real_action_parse_error_path() -> None:
    response = json.dumps({
        "kind": "/home/alice/workspace/private.py",
        "arguments": {},
    })
    with pytest.raises(ActionParseError) as raised:
        parse_action(response)

    projected = project_event({"event": "parse_error", "reason": str(raised.value)})

    assert "/home/alice/workspace/private.py" not in projected["reason"]
    assert projected["reason"].startswith("unknown action kind '[REDACTED]'")
    assert "allowed: list_files" in projected["reason"]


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


@pytest.mark.parametrize(("field", "unsafe_line", "expected_line"), [
    (
        "stdout",
        "rootdir: C:\\Users\\alice\\Workspace Project",
        "rootdir: [REDACTED]",
    ),
    (
        "stdout",
        "rootdir: /home/alice/Workspace Project",
        "rootdir: [REDACTED]",
    ),
    (
        "stderr",
        "failure at \\\\server\\share\\workspace\\test_app.py:12",
        "failure at [REDACTED]",
    ),
    (
        "stderr",
        "failure at /home/alice/workspace/test_app.py:12",
        "failure at [REDACTED]",
    ),
])
def test_project_event_redacts_absolute_path_suffixes_in_tool_output(
    field: str,
    unsafe_line: str,
    expected_line: str,
) -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {
            field: f"useful preface\n{unsafe_line}\nrelative: tests/test_app.py\n",
        },
    })

    assert projected["data"][field] == (
        f"useful preface\n{expected_line}\nrelative: tests/test_app.py\n"
    )


@pytest.mark.parametrize(("field", "unsafe_output", "expected_output"), [
    (
        "stdout",
        "\x1b[31m/home/alice/work/tool.py\x1b[0m",
        "\x1b[31m[REDACTED]\x1b[0m",
    ),
    (
        "stderr",
        "`/home/alice/work/tool.py`",
        "`[REDACTED]`",
    ),
    (
        "stdout",
        "#/home/alice/work/tool.py",
        "#[REDACTED]",
    ),
    (
        "stderr",
        "\x1b[31m\\\\server\\share\\tool.py\x1b[0m",
        "\x1b[31m[REDACTED]\x1b[0m",
    ),
    (
        "stdout",
        "trace\x1b[31m/home/alice/work/tool.py\x1b[0m",
        "trace\x1b[31m[REDACTED]\x1b[0m",
    ),
])
def test_project_event_redacts_reviewer_path_probes_in_tool_output(
    field: str,
    unsafe_output: str,
    expected_output: str,
) -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {field: unsafe_output},
    })

    assert projected["data"][field] == expected_output


@pytest.mark.parametrize("safe_output", [
    "downloaded https://example.com/packages/tool.whl",
    "\x1b[32mPASS\x1b[0m relative tests/test_app.py",
])
def test_project_event_preserves_safe_urls_relative_paths_and_ansi_text(
    safe_output: str,
) -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {"stdout": safe_output},
    })

    assert projected["data"]["stdout"] == safe_output


@pytest.mark.parametrize(("unsafe_output", "expected_output"), [
    (
        "https://example.com/?path=C:\\Users\\alice\\secret.txt",
        "https://example.com/?path=[REDACTED]",
    ),
    (
        "https://example.com/?path=\\Users\\alice\\secret.txt",
        "https://example.com/?path=[REDACTED]",
    ),
    (
        "https://example.com/#\\\\server\\share\\secret.txt",
        "https://example.com/#[REDACTED]",
    ),
    (
        "https://example.com`C:\\Users\\alice\\secret.txt`",
        "https://example.com`[REDACTED]`",
    ),
])
def test_project_event_redacts_clear_local_paths_in_or_after_urls(
    unsafe_output: str,
    expected_output: str,
) -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {"stdout": unsafe_output},
    })

    assert projected["data"]["stdout"] == expected_output


@pytest.mark.parametrize("safe_url", [
    "https://example.com/home/alice/tool.py?next=docs/setup#install",
    "http://example.com/search?q=C:notes&root=remote/cache#C:chapter",
    "https://example.com/a%20path/?next=%2Fdocs%2Fsetup#install-guide",
])
def test_project_event_preserves_ordinary_remote_url_material(safe_url: str) -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {"stderr": safe_url},
    })

    assert projected["data"]["stderr"] == safe_url


def test_project_event_redacts_posix_paths_in_url_query_and_fragment_only() -> None:
    output = (
        "https://example.test/home/alice/report"
        "?workspace=/home/alice/workspace&view=summary"
        "#root=/tmp/private&section=details"
    )

    projected = project_event({
        "event": "tool_result",
        "data": {"stdout": output},
    })

    assert projected["data"]["stdout"] == (
        "https://example.test/home/alice/report"
        "?workspace=[REDACTED]&view=summary"
        "#root=[REDACTED]&section=details"
    )


@pytest.mark.parametrize(("unsafe_url", "expected_url"), [
    (
        "https://example.test/?path=(/home/alice/workspace)&view=summary",
        "https://example.test/?path=([REDACTED])&view=summary",
    ),
    (
        "https://example.test/?path=[/home/alice/workspace]&view=summary",
        "https://example.test/?path=[[REDACTED]]&view=summary",
    ),
    (
        "https://example.test/?path={/home/alice/workspace}&view=summary",
        "https://example.test/?path={[REDACTED]}&view=summary",
    ),
    (
        "https://example.test/#path=(/home/alice/workspace)",
        "https://example.test/#path=([REDACTED])",
    ),
    (
        "https://example.test/#path=[/home/alice/workspace]",
        "https://example.test/#path=[[REDACTED]]",
    ),
    (
        "https://example.test/#path={/home/alice/workspace}",
        "https://example.test/#path={[REDACTED]}",
    ),
])
def test_project_event_redacts_wrapped_posix_url_component_values(
    unsafe_url: str,
    expected_url: str,
) -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {"stdout": unsafe_url},
    })

    assert projected["data"]["stdout"] == expected_url


def test_project_event_redacts_multiple_local_url_values_and_wrapped_paths() -> None:
    secret = "sk-not-a-real-secret-123456789"
    output = (
        f"token={secret}\r\n"
        "remote=https://example.com/releases/tool.whl?mirror=/remote/cache#download\r\n"
        "locals=https://example.com/?first=C:\\Users\\alice\\one.txt"
        "&second=\\Users\\alice\\two.txt#\\\\server\\share\\three.txt\r\n"
        "wrapped=https://example.org`C:/Users/alice/four.txt`; relative=tests/test_app.py\r\n"
        "quoted=https://example.net\"C:\\Users\\alice\\five.txt\"\r\n"
        "grouped=https://example.edu(C:\\Users\\alice\\six.txt)\r\n"
    )

    projected = project_event({
        "event": "tool_result",
        "data": {"stderr": output},
    })

    assert projected["data"]["stderr"] == (
        "token=[REDACTED]\r\n"
        "remote=https://example.com/releases/tool.whl?mirror=[REDACTED]#download\r\n"
        "locals=https://example.com/?first=[REDACTED]"
        "&second=[REDACTED]#[REDACTED]\r\n"
        "wrapped=https://example.org`[REDACTED]`; relative=tests/test_app.py\r\n"
        "quoted=https://example.net\"[REDACTED]\"\r\n"
        "grouped=https://example.edu([REDACTED])\r\n"
    )


def test_project_event_redacts_multiple_wrapped_paths_without_flattening_output() -> None:
    secret = "sk-not-a-real-secret-123456789"
    output = (
        "\x1b[32mPASS\x1b[0m relative tests/test_ok.py\r\n"
        "trace: \x1b[31m/home/alice/work/test_bad.py\x1b[0m\r\n"
        "artifacts: `/home/alice/build/a.whl`; `C:\\Users\\alice\\build\\b.whl`\r\n"
        "report: #\\\\server\\share\\reports\\failure.txt\r\n"
        "downloaded https://example.com/packages/tool.whl\r\n"
        f"token={secret}\r\n"
    )

    projected = project_event({
        "event": "tool_result",
        "data": {"stderr": output},
    })

    assert projected["data"]["stderr"] == (
        "\x1b[32mPASS\x1b[0m relative tests/test_ok.py\r\n"
        "trace: \x1b[31m[REDACTED]\x1b[0m\r\n"
        "artifacts: `[REDACTED]`; `[REDACTED]`\r\n"
        "report: #[REDACTED]\r\n"
        "downloaded https://example.com/packages/tool.whl\r\n"
        "token=[REDACTED]\r\n"
    )


def test_projected_output_path_redaction_remains_bounded() -> None:
    projected = project_event({
        "event": "tool_result",
        "data": {"stdout": "x" * 7998 + " /"},
    })

    assert len(projected["data"]["stdout"]) == 8000
    assert "/" not in projected["data"]["stdout"]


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
    "'/home/alice/Workspace Project/secret.txt'",
    '"C:\\Users\\alice\\Workspace Project\\secret.txt"',
    '  "/home/alice/Workspace Project/secret.txt"  ',
    "  'C:\\Users\\alice\\Workspace Project\\secret.txt'  ",
])
def test_project_event_omits_all_absolute_path_forms(path: str) -> None:
    projected = project_event({"event": "decision", "action": "read_file", "target": path, "data": {"path": path}})

    assert projected == {"event": "decision", "action": "read_file", "data": {}}


@pytest.mark.parametrize(("command", "expected"), [
    ("python -m pytest tests", "python -m pytest tests"),
    ("/usr/bin/python script.py", "[REDACTED]"),
    ("python /home/alice/workspace/secret.py", "[REDACTED]"),
    ("python C:\\Users\\alice\\workspace\\secret.py", "[REDACTED]"),
    ("python \\Users\\alice\\workspace\\secret.py", "[REDACTED]"),
    ("python \\\\server\\share\\workspace\\secret.py", "[REDACTED]"),
    ("python '/home/alice/Workspace Project/secret.py'", "[REDACTED]"),
    ('"C:\\Program Files\\Python\\python.exe" script.py', "[REDACTED]"),
    ("tool --output:C:\\Users\\alice\\workspace\\log.txt", "[REDACTED]"),
    ("tool --output:/home/alice/workspace/log.txt", "[REDACTED]"),
    ("tool (--output=C:/Users/alice/workspace/log.txt)", "[REDACTED]"),
    ("cat</home/alice/workspace/secret.txt", "[REDACTED]"),
    ("echo;/home/alice/workspace/script.sh", "[REDACTED]"),
    ("python [/home/alice/workspace/secret.py]", "[REDACTED]"),
    ("echo {/home/alice/workspace/secret.py}", "[REDACTED]"),
    ("echo|/home/alice/workspace/secret.py", "[REDACTED]"),
    ("echo&/home/alice/workspace/secret.py", "[REDACTED]"),
    ("echo>/home/alice/workspace/secret.py", "[REDACTED]"),
    ("python \\123\\456\\789.txt", "[REDACTED]"),
    ("python \\_private\\secret.txt", "[REDACTED]"),
    ("python \\.private\\secret.txt", "[REDACTED]"),
    ("python \\路径\\secret.txt", "[REDACTED]"),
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


@pytest.mark.parametrize("command", [
    "python C:\\Users\\alice\\workspace\\secret.py",
    "python '/home/alice/Workspace Project/secret.py'",
    "tool --output:C:\\Users\\alice\\workspace\\log.txt",
    "tool (--output=C:/Users/alice/workspace/log.txt)",
    "cat</home/alice/workspace/secret.txt",
    "python \\123\\456\\789.txt",
])
def test_project_pending_action_redacts_embedded_absolute_command_paths(command: str) -> None:
    projected = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": command}),
        trace_id="trace-1",
        step=3,
        approval_id="approval-1",
    )

    assert projected == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "action": "run_command",
        "target": "[REDACTED]",
        "approval_id": "approval-1",
    }


@pytest.mark.parametrize("command", [
    "python `/home/alice/workspace/private.py`",
    "python \x1b[31m/home/alice/workspace/private.py\x1b[0m",
])
def test_command_event_and_pending_target_redact_wrapped_absolute_paths(
    command: str,
) -> None:
    event = project_event({
        "event": "decision",
        "action": "run_command",
        "target": command,
    })
    pending = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": command}),
        trace_id="trace-1",
        step=3,
        approval_id="approval-1",
    )

    assert event["target"] == "[REDACTED]"
    assert pending["target"] == "[REDACTED]"


@pytest.mark.parametrize("action", [
    Action(ActionKind.LIST_FILES, {"path": '  "/home/alice/Workspace Project"  '}),
    Action(ActionKind.READ_FILE, {"path": "  'C:\\Users\\alice\\Workspace Project\\secret.txt'  "}),
    Action(ActionKind.WRITE_FILE, {"path": '  "/home/alice/Workspace Project/secret.txt"  ', "content": "private"}),
])
def test_project_pending_action_omits_whitespace_wrapped_quoted_paths(action: Action) -> None:
    projected = project_pending_action(action, trace_id="trace-1", step=3, approval_id="approval-1")

    assert projected == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "action": action.kind.value,
        "approval_id": "approval-1",
    }


@pytest.mark.parametrize("command", ["python src\\app.py", "python .\\relative.py"])
def test_project_command_preserves_windows_relative_targets(command: str) -> None:
    event = project_event({"event": "decision", "action": "run_command", "target": command})
    pending = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": command}),
        trace_id="trace-1",
        step=3,
        approval_id="approval-1",
    )

    assert event == {"event": "decision", "action": "run_command", "target": command}
    assert pending == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "action": "run_command",
        "target": command,
        "approval_id": "approval-1",
    }


def test_project_pending_action_rejects_bool_step() -> None:
    with pytest.raises(TypeError, match="^step must be an integer$"):
        project_pending_action(Action(ActionKind.RUN_TESTS), trace_id="trace-1", step=True, approval_id="approval-1")


def test_projected_dynamic_strings_are_redacted_everywhere() -> None:
    secret = "sk-not-a-real-secret-123456789"
    secret_text = f"before-{secret}-after"
    projected = project_event({
        "trace_id": secret_text,
        "event": secret_text,
        "action": secret_text,
        "target": secret_text,
        "summary": secret_text,
        "decision": secret_text,
        "reason": secret_text,
        "status": secret_text,
        "data": {
            "error_type": secret_text,
            "stdout": secret_text,
            "stderr": secret_text,
            "path": secret_text,
            "entries": [{"name": secret_text, "type": secret_text}],
        },
    })
    pending = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": f"python {secret_text}"}),
        trace_id=secret_text,
        step=3,
        approval_id=secret_text,
    )
    pending_path = project_pending_action(
        Action(ActionKind.READ_FILE, {"path": secret_text}),
        trace_id=secret_text,
        step=3,
        approval_id=secret_text,
    )

    serialized = json.dumps({"event": projected, "pending": pending, "pending_path": pending_path})
    assert secret not in serialized
    assert "[REDACTED]" in serialized
    assert all("[REDACTED]" in value for value in [
        projected["trace_id"], projected["event"], projected["action"], projected["target"],
        projected["summary"], projected["decision"], projected["reason"], projected["status"],
        projected["data"]["error_type"], projected["data"]["stdout"], projected["data"]["stderr"],
        projected["data"]["path"], projected["data"]["entries"][0]["name"],
        projected["data"]["entries"][0]["type"], pending["trace_id"], pending["target"],
        pending["approval_id"], pending_path["trace_id"], pending_path["target"], pending_path["approval_id"],
    ])


def test_projected_dynamic_strings_are_truncated_everywhere() -> None:
    long_text = "x" * 8001
    projected = project_event({
        "trace_id": long_text,
        "event": long_text,
        "action": long_text,
        "target": long_text,
        "summary": long_text,
        "decision": long_text,
        "reason": long_text,
        "status": long_text,
        "data": {
            "error_type": long_text,
            "stdout": long_text,
            "stderr": long_text,
            "path": long_text,
            "entries": [{"name": long_text, "type": long_text}],
        },
    })
    pending_command = project_pending_action(
        Action(ActionKind.RUN_COMMAND, {"command": f"python {long_text}"}),
        trace_id=long_text,
        step=3,
        approval_id=long_text,
    )
    pending_path = project_pending_action(
        Action(ActionKind.READ_FILE, {"path": long_text}),
        trace_id=long_text,
        step=3,
        approval_id=long_text,
    )

    expected_text = long_text[:8000]
    assert projected == {
        "trace_id": expected_text,
        "event": expected_text,
        "action": expected_text,
        "target": expected_text,
        "summary": expected_text,
        "decision": expected_text,
        "reason": expected_text,
        "status": expected_text,
        "data": {
            "error_type": expected_text,
            "stdout": expected_text,
            "stderr": expected_text,
            "path": expected_text,
            "entries": [{"name": expected_text, "type": expected_text}],
        },
    }
    assert pending_command == {
        "trace_id": expected_text,
        "event": "approval_required",
        "step": 3,
        "action": "run_command",
        "target": f"python {long_text}"[:8000],
        "approval_id": expected_text,
    }
    assert pending_path == {
        "trace_id": expected_text,
        "event": "approval_required",
        "step": 3,
        "action": "read_file",
        "target": expected_text,
        "approval_id": expected_text,
    }
    assert all(
        len(value) == 8000
        for value in _strings_in({"event": projected, "command": pending_command, "path": pending_path})
        if len(value) > len("approval_required")
    )


def _strings_in(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings_in(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings_in(item)]
    return []
