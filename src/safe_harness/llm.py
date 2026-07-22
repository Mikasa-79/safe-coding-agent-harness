from __future__ import annotations

from typing import Protocol

from .models import Action


class LLMClient(Protocol):
    def decide(self, context: dict) -> Action:
        """Return exactly one structured action for the current turn."""


class ScriptedMockLLM:
    """Offline LLM replacement used by deterministic tests and demos."""

    def __init__(self, actions: list[Action]) -> None:
        self._actions = iter(actions)
        self.contexts: list[dict] = []

    def decide(self, context: dict) -> Action:
        self.contexts.append(context)
        return next(self._actions)
