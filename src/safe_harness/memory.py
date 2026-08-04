"""Safe, bounded cross-session memory backed by workspace-local JSONL."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

from .models import RunState


class MemoryStoreError(RuntimeError):
    """Memory could not be accessed safely."""


@dataclass(frozen=True)
class MemoryRecord:
    task: str
    status: str
    summary: str
    decisions: tuple[str, ...] = ()

    def to_context(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "status": self.status,
            "summary": self.summary,
            "decisions": list(self.decisions),
        }


class MemoryStore:
    """Append safe run summaries and retrieve a few relevant prior records."""

    def __init__(
        self,
        workspace: Path,
        relative_path: Path = Path(".safe-harness/memory.jsonl"),
        max_results: int = 3,
        max_loaded_records: int = 1000,
        max_persisted_records: int = 1000,
    ) -> None:
        if max_results < 1 or max_loaded_records < 1 or max_persisted_records < 1:
            raise ValueError("memory limits must be positive")
        self.workspace = workspace.resolve()
        self.path = (self.workspace / relative_path).resolve()
        if self.path != self.workspace and self.workspace not in self.path.parents:
            raise MemoryStoreError("memory path escapes workspace")
        self.max_results = max_results
        self.max_loaded_records = max_loaded_records
        self.max_persisted_records = max_persisted_records

    def append_run(self, state: RunState) -> None:
        """Persist a deterministic summary; never persist raw tool data."""
        record = self._record_from_state(state)
        payload = {"version": 1, **record.to_context()}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._compact_if_needed()
        except OSError as exc:
            raise MemoryStoreError("could not persist cross-session memory") from exc

    def _compact_if_needed(self) -> None:
        with self.path.open("r", encoding="utf-8") as stream:
            lines = deque(stream, maxlen=self.max_persisted_records + 1)
        if len(lines) <= self.max_persisted_records:
            return
        retained = list(lines)[-self.max_persisted_records :]
        temporary = self.path.with_name(f"{self.path.name}.tmp")
        with temporary.open("w", encoding="utf-8", newline="\n") as stream:
            stream.writelines(retained)
        temporary.replace(self.path)

    def retrieve(self, task: str, limit: int | None = None) -> list[MemoryRecord]:
        """Return recent relevant memories, highest keyword overlap first."""
        query_tokens = _tokens(redact_sensitive_text(task))
        if not query_tokens:
            return []
        records = self._load_records()
        scored: list[tuple[int, int, MemoryRecord]] = []
        for index, record in enumerate(records):
            record_tokens = _tokens(f"{record.task} {record.summary}")
            score = len(query_tokens & record_tokens)
            if score:
                scored.append((score, index, record))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        result_limit = self.max_results if limit is None else max(0, min(limit, self.max_results))
        return [record for _, _, record in scored[:result_limit]]

    def _load_records(self) -> list[MemoryRecord]:
        if not self.path.exists():
            return []
        try:
            with self.path.open("r", encoding="utf-8") as stream:
                lines = deque(stream, maxlen=self.max_loaded_records)
        except (OSError, UnicodeError):
            return []

        records: list[MemoryRecord] = []
        for line in lines:
            try:
                payload: Any = json.loads(line)
                record = _record_from_payload(payload)
            except (json.JSONDecodeError, TypeError, ValueError):
                continue
            if record is not None:
                records.append(record)
        return records

    def _record_from_state(self, state: RunState) -> MemoryRecord:
        actions: list[str] = []
        outcomes: list[str] = []
        decisions: list[str] = []
        for event in state.history:
            event_type = event.get("event")
            action = event.get("action")
            if event_type == "governance" and isinstance(action, str):
                decision = str(event.get("decision", "unknown"))
                reason = str(event.get("reason", ""))
                decisions.append(redact_sensitive_text(f"{action}: {decision}" + (f" ({reason})" if reason else "")))
            elif event_type == "tool_result" and isinstance(action, str):
                actions.append(action)
                outcomes.append(f"{action}={'passed' if event.get('ok') is True else 'failed'}")
            elif event_type == "finished":
                actions.append("finish")
            elif event_type == "parse_error":
                outcomes.append("action_parse=failed")
            elif event_type == "approval_rejected" and isinstance(action, str):
                decisions.append(f"{action}: approval_rejected")

        action_summary = ",".join(actions) if actions else "none"
        outcome_summary = ",".join(outcomes) if outcomes else "none"
        summary = redact_sensitive_text(f"steps={state.step}; actions={action_summary}; outcomes={outcome_summary}")
        return MemoryRecord(
            task=redact_sensitive_text(state.task),
            status=state.status.value,
            summary=summary,
            decisions=tuple(decisions[-5:]),
        )


def _record_from_payload(payload: Any) -> MemoryRecord | None:
    if not isinstance(payload, dict) or payload.get("version") != 1:
        return None
    task, status, summary, decisions = (
        payload.get("task"),
        payload.get("status"),
        payload.get("summary"),
        payload.get("decisions"),
    )
    if not isinstance(task, str) or not isinstance(status, str) or not isinstance(summary, str):
        return None
    if not isinstance(decisions, list) or any(not isinstance(item, str) for item in decisions):
        return None
    return MemoryRecord(
        redact_sensitive_text(task),
        redact_sensitive_text(status),
        redact_sensitive_text(summary),
        tuple(redact_sensitive_text(item) for item in decisions[:5]),
    )


def _tokens(text: str) -> set[str]:
    """Tokenize English identifiers and individual CJK characters deterministically."""
    return set(re.findall(r"[a-z0-9_.-]+|[\u4e00-\u9fff]", text.lower()))


_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b([a-z0-9_]*(?:api[_-]?key|token|password|secret)[a-z0-9_]*)\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|\S+)"
)
_BEARER_SECRET = re.compile(r"(?i)\bbearer\s+[a-z0-9._-]+")
_SK_SECRET = re.compile(r"\bsk-[a-zA-Z0-9_-]{8,}\b")


def redact_sensitive_text(text: str) -> str:
    """Redact common credential shapes before persistence or display."""
    sanitized = _SECRET_ASSIGNMENT.sub(lambda match: f"{match.group(1)}=[REDACTED]", str(text))
    sanitized = _BEARER_SECRET.sub("Bearer [REDACTED]", sanitized)
    return _SK_SECRET.sub("[REDACTED]", sanitized)
