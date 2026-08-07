import json
from importlib import resources
from pathlib import Path

import pytest

from safe_harness.demo_scenarios import SCENARIO_IDS, build_demo_catalog, create_demo_runtime


def test_catalog_contains_all_five_terminal_scenarios() -> None:
    catalog = build_demo_catalog()

    assert catalog["version"] == 1
    assert tuple(item["id"] for item in catalog["scenarios"]) == SCENARIO_IDS
    assert SCENARIO_IDS == (
        "test-repair",
        "policy-denial",
        "human-approval",
        "cross-session-memory",
        "max-steps",
    )
    assert all(item["purpose"] and item["events"] for item in catalog["scenarios"])


@pytest.fixture(scope="module")
def catalog() -> dict[str, object]:
    return build_demo_catalog()


def test_test_repair_records_failed_then_passed_tests(catalog: dict[str, object]) -> None:
    events = _scenario(catalog, "test-repair")["events"]

    assert [
        event["ok"]
        for event in events
        if event.get("event") == "tool_result" and event.get("action") == "run_tests"
    ] == [False, True]


def test_policy_denial_never_reaches_a_tool_after_deny(catalog: dict[str, object]) -> None:
    events = _scenario(catalog, "policy-denial")["events"]
    denial_index = next(
        index
        for index, event in enumerate(events)
        if event.get("event") == "governance" and event.get("decision") == "deny"
    )

    assert not any(event.get("event") == "tool_result" for event in events[denial_index + 1 :])


def test_human_approval_records_ask_before_each_fresh_decision(catalog: dict[str, object]) -> None:
    scenario = _scenario(catalog, "human-approval")

    for branch, decision in (("approve_events", "approval_approved"), ("reject_events", "approval_rejected")):
        events = scenario[branch]
        ask_index = next(
            index
            for index, event in enumerate(events)
            if event.get("event") == "governance" and event.get("decision") == "ask"
        )
        decision_index = next(index for index, event in enumerate(events) if event.get("event") == decision)
        assert ask_index < decision_index


def test_cross_session_memory_loads_prior_completed_context(catalog: dict[str, object]) -> None:
    events = _scenario(catalog, "cross-session-memory")["events"]

    assert any(event.get("event") == "memory_loaded" and event.get("count", 0) > 0 for event in events)


def test_max_steps_ends_with_the_terminal_step_limit(catalog: dict[str, object]) -> None:
    events = _scenario(catalog, "max-steps")["events"]

    assert events[-1]["event"] == "stopped"
    assert events[-1]["status"] == "max_steps"

    runtime = create_demo_runtime("max-steps")
    workspace = Path(runtime.harness.guardrail.workspace)
    assert workspace.is_dir()
    runtime.close()
    runtime.close()
    assert not workspace.exists()


def test_public_catalog_is_repeatable_and_contains_no_local_secrets() -> None:
    first = build_demo_catalog()
    second = build_demo_catalog()

    assert first == second
    text = json.dumps(first, ensure_ascii=False)
    assert "sk-" not in text
    assert ".env.local" not in text
    assert str(Path.cwd().resolve()) not in text
    assert '"stdout"' not in text
    assert '"stderr"' not in text
    assert '"timestamp"' not in text

    for scenario in first["scenarios"]:
        expected_trace_id = f"demo-{scenario['id']}"
        for key in ("events", "approve_events", "reject_events"):
            for event in scenario.get(key, []):
                assert event.get("trace_id") == expected_trace_id


def test_committed_catalog_matches_generated() -> None:
    path = resources.files("safe_harness").joinpath("web_assets/scenarios.json")
    committed = json.loads(path.read_text(encoding="utf-8"))
    assert committed == build_demo_catalog()


def _scenario(catalog: dict[str, object], scenario_id: str) -> dict[str, object]:
    scenarios = catalog["scenarios"]
    assert isinstance(scenarios, list)
    return next(item for item in scenarios if item["id"] == scenario_id)
