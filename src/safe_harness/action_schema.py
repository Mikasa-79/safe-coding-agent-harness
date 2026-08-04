"""Single source of truth for model-visible action schemas."""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from .models import ActionKind


@dataclass(frozen=True)
class ArgumentSpec:
    """Validation and prompt metadata for one action argument."""

    value_type: type
    required: bool = True
    allow_empty: bool = False
    example: Any = ""


@dataclass(frozen=True)
class ActionSpec:
    """The complete contract for one action kind."""

    description: str
    arguments: dict[str, ArgumentSpec]


ACTION_SCHEMAS: dict[ActionKind, ActionSpec] = {
    ActionKind.LIST_FILES: ActionSpec(
        "List a workspace directory without using a shell command.",
        {"path": ArgumentSpec(str, example="relative/directory")},
    ),
    ActionKind.READ_FILE: ActionSpec(
        "Read a UTF-8 text file in the workspace.",
        {"path": ArgumentSpec(str, example="relative/path")},
    ),
    ActionKind.WRITE_FILE: ActionSpec(
        "Write UTF-8 text to an allowed workspace path.",
        {
            "path": ArgumentSpec(str, example="relative/path"),
            "content": ArgumentSpec(str, allow_empty=True, example="text"),
        },
    ),
    ActionKind.RUN_TESTS: ActionSpec("Run the configured pytest suite.", {}),
    ActionKind.RUN_COMMAND: ActionSpec(
        "Run one command subject to governance.",
        {"command": ArgumentSpec(str, example="command")},
    ),
    ActionKind.FINISH: ActionSpec("Finish the task.", {}),
}


def action_examples() -> list[dict[str, Any]]:
    """Return deterministic JSON examples generated from the schema."""
    return [
        {
            "kind": kind.value,
            "arguments": {name: rule.example for name, rule in spec.arguments.items()},
        }
        for kind, spec in ACTION_SCHEMAS.items()
    ]


def render_action_instructions() -> str:
    """Render the model contract from the same schema used by the parser."""
    lines = [
        "You are the decision component of a Coding Agent Harness.",
        "Return exactly one JSON object, without Markdown or explanatory text.",
        "The object must have exactly a string `kind` and object `arguments`.",
        "Allowed actions:",
    ]
    for example in action_examples():
        kind = ActionKind(example["kind"])
        encoded = json.dumps(example, ensure_ascii=False)
        lines.append(f"- {encoded}: {ACTION_SCHEMAS[kind].description}")
    lines.extend(
        [
            "Use list_files, not shell commands such as ls or dir, to inspect directories.",
            "Do not add argument keys that are not shown for the chosen action.",
            "Never suggest actions outside this JSON schema.",
        ]
    )
    return "\n".join(lines)
