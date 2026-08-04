from pathlib import Path

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.memory import MemoryStore
from safe_harness.models import Action, ActionKind, RunState, RunStatus
from safe_harness.tools import ToolDispatcher


def completed_state(task: str, marker: str = "") -> RunState:
    return RunState(
        task=task,
        status=RunStatus.COMPLETED,
        step=2,
        history=[
            {"event": "governance", "action": "run_tests", "decision": "allow", "reason": marker},
            {
                "event": "tool_result",
                "action": "run_tests",
                "ok": True,
                "summary": "command passed",
                "data": {"stdout": "raw output must not persist", "content": "file body must not persist"},
            },
            {"event": "finished"},
        ],
    )


def test_memory_persists_safe_summary_and_reloads_in_a_new_instance(tmp_path: Path) -> None:
    MemoryStore(tmp_path).append_run(completed_state("repair calculator tests"))

    reloaded = MemoryStore(tmp_path).retrieve("repair calculator again")
    raw_memory = (tmp_path / ".safe-harness" / "memory.jsonl").read_text(encoding="utf-8")

    assert len(reloaded) == 1
    assert reloaded[0].status == "completed"
    assert "run_tests=passed" in reloaded[0].summary
    assert "raw output must not persist" not in raw_memory
    assert "file body must not persist" not in raw_memory
    assert MemoryStore(tmp_path).retrieve("unrelated weather forecast") == []


def test_memory_redacts_credentials_before_writing(tmp_path: Path) -> None:
    secret = "sk-not-a-real-secret-123456789"
    state = completed_state(
        f"debug OPENAI_API_KEY={secret} with Bearer abcdefghijklmnop",
        marker=f"token={secret}",
    )

    MemoryStore(tmp_path).append_run(state)
    raw_memory = (tmp_path / ".safe-harness" / "memory.jsonl").read_text(encoding="utf-8")

    assert secret not in raw_memory
    assert "Bearer abcdefghijklmnop" not in raw_memory
    assert "[REDACTED]" in raw_memory


def test_memory_skips_corrupt_records_and_limits_results(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path, max_results=3)
    store.path.parent.mkdir(parents=True)
    store.path.write_text("{not valid json}\n", encoding="utf-8")
    for index in range(5):
        store.append_run(completed_state(f"repair calculator module {index}"))

    records = MemoryStore(tmp_path, max_results=3).retrieve("repair calculator module")

    assert len(records) == 3
    assert records[0].task.endswith("4")


def test_agent_injects_relevant_memory_and_saves_terminal_run(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path)
    store.append_run(completed_state("repair calculator tests"))
    llm = ScriptedMockLLM([Action(ActionKind.FINISH)])
    harness = AgentHarness(
        llm,
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        max_steps=1,
        memory=MemoryStore(tmp_path),
    )

    state = harness.run("repair calculator again")

    assert state.status == RunStatus.COMPLETED
    assert state.memory_saved is True
    assert len(llm.contexts[0]["relevant_memories"]) == 1
    assert llm.contexts[0]["relevant_memories"][0]["task"] == "repair calculator tests"
    assert len(MemoryStore(tmp_path).retrieve("repair calculator")) == 2


def test_memory_compacts_to_newest_persisted_records(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path, max_persisted_records=2)
    for index in range(4):
        store.append_run(completed_state(f"repair module {index}"))

    lines = store.path.read_text(encoding="utf-8").splitlines()
    records = MemoryStore(tmp_path).retrieve("repair module")

    assert len(lines) == 2
    assert {record.task for record in records} == {"repair module 2", "repair module 3"}
    assert not store.path.with_name("memory.jsonl.tmp").exists()
