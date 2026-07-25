from pathlib import Path
import subprocess

from safe_harness.models import Action, ActionKind
from safe_harness.tools import ToolDispatcher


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
