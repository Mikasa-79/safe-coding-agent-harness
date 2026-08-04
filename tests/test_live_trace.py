from pathlib import Path

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, RunStatus
from safe_harness.tools import ToolDispatcher
from safe_harness.trace import render_event


def test_observer_receives_harness_events_in_execution_order(tmp_path: Path) -> None:
    events: list[dict] = []
    harness = AgentHarness(
        ScriptedMockLLM([Action(ActionKind.RUN_TESTS), Action(ActionKind.FINISH)]),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        max_steps=2,
        observer=events.append,
    )

    state = harness.run("run tests then finish")

    assert state.status == RunStatus.COMPLETED
    assert [event["event"] for event in events] == [
        "run_started",
        "memory_loaded",
        "decision",
        "governance",
        "tool_result",
        "decision",
        "finished",
    ]
    assert len({event["trace_id"] for event in events}) == 1
    assert events[2]["action"] == "run_tests"
    assert events[4]["ok"] is False


def test_decision_trace_omits_file_content_and_redacts_credentials(tmp_path: Path) -> None:
    events: list[dict] = []
    secret = "sk-not-a-real-secret-123456789"
    harness = AgentHarness(
        ScriptedMockLLM(
            [
                Action(
                    ActionKind.WRITE_FILE,
                    {"path": "src/example.py", "content": f"API_KEY={secret}"},
                ),
                Action(ActionKind.RUN_COMMAND, {"command": f"echo token={secret}"}),
            ]
        ),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        max_steps=2,
        observer=events.append,
    )

    harness.run("exercise safe trace")
    rendered = str(events)

    assert secret not in rendered
    assert "API_KEY=" not in rendered
    command_decision = [event for event in events if event.get("action") == "run_command" and event["event"] == "decision"][0]
    assert "[REDACTED]" in command_decision["target"]


def test_event_renderer_uses_visible_harness_labels_without_raw_data() -> None:
    decision = render_event({"trace_id": "abc123", "event": "decision", "step": 1, "action": "read_file", "target": "src/app.py"})
    feedback = render_event({
        "trace_id": "abc123",
        "event": "tool_result",
        "action": "read_file",
        "ok": True,
        "summary": "read src/app.py",
        "data": {"content": "must stay hidden"},
    })

    assert decision == "[STEP 1 abc123] LLM -> read_file; target=src/app.py"
    assert "[FEEDBACK abc123] read_file -> PASS" in feedback
    assert "must stay hidden" not in feedback


def test_event_renderer_makes_dry_run_skips_visible() -> None:
    rendered = render_event(
        {"trace_id": "abc123", "event": "dry_run", "action": "run_command", "decision": "ask"}
    )

    assert rendered == "[DRYRUN abc123] run_command -> SKIPPED; policy=ASK"
