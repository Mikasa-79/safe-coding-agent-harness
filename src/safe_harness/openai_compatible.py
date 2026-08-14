"""A minimal OpenAI-compatible, single-turn LLM adapter using stdlib HTTP."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from collections.abc import Callable
from typing import Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .action_parser import parse_action
from .action_schema import render_action_instructions
from .credentials import CredentialStoreError, read_default_api_key
from .models import Action


class LLMRequestError(RuntimeError):
    """A safe error for a failed remote model request; never includes the API key."""


@dataclass(frozen=True)
class OpenAICompatibleSettings:
    api_key: str
    base_url: str
    model: str

    @property
    def chat_completions_url(self) -> str:
        base = self.base_url.rstrip("/")
        if not base.endswith("/v1"):
            base = f"{base}/v1"
        return f"{base}/chat/completions"


def load_settings(
    env: Mapping[str, str] | None = None,
    env_file: Path = Path(".env.local"),
    credential_loader: Callable[[], str | None] | None = None,
) -> OpenAICompatibleSettings:
    """Load configuration without printing secret values.

    Process environment variables override the local file, which lets CI or a
    deployment inject the same configuration without committing a secret.
    """
    values = _read_env_file(env_file)
    values.update(dict(env or os.environ))
    api_key = values.get("OPENAI_API_KEY", "").strip()
    base_url = values.get("OPENAI_BASE_URL", "").strip()
    model = values.get("LLM_MODEL", "").strip()
    loader = credential_loader
    if loader is None and env is None and env_file == Path(".env.local"):
        loader = read_default_api_key
    if not api_key and loader is not None:
        try:
            api_key = (loader() or "").strip()
        except CredentialStoreError as exc:
            raise LLMRequestError("secure credential store could not be read") from exc
    if not api_key:
        raise LLMRequestError(
            "API key is not configured; run safe-harness-credentials set"
        )
    if not base_url:
        raise LLMRequestError("OPENAI_BASE_URL is not configured")
    if not model:
        raise LLMRequestError("LLM_MODEL is not configured")
    return OpenAICompatibleSettings(api_key=api_key, base_url=base_url, model=model)


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


class OpenAICompatibleLLM:
    """Turns an OpenAI-compatible chat completion into one safe Action."""

    def __init__(self, settings: OpenAICompatibleSettings, timeout_seconds: int = 30) -> None:
        self.settings = settings
        self.timeout_seconds = timeout_seconds

    def decide(self, context: dict) -> Action:
        payload = {
            "model": self.settings.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
        }
        request = Request(
            self.settings.chat_completions_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.settings.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise LLMRequestError(f"model request failed with HTTP status {exc.code}") from exc
        except URLError as exc:
            raise LLMRequestError("model request could not reach the configured endpoint") from exc
        except TimeoutError as exc:
            raise LLMRequestError("model request timed out") from exc

        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMRequestError("model response did not contain choices[0].message.content") from exc
        if not isinstance(content, str):
            raise LLMRequestError("model response content was not text")
        return parse_action(content)


SYSTEM_INSTRUCTIONS = render_action_instructions()
