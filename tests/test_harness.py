from pathlib import Path

import pytest

from safe_harness.action_parser import ActionParseError, parse_action
from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.memory import MemoryStore
from safe_harness.models import Action, ActionKind, RunStatus
from safe_harness.tools import ToolDispatcher


def make_harness(tmp_path: Path, actions: list[Action]) -> tuple[AgentHarness, ScriptedMockLLM]:
    llm = ScriptedMockLLM(actions)
    harness = AgentHarness(llm, Guardrail(tmp_path), ToolDispatcher(tmp_path), max_steps=4)
    return harness, llm


def test_dangerous_command_is_blocked_without_execution(tmp_path: Path) -> None:
    harness, _ = make_harness(tmp_path, [Action(ActionKind.RUN_COMMAND, {"command": "rm -rf important"})])

    state = harness.run("clean project")

    assert state.status == RunStatus.DENIED
    assert not (tmp_path / "important").exists()
    assert state.history[-1]["reason"] == "destructive command"


def test_failed_test_feedback_is_injected_into_next_turn(tmp_path: Path) -> None:
    harness, llm = make_harness(tmp_path, [
        Action(ActionKind.RUN_TESTS),
        Action(ActionKind.FINISH),
    ])

    state = harness.run("run tests and react to the result")

    assert state.status == RunStatus.COMPLETED
    assert len(llm.contexts) == 2
    feedback = llm.contexts[1]["recent_events"][-1]
    assert feedback["event"] == "tool_result"
    assert feedback["action"] == "run_tests"
    assert feedback["ok"] is False


def test_unlisted_command_requires_approval_then_executes(tmp_path: Path) -> None:
    harness, _ = make_harness(tmp_path, [Action(ActionKind.RUN_COMMAND, {"command": "python --version"})])

    state = harness.run("check Python")

    assert state.status == RunStatus.AWAITING_APPROVAL
    approved = harness.resolve_approval(state, approved=True)
    assert approved.status == RunStatus.RUNNING
    assert approved.history[-1]["event"] == "tool_result"


def test_missing_approved_command_becomes_feedback_instead_of_crashing(tmp_path: Path) -> None:
    harness, llm = make_harness(
        tmp_path,
        [
            Action(ActionKind.RUN_COMMAND, {"command": "definitely-missing-executable --version"}),
            Action(ActionKind.FINISH),
        ],
    )

    pending = harness.run("try a missing command")
    resumed = harness.resolve_approval(pending, approved=True)
    final = harness.continue_run(resumed)

    assert final.status == RunStatus.COMPLETED
    assert llm.contexts[1]["recent_events"][-1]["event"] == "tool_result"
    assert llm.contexts[1]["recent_events"][-1]["ok"] is False
    assert llm.contexts[1]["recent_events"][-1]["summary"] == "command executable not found"


def test_secret_and_workspace_escape_are_denied(tmp_path: Path) -> None:
    for path in (".env", "../outside.txt"):
        harness, _ = make_harness(tmp_path, [Action(ActionKind.READ_FILE, {"path": path})])
        state = harness.run("read a file")
        assert state.status == RunStatus.DENIED


def test_max_steps_stops_deterministically(tmp_path: Path) -> None:
    harness, _ = make_harness(tmp_path, [Action(ActionKind.READ_FILE, {"path": "missing.txt"})] * 4)

    state = harness.run("keep trying")

    assert state.status == RunStatus.MAX_STEPS
    assert state.step == 4


def test_json_action_parser_validates_schema() -> None:
    action = parse_action('{"kind": "write_file", "arguments": {"path": "src/app.py", "content": "x"}}')

    assert action.kind == ActionKind.WRITE_FILE
    assert action.arguments["path"] == "src/app.py"
    list_action = parse_action('{"kind": "list_files", "arguments": {"path": "."}}')
    assert list_action.kind == ActionKind.LIST_FILES

    with pytest.raises(ActionParseError, match="not valid JSON"):
        parse_action("I will read a file")
    with pytest.raises(ActionParseError, match="unknown action"):
        parse_action('{"kind": "delete_everything", "arguments": {}}')
    with pytest.raises(ActionParseError, match="must not be empty"):
        parse_action('{"kind": "read_file", "arguments": {"path": " "}}')
    with pytest.raises(ActionParseError, match="unknown argument"):
        parse_action('{"kind": "finish", "arguments": {"message": "done"}}')
    with pytest.raises(ActionParseError, match="unknown top-level"):
        parse_action('{"kind": "finish", "arguments": {}, "explanation": "done"}')
    with pytest.raises(ActionParseError, match="missing required"):
        parse_action('{"kind": "write_file", "arguments": {"path": "src/app.py"}}')


def test_invalid_model_json_becomes_feedback_not_a_crash(tmp_path: Path) -> None:
    class InvalidJsonLLM:
        def decide(self, context: dict) -> Action:
            raise ActionParseError("model response is not valid JSON")

    harness = AgentHarness(InvalidJsonLLM(), Guardrail(tmp_path), ToolDispatcher(tmp_path), max_steps=2)
    state = harness.run("do something")

    assert state.status == RunStatus.MAX_STEPS
    assert state.step == 2
    assert [event["event"] for event in state.history].count("parse_error") == 2


def test_dry_run_evaluates_actions_without_side_effects_or_approval(tmp_path: Path) -> None:
    target = tmp_path / "src" / "created.py"
    actions = [
        Action(ActionKind.WRITE_FILE, {"path": "src/created.py", "content": "changed"}),
        Action(ActionKind.RUN_COMMAND, {"command": "python --version"}),
        Action(ActionKind.FINISH),
    ]
    memory = MemoryStore(tmp_path)
    harness = AgentHarness(
        ScriptedMockLLM(actions),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        max_steps=3,
        memory=memory,
        dry_run=True,
    )

    state = harness.run("preview changes")

    assert state.status == RunStatus.COMPLETED
    assert not target.exists()
    dry_run_events = [event for event in state.history if event["event"] == "dry_run"]
    assert [event["decision"] for event in dry_run_events] == ["allow", "ask"]
    assert not any(event["event"] == "tool_result" for event in state.history)
    assert not memory.path.exists()
