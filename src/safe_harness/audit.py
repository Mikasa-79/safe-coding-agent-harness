"""Rotating, redacted JSONL audit records for Harness events."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from .memory import redact_sensitive_text


class AuditLogError(RuntimeError):
    """A safe audit event could not be persisted."""


class AuditLogWriter:
    """Write a small allowlist of event fields inside the workspace."""

    def __init__(
        self,
        workspace: Path,
        relative_path: Path = Path(".safe-harness/audit.jsonl"),
        max_text_length: int = 500,
        max_bytes: int = 2_000_000,
        backup_count: int = 2,
    ) -> None:
        if max_text_length < 1 or max_bytes < 1 or backup_count < 1:
            raise ValueError("audit limits must be positive")
        self.workspace = workspace.resolve()
        self.path = (self.workspace / relative_path).resolve()
        if self.path == self.workspace or self.workspace not in self.path.parents:
            raise AuditLogError("audit path escapes workspace")
        self.max_text_length = max_text_length
        self.max_bytes = max_bytes
        self.backup_count = backup_count

    def __call__(self, event: dict[str, Any]) -> None:
        payload = self._safe_payload(event)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False) + "\n"
            self._rotate_if_needed(len(encoded.encode("utf-8")))
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(encoded)
        except (OSError, TypeError, ValueError) as exc:
            raise AuditLogError("could not persist audit event") from exc

    def _rotate_if_needed(self, incoming_bytes: int) -> None:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return
        if self.path.stat().st_size + incoming_bytes <= self.max_bytes:
            return
        for index in range(self.backup_count, 0, -1):
            source = self.path if index == 1 else self.path.with_name(f"{self.path.name}.{index - 1}")
            destination = self.path.with_name(f"{self.path.name}.{index}")
            if source.exists():
                source.replace(destination)

    def _safe_payload(self, event: Mapping[str, Any]) -> dict[str, Any]:
        trace_id = event.get("trace_id")
        event_type = event.get("event")
        if not isinstance(trace_id, str) or not isinstance(event_type, str):
            raise AuditLogError("audit event requires string trace_id and event")

        payload: dict[str, Any] = {
            "version": 1,
            "recorded_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "trace_id": self._safe_text(trace_id),
            "event": self._safe_text(event_type),
        }
        for name in ("step", "count"):
            value = event.get(name)
            if type(value) is int:
                payload[name] = value
        for name in ("enabled", "ok"):
            value = event.get(name)
            if isinstance(value, bool):
                payload[name] = value
        for name in ("action", "status", "decision", "reason", "target", "summary"):
            value = event.get(name)
            if isinstance(value, str):
                payload[name] = self._safe_text(value)

        data = event.get("data")
        if isinstance(data, Mapping):
            exit_code = data.get("exit_code")
            if type(exit_code) is int:
                payload["exit_code"] = exit_code
            error_type = data.get("error_type")
            if isinstance(error_type, str):
                payload["error_type"] = self._safe_text(error_type)
        return payload

    def _safe_text(self, value: str) -> str:
        return redact_sensitive_text(value)[: self.max_text_length]
