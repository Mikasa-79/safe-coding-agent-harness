from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .action_parser import ActionParseError
from .governance import Decision, Guardrail
from .llm import LLMClient
from .memory import MemoryStore, MemoryStoreError, redact_sensitive_text
from .models import Action, ActionKind, RunState, RunStatus, ToolResult
from .tools import ToolDispatcher


class AgentHarness:
    def __init__(
        self,
        llm: LLMClient,
        guardrail: Guardrail,
        tools: ToolDispatcher,
        max_steps: int = 5,
        memory: MemoryStore | None = None,
        observer: Callable[[dict[str, Any]], None] | None = None,
        dry_run: bool = False,
        should_cancel: Callable[[], bool] | None = None,
    ) -> None:
        self.llm, self.guardrail, self.tools = llm, guardrail, tools
        self.max_steps, self.memory, self.observer = max_steps, memory, observer
        self.dry_run = dry_run
        self.should_cancel = should_cancel

    def run(self, task: str) -> RunState:
        state = RunState(task=task)
        self._record(state, {"event": "run_started"})
        if self.memory is not None:
            state.relevant_memories = [record.to_context() for record in self.memory.retrieve(task)]
        self._record(
            state,
            {
                "event": "memory_loaded",
                "enabled": self.memory is not None,
                "count": len(state.relevant_memories),
            },
        )
        return self.continue_run(state)

    def continue_run(self, state: RunState) -> RunState:
        """Continue an existing run after an approval or a caller pause."""
        while state.step < self.max_steps and state.status == RunStatus.RUNNING:
            if self._cancel_if_requested(state):
                break
            try:
                action = self.llm.decide(self._context(state))
            except ActionParseError as exc:
                state.step += 1
                self._record(state, {"event": "parse_error", "step": state.step, "reason": str(exc)})
                continue
            self._record(state, self._decision_event(state, action))
            self._process(state, action)
        if state.status == RunStatus.RUNNING:
            state.status = RunStatus.MAX_STEPS
            self._record(state, {"event": "stopped", "status": state.status.value, "step": state.step})
        self._persist_memory_if_terminal(state)
        return state

    def cancel(self, state: RunState) -> RunState:
        if state.status not in {RunStatus.RUNNING, RunStatus.AWAITING_APPROVAL}:
            raise ValueError("run is already terminal")
        state.status = RunStatus.CANCELLED
        state.pending_action = None
        self._record(state, {"event": "cancelled", "status": state.status.value, "step": state.step})
        self._persist_memory_if_terminal(state)
        return state

    def resolve_approval(self, state: RunState, approved: bool) -> RunState:
        if state.status != RunStatus.AWAITING_APPROVAL or not state.pending_action:
            raise ValueError("there is no action awaiting approval")
        action = state.pending_action
        state.pending_action = None
        if not approved:
            state.status = RunStatus.DENIED
            self._record(state, {"event": "approval_rejected", "step": state.step, "action": action.kind.value})
            self._persist_memory_if_terminal(state)
            return state
        state.status = RunStatus.RUNNING
        self._record(state, {"event": "approval_approved", "step": state.step, "action": action.kind.value})
        self._execute(state, action)
        return state

    def _context(self, state: RunState) -> dict:
        return {
            "task": state.task,
            "step": state.step,
            "relevant_memories": state.relevant_memories,
            "recent_events": state.history[-5:],
        }

    def _process(self, state: RunState, action: Action) -> None:
        state.step += 1
        if action.kind == ActionKind.FINISH:
            state.status = RunStatus.COMPLETED
            self._record(state, {"event": "finished", "step": state.step, "status": state.status.value})
            return
        verdict = self.guardrail.evaluate(action)
        self._record(
            state,
            {
                "event": "governance",
                "step": state.step,
                "action": action.kind.value,
                "decision": verdict.decision.value,
                "reason": verdict.reason,
            },
        )
        if self.dry_run:
            self._record(
                state,
                {
                    "event": "dry_run",
                    "step": state.step,
                    "action": action.kind.value,
                    "decision": verdict.decision.value,
                    "reason": "tool execution skipped",
                },
            )
            return
        if verdict.decision == Decision.DENY:
            state.status = RunStatus.DENIED
            return
        if verdict.decision == Decision.ASK:
            state.status, state.pending_action = RunStatus.AWAITING_APPROVAL, action
            return
        self._execute(state, action)

    def _execute(self, state: RunState, action: Action) -> None:
        result: ToolResult = self.tools.execute(action)
        self._record(
            state,
            {
                "event": "tool_result",
                "step": state.step,
                "action": action.kind.value,
                "ok": result.ok,
                "summary": result.summary,
                "data": result.data,
            },
        )

    def _cancel_if_requested(self, state: RunState) -> bool:
        if self.should_cancel is None or not self.should_cancel():
            return False
        state.status = RunStatus.CANCELLED
        self._record(state, {"event": "cancelled", "status": state.status.value, "step": state.step})
        self._persist_memory_if_terminal(state)
        return True

    def _persist_memory_if_terminal(self, state: RunState) -> None:
        terminal = state.status not in {RunStatus.RUNNING, RunStatus.AWAITING_APPROVAL}
        if not terminal or self.memory is None or state.memory_saved or self.dry_run:
            return
        try:
            self.memory.append_run(state)
        except MemoryStoreError as exc:
            self._record(state, {"event": "memory_error", "reason": str(exc)})
        finally:
            state.memory_saved = True
        if state.memory_saved and not any(event.get("event") == "memory_error" for event in state.history[-1:]):
            self._record(state, {"event": "memory_saved"})

    def _decision_event(self, state: RunState, action: Action) -> dict[str, Any]:
        event: dict[str, Any] = {
            "event": "decision",
            "step": state.step + 1,
            "action": action.kind.value,
        }
        if action.kind in {ActionKind.LIST_FILES, ActionKind.READ_FILE, ActionKind.WRITE_FILE}:
            event["target"] = redact_sensitive_text(str(action.arguments.get("path", "")))
        elif action.kind == ActionKind.RUN_COMMAND:
            event["target"] = redact_sensitive_text(str(action.arguments.get("command", "")))
        return event

    def _record(self, state: RunState, event: dict[str, Any]) -> None:
        safe_event = {"trace_id": state.trace_id, **event}
        state.history.append(safe_event)
        if self.observer is None:
            return
        try:
            self.observer(dict(safe_event))
        except Exception:
            state.history.append(
                {
                    "trace_id": state.trace_id,
                    "event": "observer_error",
                    "reason": "event observer failed",
                }
            )
