from safe_harness.openai_compatible import OpenAICompatibleSettings, load_settings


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
