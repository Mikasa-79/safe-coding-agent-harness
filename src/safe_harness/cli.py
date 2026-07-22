"""Local command-line entry point for the safe Coding Agent Harness."""
from __future__ import annotations

import argparse
from pathlib import Path

from .agent import AgentHarness
from .memory import MemoryStore, MemoryStoreError
from .models import RunStatus
from .governance import Guardrail
from .openai_compatible import LLMRequestError, OpenAICompatibleLLM, load_settings
from .policy import PolicyError, load_policy
from .tools import ToolDispatcher


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a controlled Coding Agent task in one workspace.")
    parser.add_argument("task", help="The coding task for the agent.")
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="Workspace to expose to the agent (default: current directory).")
    parser.add_argument("--policy", type=Path, default=Path("config/policy.json"), help="Path to the governance policy JSON file.")
    parser.add_argument("--max-steps", type=int, help="Override the policy's maximum LLM decision rounds.")
    parser.add_argument("--show-events", action="store_true", help="Print a safe summary of each governance and tool event.")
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
        harness = AgentHarness(
            llm,
            Guardrail(workspace, policy),
            ToolDispatcher(workspace, policy),
            max_steps=max_steps,
            memory=memory,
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
    if args.show_events:
        for event in state.history:
            _print_event(event)
    return 0 if state.status == RunStatus.COMPLETED else 1


def _print_event(event: dict) -> None:
    """Print event metadata while omitting file contents and other large data."""
    if event["event"] == "tool_result":
        data = event.get("data", {})
        exit_code = data.get("exit_code")
        suffix = f"; exit_code={exit_code}" if exit_code is not None else ""
        print(f"tool_result: {event['action']}; ok={event['ok']}; {event['summary']}{suffix}")
    elif event["event"] == "governance":
        print(f"governance: {event['action']}; {event['decision']}; {event['reason']}")
    else:
        print(f"{event['event']}: {event.get('reason', '')}")


if __name__ == "__main__":
    raise SystemExit(main())
