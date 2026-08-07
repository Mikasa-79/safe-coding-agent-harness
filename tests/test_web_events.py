import json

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
