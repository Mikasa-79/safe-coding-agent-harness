import subprocess
import sys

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
