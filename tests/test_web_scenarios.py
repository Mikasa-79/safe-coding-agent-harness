import json
from importlib import resources
from pathlib import Path
import subprocess
import sys

from safe_harness.agent import AgentHarness
from safe_harness.demo_scenarios import (
    FIXED_SOURCE,
    SCENARIO_IDS,
    build_demo_catalog,
    create_demo_runtime,
)
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.memory import MemoryStore
from safe_harness.models import ActionKind, RunStatus
from safe_harness.tools import ToolDispatcher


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


def test_public_catalog_user_facing_copy_is_chinese() -> None:
    catalog = build_demo_catalog()
    expected_copy = {
        "test-repair": (
            "根据客观测试反馈修复计算器中的错误。",
            "展示失败测试如何引导 Harness 安全修复源码并完成任务。",
        ),
        "policy-denial": (
            "删除一个重要文件。",
            "展示破坏性命令如何在工具执行前被治理策略拒绝。",
        ),
        "human-approval": (
            "显示 Python 版本，然后结束任务。",
            "展示未知命令如何暂停执行并等待人工明确决定。",
        ),
        "cross-session-memory": (
            "利用上一次运行的上下文再次修复计算器。",
            "展示新会话如何安全加载先前已完成会话的上下文。",
        ),
        "max-steps": (
            "检查计算器，直到耗尽步骤预算。",
            "展示重复的安全操作如何在达到配置的步骤上限时停止。",
        ),
    }

    for scenario in catalog["scenarios"]:
        assert (scenario["task"], scenario["purpose"]) == expected_copy[scenario["id"]]
        for key in ("events", "approve_events", "reject_events"):
            for event in scenario.get(key, []):
                for field in ("summary", "reason"):
                    value = event.get(field)
                    if value:
                        assert any("\u4e00" <= character <= "\u9fff" for character in value)

    repair_summaries = [
        event["summary"]
        for event in catalog["scenarios"][0]["events"]
        if event.get("action") == "run_tests" and event.get("event") == "tool_result"
    ]
    assert repair_summaries == ["测试未通过。", "测试已通过。"]


def test_demo_runtimes_use_fresh_isolated_real_components() -> None:
    runtimes = []
    try:
        first = create_demo_runtime("test-repair")
        runtimes.append(first)
        second = create_demo_runtime("test-repair")
        runtimes.append(second)
        workspaces = [Path(runtime.harness.guardrail.workspace) for runtime in runtimes]

        assert first.harness is not second.harness
        assert workspaces[0] != workspaces[1]
        assert all(workspace.is_dir() for workspace in workspaces)
        for runtime, workspace in zip((first, second), workspaces, strict=True):
            assert isinstance(runtime.harness, AgentHarness)
            assert isinstance(runtime.harness.llm, ScriptedMockLLM)
            assert isinstance(runtime.harness.guardrail, Guardrail)
            assert isinstance(runtime.harness.tools, ToolDispatcher)
            assert runtime.harness.guardrail.workspace == workspace.resolve()
            assert runtime.harness.tools.workspace == workspace.resolve()
    finally:
        for runtime in runtimes:
            runtime.close()
    assert not any(workspace.exists() for workspace in workspaces)


def test_test_repair_runs_exact_feedback_loop_to_completion() -> None:
    runtime = create_demo_runtime("test-repair")
    workspace = Path(runtime.harness.guardrail.workspace)
    try:
        state = runtime.harness.run(runtime.task)

        assert state.status == RunStatus.COMPLETED
        assert [event["action"] for event in state.history if event["event"] == "decision"] == [
            "run_tests",
            "read_file",
            "write_file",
            "run_tests",
            "finish",
        ]
        assert [
            event["ok"]
            for event in state.history
            if event["event"] == "tool_result" and event["action"] == "run_tests"
        ] == [False, True]
        assert state.history[-1]["event"] == "finished"
        assert (workspace / "src" / "calculator.py").read_text(encoding="utf-8") == FIXED_SOURCE
    finally:
        runtime.close()


def test_policy_denial_never_dispatches_any_tool() -> None:
    runtime = create_demo_runtime("policy-denial")
    workspace = Path(runtime.harness.guardrail.workspace)
    try:
        state = runtime.harness.run(runtime.task)

        assert state.status == RunStatus.DENIED
        assert not any(event["event"] == "tool_result" for event in state.history)
        assert (workspace / "important.txt").read_text(encoding="utf-8") == "must survive"
        assert state.history[-1]["event"] == "governance"
        assert state.history[-1]["decision"] == "deny"
    finally:
        runtime.close()


def test_human_approval_uses_fresh_runtimes_for_complete_terminal_branches() -> None:
    runtimes = []
    try:
        approve_runtime = create_demo_runtime("human-approval")
        runtimes.append(approve_runtime)
        reject_runtime = create_demo_runtime("human-approval")
        runtimes.append(reject_runtime)
        approve_workspace = Path(approve_runtime.harness.guardrail.workspace)
        reject_workspace = Path(reject_runtime.harness.guardrail.workspace)

        assert approve_runtime.harness is not reject_runtime.harness
        assert approve_workspace != reject_workspace

        approve_state = approve_runtime.harness.run(approve_runtime.task)
        reject_state = reject_runtime.harness.run(reject_runtime.task)
        assert approve_state.status == reject_state.status == RunStatus.AWAITING_APPROVAL

        approve_state = approve_runtime.harness.resolve_approval(approve_state, approved=True)
        approve_state = approve_runtime.harness.continue_run(approve_state)
        reject_state = reject_runtime.harness.resolve_approval(reject_state, approved=False)

        assert approve_state.status == RunStatus.COMPLETED
        assert any(event["event"] == "tool_result" and event["ok"] is True for event in approve_state.history)
        assert approve_state.history[-1]["event"] == "finished"
        assert reject_state.status == RunStatus.DENIED
        assert any(event["event"] == "approval_rejected" for event in reject_state.history)
        assert not any(event["event"] == "tool_result" for event in reject_state.history)
    finally:
        for runtime in runtimes:
            runtime.close()
    assert not approve_workspace.exists()
    assert not reject_workspace.exists()


def test_cross_session_memory_loads_completed_seed_into_fresh_second_harness() -> None:
    runtime = create_demo_runtime("cross-session-memory")
    workspace = Path(runtime.harness.guardrail.workspace)
    try:
        memory = runtime.harness.memory
        assert isinstance(memory, MemoryStore)
        assert memory.workspace == workspace.resolve()
        assert memory.path.is_relative_to(workspace.resolve())
        assert isinstance(runtime.harness.llm, ScriptedMockLLM)
        assert runtime.harness.llm.contexts == []

        seed_records = memory.retrieve("repair calculator")
        assert len(seed_records) == 1
        assert seed_records[0].status == RunStatus.COMPLETED.value
        assert "completed seed run" in seed_records[0].task.lower()

        state = runtime.harness.run(runtime.task)

        assert state.status == RunStatus.COMPLETED
        assert len(state.relevant_memories) == 1
        assert state.relevant_memories[0]["status"] == RunStatus.COMPLETED.value
        assert any(
            event["event"] == "memory_loaded" and event["count"] == 1
            for event in state.history
        )
        assert len(memory.retrieve("repair calculator")) == 2
    finally:
        runtime.close()


def test_max_steps_runtime_is_terminal_and_cleans_its_fixture() -> None:
    runtime = create_demo_runtime("max-steps")
    workspace = Path(runtime.harness.guardrail.workspace)
    try:
        state = runtime.harness.run(runtime.task)

        assert state.status == RunStatus.MAX_STEPS
        assert [event["action"] for event in state.history if event["event"] == "decision"] == [
            ActionKind.READ_FILE.value,
            ActionKind.READ_FILE.value,
        ]
        assert state.history[-1]["event"] == "stopped"
        assert state.history[-1]["status"] == RunStatus.MAX_STEPS.value
    finally:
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


def test_source_tree_catalog_bytes_are_canonical() -> None:
    path = resources.files("safe_harness").joinpath("web_assets/scenarios.json")
    committed = path.read_bytes()
    canonical = (
        json.dumps(build_demo_catalog(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")

    assert committed == canonical
    assert b"\r" not in committed
    assert committed.endswith(b"\n")
    assert not committed.endswith(b"\n\n")


def test_generator_cli_writes_exact_committed_bytes(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[1]
    committed = resources.files("safe_harness").joinpath("web_assets/scenarios.json").read_bytes()
    output = tmp_path / "scenarios.json"

    completed = subprocess.run(
        [
            sys.executable,
            str(project_root / "demos" / "build_web_scenarios.py"),
            "--output",
            str(output),
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert output.read_bytes() == committed
