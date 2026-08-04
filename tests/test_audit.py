import json
from pathlib import Path
import subprocess
import sys

import pytest

from safe_harness.agent import AgentHarness
from safe_harness.audit import AuditLogError, AuditLogWriter
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, RunStatus
from safe_harness.tools import ToolDispatcher


def _records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_audit_log_is_versioned_redacted_and_omits_raw_tool_data(tmp_path: Path) -> None:
    source = tmp_path / "src" / "info.txt"
    source.parent.mkdir()
    private_content = "private file body"
    source.write_text(private_content, encoding="utf-8")
    credential = "sk-not-a-real-secret-123456789"
    writer = AuditLogWriter(tmp_path)
    harness = AgentHarness(
        ScriptedMockLLM(
            [
                Action(ActionKind.READ_FILE, {"path": "src/info.txt"}),
                Action(ActionKind.RUN_COMMAND, {"command": f"echo token={credential}"}),
            ]
        ),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        max_steps=2,
        observer=writer,
    )

    state = harness.run("read a file then request a command")
    raw_log = writer.path.read_text(encoding="utf-8")
    records = _records(writer.path)

    assert state.status == RunStatus.AWAITING_APPROVAL
    assert private_content not in raw_log
    assert credential not in raw_log
    assert "[REDACTED]" in raw_log
    assert all(record["version"] == 1 for record in records)
    assert all(record["recorded_at"].endswith("Z") for record in records)
    assert len({record["trace_id"] for record in records}) == 1
    assert all("data" not in record for record in records)
    feedback = next(record for record in records if record["event"] == "tool_result")
    assert feedback["summary"] == "read src/info.txt"


def test_audit_log_appends_multiple_runs_with_distinct_trace_ids(tmp_path: Path) -> None:
    writer = AuditLogWriter(tmp_path)
    for task in ("first run", "second run"):
        harness = AgentHarness(
            ScriptedMockLLM([Action(ActionKind.FINISH)]),
            Guardrail(tmp_path),
            ToolDispatcher(tmp_path),
            observer=writer,
        )
        assert harness.run(task).status == RunStatus.COMPLETED

    records = _records(writer.path)
    started = [record for record in records if record["event"] == "run_started"]

    assert len(started) == 2
    assert len({record["trace_id"] for record in started}) == 2
    assert writer.path == tmp_path / ".safe-harness" / "audit.jsonl"


def test_audit_write_failure_does_not_interrupt_harness(tmp_path: Path) -> None:
    (tmp_path / ".safe-harness").write_text("blocks directory creation", encoding="utf-8")
    harness = AgentHarness(
        ScriptedMockLLM([Action(ActionKind.FINISH)]),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        observer=AuditLogWriter(tmp_path),
    )

    state = harness.run("finish despite audit failure")

    assert state.status == RunStatus.COMPLETED
    assert any(event["event"] == "observer_error" for event in state.history)


def test_audit_path_cannot_escape_workspace(tmp_path: Path) -> None:
    with pytest.raises(AuditLogError, match="escapes workspace"):
        AuditLogWriter(tmp_path, Path("../audit.jsonl"))


def test_audit_keeps_only_bounded_safe_tool_metadata(tmp_path: Path) -> None:
    writer = AuditLogWriter(tmp_path, max_text_length=12)

    writer(
        {
            "trace_id": "trace-123",
            "event": "tool_result",
            "action": "run_tests",
            "ok": False,
            "summary": "a very long failure summary",
            "data": {
                "exit_code": 1,
                "error_type": "timeout",
                "stdout": "must not be persisted",
                "stderr": "must not be persisted either",
            },
        }
    )
    record = _records(writer.path)[0]

    assert record["summary"] == "a very long "
    assert record["exit_code"] == 1
    assert record["error_type"] == "timeout"
    assert "stdout" not in record
    assert "stderr" not in record


def test_cli_help_exposes_explicit_audit_log_switch() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "safe_harness.cli", "--help"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0
    assert "--audit-log" in completed.stdout
    assert "Append safe events to workspace" in completed.stdout
    assert "--dry-run" in completed.stdout


def test_audit_log_rotates_with_bounded_backups(tmp_path: Path) -> None:
    writer = AuditLogWriter(tmp_path, max_bytes=180, backup_count=2)
    for index in range(8):
        writer({"trace_id": "trace", "event": "step", "step": index, "summary": "x" * 40})

    backups = [writer.path.with_name(f"audit.jsonl.{index}") for index in (1, 2)]
    assert writer.path.exists()
    assert all(path.exists() for path in backups)
    assert not writer.path.with_name("audit.jsonl.3").exists()
    for path in [writer.path, *backups]:
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        assert records and all(record["version"] == 1 for record in records)
