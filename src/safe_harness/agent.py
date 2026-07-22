from __future__ import annotations

from .action_parser import ActionParseError
from .governance import Decision, Guardrail
from .llm import LLMClient
from .memory import MemoryStore, MemoryStoreError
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
    ) -> None:
        self.llm, self.guardrail, self.tools = llm, guardrail, tools
        self.max_steps, self.memory = max_steps, memory

    def run(self, task: str) -> RunState:
        state = RunState(task=task)
        if self.memory is not None:
            state.relevant_memories = [record.to_context() for record in self.memory.retrieve(task)]
        return self.continue_run(state)

    def continue_run(self, state: RunState) -> RunState:
        """Continue an existing run after an approval or a caller pause."""
        while state.step < self.max_steps and state.status == RunStatus.RUNNING:
            try:
                action = self.llm.decide(self._context(state))
            except ActionParseError as exc:
                state.step += 1
                state.history.append({"event": "parse_error", "reason": str(exc)})
                continue
            self._process(state, action)
        if state.status == RunStatus.RUNNING:
            state.status = RunStatus.MAX_STEPS
        self._persist_memory_if_terminal(state)
        return state

    def resolve_approval(self, state: RunState, approved: bool) -> RunState:
        if state.status != RunStatus.AWAITING_APPROVAL or not state.pending_action:
            raise ValueError("there is no action awaiting approval")
        action = state.pending_action
        state.pending_action = None
        if not approved:
            state.status = RunStatus.DENIED
            state.history.append({"event": "approval_rejected", "action": action.kind.value})
            self._persist_memory_if_terminal(state)
            return state
        state.status = RunStatus.RUNNING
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
            state.history.append({"event": "finished"})
            return
        verdict = self.guardrail.evaluate(action)
        state.history.append({"event": "governance", "action": action.kind.value, "decision": verdict.decision.value, "reason": verdict.reason})
        if verdict.decision == Decision.DENY:
            state.status = RunStatus.DENIED
            return
        if verdict.decision == Decision.ASK:
            state.status, state.pending_action = RunStatus.AWAITING_APPROVAL, action
            return
        self._execute(state, action)

    def _execute(self, state: RunState, action: Action) -> None:
        result: ToolResult = self.tools.execute(action)
        state.history.append({"event": "tool_result", "action": action.kind.value, "ok": result.ok, "summary": result.summary, "data": result.data})

    def _persist_memory_if_terminal(self, state: RunState) -> None:
        terminal = state.status not in {RunStatus.RUNNING, RunStatus.AWAITING_APPROVAL}
        if not terminal or self.memory is None or state.memory_saved:
            return
        try:
            self.memory.append_run(state)
        except MemoryStoreError as exc:
            state.history.append({"event": "memory_error", "reason": str(exc)})
        finally:
            state.memory_saved = True
