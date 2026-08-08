import json
from pathlib import Path

import pytest

from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.memory import MemoryStore
from safe_harness.models import Action, ActionKind
from safe_harness.openai_compatible import OpenAICompatibleLLM
from safe_harness.tools import ToolDispatcher
from safe_harness.web_runtime import LocalRuntimeFactory


def test_safe_config_never_returns_credentials_or_absolute_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_process_llm_settings(monkeypatch)
    env_file = tmp_path / ".env.local"
    env_file.write_text(
        "OPENAI_API_KEY=sk-not-a-real-secret-123456789\n"
        "OPENAI_BASE_URL=https://example.invalid\n"
        "LLM_MODEL=fake-model\n",
        encoding="utf-8",
    )
    factory = LocalRuntimeFactory(tmp_path, Path("config/policy.json"), env_file)

    config = factory.safe_config()

    assert config == {
        "workspace_label": tmp_path.name,
        "real_llm_configured": True,
        "max_steps_min": 1,
        "max_steps_max": 50,
    }
    assert "sk-" not in str(config)
    assert str(tmp_path.resolve()) not in str(config)


def test_safe_config_reports_missing_llm_configuration_without_raising(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_process_llm_settings(monkeypatch)
    factory = LocalRuntimeFactory(tmp_path, Path("config/policy.json"), tmp_path / "missing.env")

    config = factory.safe_config()

    assert config == {
        "workspace_label": tmp_path.name,
        "real_llm_configured": False,
        "max_steps_min": 1,
        "max_steps_max": 50,
    }


def test_real_llm_status_uses_the_safe_configuration_result(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_process_llm_settings(monkeypatch)
    factory = LocalRuntimeFactory(tmp_path, Path("config/policy.json"), tmp_path / "missing.env")

    assert factory.real_llm_configured() is False


def test_scripted_runtime_uses_a_temporary_workspace(tmp_path: Path) -> None:
    marker = tmp_path / "must-not-change.txt"
    marker.write_text("original", encoding="utf-8")
    factory = LocalRuntimeFactory(tmp_path, Path("config/policy.json"), tmp_path / "missing.env")

    runtime = factory.create_scripted("test-repair", lambda event: None, lambda: False)
    try:
        assert runtime.workspace_label == "temporary demo"
        assert runtime.harness.run(runtime.task).status.value == "completed"
        assert marker.read_text(encoding="utf-8") == "original"
    finally:
        runtime.close()


def test_scripted_runtime_close_removes_its_temporary_workspace(tmp_path: Path) -> None:
    factory = LocalRuntimeFactory(tmp_path, Path("config/policy.json"), tmp_path / "missing.env")
    runtime = factory.create_scripted("test-repair", lambda event: None, lambda: False)
    fixture_workspace = runtime.harness.guardrail.workspace

    assert fixture_workspace.exists()
    runtime.close()

    assert not fixture_workspace.exists()


def test_real_runtime_wires_workspace_components_and_copied_observers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy_path, env_file = _write_runtime_config(tmp_path, monkeypatch)
    observed: list[dict[str, object]] = []

    def observe(event: dict[str, object]) -> None:
        observed.append(event)
        event["status"] = "mutated"

    should_cancel = lambda: False
    factory = LocalRuntimeFactory(tmp_path / ".", policy_path, env_file)
    runtime = factory.create_real("repair safely", 7, observe, should_cancel)

    assert runtime.task == "repair safely"
    assert runtime.workspace_label == tmp_path.name
    assert isinstance(runtime.harness.llm, OpenAICompatibleLLM)
    assert runtime.harness.max_steps == 7
    assert isinstance(runtime.harness.guardrail, Guardrail)
    assert runtime.harness.guardrail.workspace == tmp_path.resolve()
    assert isinstance(runtime.harness.tools, ToolDispatcher)
    assert runtime.harness.tools.workspace == tmp_path.resolve()
    assert isinstance(runtime.harness.memory, MemoryStore)
    assert runtime.harness.memory.workspace == tmp_path.resolve()
    assert runtime.harness.should_cancel is should_cancel
    assert runtime.harness.observer is not None

    source_event = {
        "trace_id": "trace-1",
        "event": "finished",
        "status": "completed",
    }
    runtime.harness.observer(source_event)
    audit_record = json.loads(
        (tmp_path / ".safe-harness" / "audit.jsonl").read_text(encoding="utf-8")
    )

    assert observed == [{"trace_id": "trace-1", "event": "finished", "status": "mutated"}]
    assert source_event["status"] == "completed"
    assert audit_record["status"] == "completed"
    runtime.close()
    assert tmp_path.exists()


@pytest.mark.parametrize("max_steps", [0, 51])
def test_real_runtime_rejects_steps_outside_web_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    max_steps: int,
) -> None:
    policy_path, env_file = _write_runtime_config(tmp_path, monkeypatch)
    factory = LocalRuntimeFactory(tmp_path, policy_path, env_file)

    with pytest.raises(ValueError, match="^max_steps must be between 1 and 50$"):
        factory.create_real("task", max_steps, lambda event: None, lambda: False)


def test_real_runtime_preserves_observer_failure_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy_path, env_file = _write_runtime_config(tmp_path, monkeypatch)

    def failing_observer(event: dict[str, object]) -> None:
        raise RuntimeError("session observer failed")

    factory = LocalRuntimeFactory(tmp_path, policy_path, env_file)
    runtime = factory.create_real("finish safely", 3, failing_observer, lambda: False)
    runtime.harness.llm = ScriptedMockLLM([Action(ActionKind.FINISH)])

    state = runtime.harness.run(runtime.task)
    audit_records = [
        json.loads(line)
        for line in (tmp_path / ".safe-harness" / "audit.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]

    assert state.status.value == "completed"
    assert [event["event"] for event in state.history].count("observer_error") == 5
    assert [record["event"] for record in audit_records] == [
        "run_started",
        "memory_loaded",
        "decision",
        "finished",
        "memory_saved",
    ]


def _write_runtime_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Path, Path]:
    _clear_process_llm_settings(monkeypatch)
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(
        json.dumps({
            "version": 1,
            "max_steps": 8,
            "writable_dirs": ["src", "tests"],
            "command_allowlist": ["python -m pytest"],
            "secret_file_names": [".env", ".env.local"],
            "deny_command_rules": [{
                "pattern": r"\brm\s+-rf\b",
                "reason": "destructive command",
            }],
        }),
        encoding="utf-8",
    )
    env_file = tmp_path / ".env.test"
    env_file.write_text(
        "OPENAI_API_KEY=not-a-real-key\n"
        "OPENAI_BASE_URL=https://example.invalid\n"
        "LLM_MODEL=fake-model\n",
        encoding="utf-8",
    )
    return policy_path, env_file


def _clear_process_llm_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
