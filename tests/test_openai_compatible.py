import subprocess
import sys
from pathlib import Path

from safe_harness import __version__
from safe_harness.action_schema import ACTION_SCHEMAS, action_examples
from safe_harness.openai_compatible import OpenAICompatibleSettings, SYSTEM_INSTRUCTIONS, load_settings


def test_openai_compatible_endpoint_normalizes_v1() -> None:
    settings = OpenAICompatibleSettings(api_key="not-a-real-key", base_url="https://example.test", model="example-model")
    assert settings.chat_completions_url == "https://example.test/v1/chat/completions"

    with_v1 = OpenAICompatibleSettings(api_key="not-a-real-key", base_url="https://example.test/v1/", model="example-model")
    assert with_v1.chat_completions_url == "https://example.test/v1/chat/completions"


def test_settings_can_be_loaded_without_reading_a_real_env_file(tmp_path) -> None:
    settings = load_settings(
        env={
            "OPENAI_API_KEY": "not-a-real-key",
            "OPENAI_BASE_URL": "https://example.test",
            "LLM_MODEL": "example-model",
        },
        env_file=tmp_path / "missing.env",
    )

    assert settings.model == "example-model"


def test_settings_fall_back_to_secure_credential_loader(tmp_path) -> None:
    settings = load_settings(
        env={
            "OPENAI_BASE_URL": "https://example.test",
            "LLM_MODEL": "example-model",
        },
        env_file=tmp_path / "missing.env",
        credential_loader=lambda: "stored-test-key",
    )

    assert settings.api_key == "stored-test-key"


def test_explicit_api_key_takes_precedence_over_secure_store(tmp_path) -> None:
    calls = 0

    def load_credential() -> str:
        nonlocal calls
        calls += 1
        return "stored-test-key"

    settings = load_settings(
        env={
            "OPENAI_API_KEY": "environment-test-key",
            "OPENAI_BASE_URL": "https://example.test",
            "LLM_MODEL": "example-model",
        },
        env_file=tmp_path / "missing.env",
        credential_loader=load_credential,
    )

    assert settings.api_key == "environment-test-key"
    assert calls == 0


def test_default_local_config_uses_secure_store_when_key_is_blank(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    Path(".env.local").write_text(
        "OPENAI_API_KEY=\n"
        "OPENAI_BASE_URL=https://example.test\n"
        "LLM_MODEL=example-model\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "safe_harness.openai_compatible.read_default_api_key",
        lambda: "stored-test-key",
    )

    settings = load_settings()

    assert settings.api_key == "stored-test-key"


def test_system_prompt_is_generated_from_every_action_schema() -> None:
    examples = action_examples()

    assert len(examples) == len(ACTION_SCHEMAS)
    for example in examples:
        assert f'"kind": "{example["kind"]}"' in SYSTEM_INSTRUCTIONS
    assert "Do not add argument keys" in SYSTEM_INSTRUCTIONS


def test_cli_reports_package_version_without_configuration() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "safe_harness.cli", "--version"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0
    assert completed.stdout.strip().endswith(__version__)
