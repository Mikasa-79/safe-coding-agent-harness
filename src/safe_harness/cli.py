"""Local command-line entry point for the safe Coding Agent Harness."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import __version__
from .agent import AgentHarness
from .audit import AuditLogWriter
from .memory import MemoryStore, MemoryStoreError
from .models import RunStatus
from .governance import Guardrail
from .openai_compatible import LLMRequestError, OpenAICompatibleLLM, load_settings
from .policy import PolicyError, load_policy
from .tools import ToolDispatcher
from .trace import render_event


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a controlled Coding Agent task in one workspace.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("task", help="The coding task for the agent.")
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="Workspace to expose to the agent (default: current directory).")
    parser.add_argument("--policy", type=Path, default=Path("config/policy.json"), help="Path to the governance policy JSON file.")
    parser.add_argument("--max-steps", type=int, help="Override the policy's maximum LLM decision rounds.")
    parser.add_argument("--show-events", action="store_true", help="Print a safe summary of each governance and tool event.")
    parser.add_argument("--audit-log", action="store_true", help="Append safe events to workspace .safe-harness/audit.jsonl.")
    parser.add_argument("--dry-run", action="store_true", help="Evaluate actions and show governance decisions without executing tools.")
    parser.add_argument("--no-memory", action="store_true", help="Disable workspace-local cross-session memory for this run.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    try:
        policy = load_policy(args.policy)
        max_steps = args.max_steps if args.max_steps is not None else policy.max_steps
        if max_steps < 1:
            raise PolicyError("max_steps must be a positive integer")
        llm = OpenAICompatibleLLM(load_settings())
        memory = None if args.no_memory else MemoryStore(workspace)
        observers: list[Callable[[dict[str, Any]], None]] = []
        if args.show_events:
            observers.append(_print_event)
        if args.audit_log:
            observers.append(AuditLogWriter(workspace))
        harness = AgentHarness(
            llm,
            Guardrail(workspace, policy),
            ToolDispatcher(workspace, policy),
            max_steps=max_steps,
            memory=memory,
            observer=_combine_observers(observers),
            dry_run=args.dry_run,
        )
        state = harness.run(args.task)
        while state.status == RunStatus.AWAITING_APPROVAL:
            action = state.pending_action
            print(f"Approval required for: {action.kind.value if action else 'unknown action'}")
            approved = input("Approve? [y/N]: ").strip().lower() in {"y", "yes"}
            state = harness.resolve_approval(state, approved)
            if state.status == RunStatus.RUNNING:
                state = harness.continue_run(state)
    except (LLMRequestError, MemoryStoreError, PolicyError) as exc:
        print(f"Harness setup failed: {exc}")
        return 2

    print(f"Final status: {state.status.value}; steps: {state.step}")
    return 0 if state.status == RunStatus.COMPLETED else 1


def _print_event(event: dict) -> None:
    print(render_event(event))


def _combine_observers(
    observers: list[Callable[[dict[str, Any]], None]],
) -> Callable[[dict[str, Any]], None] | None:
    if not observers:
        return None

    def notify(event: dict[str, Any]) -> None:
        last_error: Exception | None = None
        for observer in observers:
            try:
                observer(dict(event))
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            raise last_error

    return notify


if __name__ == "__main__":
    raise SystemExit(main())
