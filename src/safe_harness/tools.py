from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from .models import Action, ActionKind, ToolResult
from .policy import DEFAULT_POLICY, HarnessPolicy


class ToolDispatcher:
    def __init__(self, workspace: Path, policy: HarnessPolicy = DEFAULT_POLICY) -> None:
        self.workspace = workspace.resolve()
        self.policy = policy

    def execute(self, action: Action) -> ToolResult:
        if action.kind == ActionKind.READ_FILE:
            return self._read_file(str(action.arguments["path"]))
        if action.kind == ActionKind.WRITE_FILE:
            return self._write_file(str(action.arguments["path"]), str(action.arguments["content"]))
        if action.kind == ActionKind.RUN_TESTS:
            # Use the interpreter that launched the Harness, so a virtual
            # environment's pytest is also used inside the target workspace.
            return self._run([sys.executable, "-m", "pytest"])
        if action.kind == ActionKind.RUN_COMMAND:
            return self._run(action.arguments["command"].split())
        return ToolResult(False, f"unsupported tool action: {action.kind}")

    def _path(self, raw_path: str) -> Path:
        return (self.workspace / raw_path).resolve()

    def _read_file(self, raw_path: str) -> ToolResult:
        path = self._path(raw_path)
        try:
            return ToolResult(True, f"read {raw_path}", {"content": path.read_text(encoding="utf-8")})
        except OSError as exc:
            return ToolResult(False, f"cannot read {raw_path}: {exc}")

    def _write_file(self, raw_path: str, content: str) -> ToolResult:
        path = self._path(raw_path)
        if not self.policy.writable_dirs or path.relative_to(self.workspace).parts[0] not in self.policy.writable_dirs:
            return ToolResult(False, "path is not in a writable directory")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return ToolResult(True, f"wrote {raw_path}")

    def _run(self, command: list[str]) -> ToolResult:
        completed = subprocess.run(command, cwd=self.workspace, capture_output=True, text=True, timeout=30, check=False)
        return ToolResult(completed.returncode == 0, "command passed" if completed.returncode == 0 else "command failed", {
            "exit_code": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr,
        })
