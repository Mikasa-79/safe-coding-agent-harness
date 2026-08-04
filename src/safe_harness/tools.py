from __future__ import annotations

from pathlib import Path
import shlex
import subprocess
import sys

from .models import Action, ActionKind, ToolResult
from .policy import DEFAULT_POLICY, HarnessPolicy

COMMAND_TIMEOUT_SECONDS = 30
MAX_STREAM_CHARS = 8_000


class ToolDispatcher:
    def __init__(self, workspace: Path, policy: HarnessPolicy = DEFAULT_POLICY) -> None:
        self.workspace = workspace.resolve()
        self.policy = policy

    def execute(self, action: Action) -> ToolResult:
        if action.kind == ActionKind.LIST_FILES:
            return self._list_files(str(action.arguments["path"]))
        if action.kind == ActionKind.READ_FILE:
            return self._read_file(str(action.arguments["path"]))
        if action.kind == ActionKind.WRITE_FILE:
            return self._write_file(str(action.arguments["path"]), str(action.arguments["content"]))
        if action.kind == ActionKind.RUN_TESTS:
            # Use the interpreter that launched the Harness, so a virtual
            # environment's pytest is also used inside the target workspace.
            return self._run([sys.executable, "-m", "pytest"])
        if action.kind == ActionKind.RUN_COMMAND:
            try:
                command = shlex.split(str(action.arguments["command"]), posix=True)
            except ValueError:
                return ToolResult(False, "command has invalid quoting", {"error_type": "invalid_command"})
            if not command:
                return ToolResult(False, "command is empty", {"error_type": "invalid_command"})
            return self._run(command)
        return ToolResult(False, f"unsupported tool action: {action.kind}")

    def _path(self, raw_path: str) -> Path:
        return (self.workspace / raw_path).resolve()

    def _read_file(self, raw_path: str) -> ToolResult:
        path = self._path(raw_path)
        try:
            return ToolResult(True, f"read {raw_path}", {"content": path.read_text(encoding="utf-8")})
        except OSError as exc:
            return ToolResult(False, f"cannot read {raw_path}: {exc}")

    def _list_files(self, raw_path: str) -> ToolResult:
        path = self._path(raw_path)
        if not path.exists():
            return ToolResult(False, f"directory does not exist: {raw_path}")
        if not path.is_dir():
            return ToolResult(False, f"path is not a directory: {raw_path}")
        try:
            children = sorted(path.iterdir(), key=lambda child: (not child.is_dir(), child.name.lower()))
            visible = [child for child in children if child.name not in self.policy.secret_file_names]
            truncated = len(visible) > 200
            entries = [
                {"name": child.name, "type": "directory" if child.is_dir() else "file"}
                for child in visible[:200]
            ]
            return ToolResult(
                True,
                f"listed {raw_path}: {len(entries)} entries" + (" (truncated)" if truncated else ""),
                {"path": raw_path, "entries": entries, "truncated": truncated},
            )
        except OSError as exc:
            return ToolResult(False, f"cannot list {raw_path}: {exc}")

    def _write_file(self, raw_path: str, content: str) -> ToolResult:
        path = self._path(raw_path)
        if not self.policy.writable_dirs or path.relative_to(self.workspace).parts[0] not in self.policy.writable_dirs:
            return ToolResult(False, "path is not in a writable directory")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return ToolResult(True, f"wrote {raw_path}")

    def _run(self, command: list[str]) -> ToolResult:
        try:
            completed = subprocess.run(
                command,
                cwd=self.workspace,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT_SECONDS,
                check=False,
            )
        except FileNotFoundError:
            return ToolResult(False, "command executable not found", {"error_type": "not_found"})
        except subprocess.TimeoutExpired:
            return ToolResult(
                False,
                "command timed out",
                {"error_type": "timeout", "timeout_seconds": COMMAND_TIMEOUT_SECONDS},
            )
        except OSError:
            return ToolResult(False, "command could not start", {"error_type": "os_error"})
        stdout, stdout_truncated = _bounded_text(completed.stdout)
        stderr, stderr_truncated = _bounded_text(completed.stderr)
        return ToolResult(
            completed.returncode == 0,
            "command passed" if completed.returncode == 0 else "command failed",
            {
                "exit_code": completed.returncode,
                "stdout": stdout,
                "stderr": stderr,
                "stdout_truncated": stdout_truncated,
                "stderr_truncated": stderr_truncated,
            },
        )


def _bounded_text(value: str | None, limit: int = MAX_STREAM_CHARS) -> tuple[str, bool]:
    text = value or ""
    if len(text) <= limit:
        return text, False
    return text[:limit], True
