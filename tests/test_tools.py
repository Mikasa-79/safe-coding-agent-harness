from pathlib import Path
import subprocess
import sys

from safe_harness.models import Action, ActionKind
from safe_harness.tools import MAX_STREAM_CHARS, ToolDispatcher


def test_list_files_is_cross_platform_structured_and_hides_secret_files(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "README.md").write_text("read me", encoding="utf-8")
    (tmp_path / ".env.local").write_text("SECRET=must-not-appear", encoding="utf-8")

    result = ToolDispatcher(tmp_path).execute(Action(ActionKind.LIST_FILES, {"path": "."}))

    assert result.ok is True
    assert result.data["entries"] == [
        {"name": "src", "type": "directory"},
        {"name": "README.md", "type": "file"},
    ]
    assert ".env.local" not in str(result.data)


def test_list_files_reports_missing_and_non_directory_paths(tmp_path: Path) -> None:
    (tmp_path / "file.txt").write_text("content", encoding="utf-8")
    dispatcher = ToolDispatcher(tmp_path)

    missing = dispatcher.execute(Action(ActionKind.LIST_FILES, {"path": "missing"}))
    file_path = dispatcher.execute(Action(ActionKind.LIST_FILES, {"path": "file.txt"}))

    assert missing.ok is False
    assert missing.summary == "directory does not exist: missing"
    assert file_path.ok is False
    assert file_path.summary == "path is not a directory: file.txt"


def test_command_timeout_becomes_structured_tool_feedback(tmp_path: Path, monkeypatch) -> None:
    def raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=30)

    monkeypatch.setattr(subprocess, "run", raise_timeout)
    result = ToolDispatcher(tmp_path).execute(Action(ActionKind.RUN_COMMAND, {"command": "slow-command"}))

    assert result.ok is False
    assert result.summary == "command timed out"
    assert result.data == {"error_type": "timeout", "timeout_seconds": 30}


def test_run_command_preserves_quoted_arguments(tmp_path: Path) -> None:
    command = f'"{sys.executable}" -c "print(\'hello world\')"'

    result = ToolDispatcher(tmp_path).execute(Action(ActionKind.RUN_COMMAND, {"command": command}))

    assert result.ok is True
    assert result.data["stdout"].strip() == "hello world"
    assert result.data["stdout_truncated"] is False


def test_run_command_rejects_invalid_quoting(tmp_path: Path) -> None:
    result = ToolDispatcher(tmp_path).execute(
        Action(ActionKind.RUN_COMMAND, {"command": 'python -c "unterminated'})
    )

    assert result.ok is False
    assert result.data["error_type"] == "invalid_command"


def test_command_output_is_bounded_and_reports_truncation(tmp_path: Path, monkeypatch) -> None:
    completed = subprocess.CompletedProcess(["example"], 1, "x" * (MAX_STREAM_CHARS + 5), "y" * 4)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: completed)

    result = ToolDispatcher(tmp_path).execute(Action(ActionKind.RUN_COMMAND, {"command": "example"}))

    assert len(result.data["stdout"]) == MAX_STREAM_CHARS
    assert result.data["stdout_truncated"] is True
    assert result.data["stderr"] == "yyyy"
    assert result.data["stderr_truncated"] is False
