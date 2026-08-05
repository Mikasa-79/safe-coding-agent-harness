"""Safe human-readable rendering for live Harness events."""
from __future__ import annotations


def render_event(event: dict) -> str:
    """Render event metadata without file contents or raw tool data."""
    trace = event.get("trace_id", "-")
    event_type = event["event"]
    if event_type == "run_started":
        return f"[TRACE {trace}] Harness run started"
    if event_type == "memory_loaded":
        enabled = "on" if event.get("enabled") else "off"
        return f"[MEMORY {trace}] enabled={enabled}; relevant={event.get('count', 0)}"
    if event_type == "decision":
        target = f"; target={event['target']}" if event.get("target") else ""
        return f"[STEP {event.get('step')} {trace}] LLM -> {event['action']}{target}"
    if event_type == "tool_result":
        data = event.get("data", {})
        exit_code = data.get("exit_code")
        suffix = f"; exit_code={exit_code}" if exit_code is not None else ""
        outcome = "PASS" if event["ok"] else "FAIL"
        return f"[FEEDBACK {trace}] {event['action']} -> {outcome}; {event['summary']}{suffix}"
    if event_type == "governance":
        reason = f"; {event['reason']}" if event.get("reason") else ""
        return f"[GUARD {trace}] {event['action']} -> {event['decision'].upper()}{reason}"
    if event_type == "dry_run":
        return f"[DRYRUN {trace}] {event['action']} -> SKIPPED; policy={event['decision'].upper()}"
    if event_type == "approval_approved":
        return f"[HITL {trace}] {event['action']} -> APPROVED"
    if event_type == "approval_rejected":
        return f"[HITL {trace}] {event['action']} -> REJECTED"
    if event_type == "memory_saved":
        return f"[MEMORY {trace}] safe run summary saved"
    if event_type in {"finished", "stopped"}:
        return f"[STOP {trace}] {event.get('status', event_type)}"
    return f"[{event_type.upper()} {trace}] {event.get('reason', '')}"
