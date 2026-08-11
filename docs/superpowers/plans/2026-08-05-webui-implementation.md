# Safe Coding Agent Harness WebUI Implementation Plan

> **Historical-plan status (2026-08-11):** This is an immutable approved-plan snapshot. Its checkbox syntax records approved requirements and expected steps, not live execution state; do not mechanically check boxes or rewrite reviewed deviations. Authoritative execution, commit, and review state lives in `docs/PLAN.md`, `docs/PROJECT_STATUS.md`, and the ignored SDD ledger.
>
> **For agentic workers (historical instruction):** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for the original plan.

**Goal:** Build a public deterministic GitHub Pages demo and a local live WebUI that visualizes and safely controls the existing Safe Coding Agent Harness.

**Architecture:** One source of native HTML/CSS/JavaScript assets runs in two modes. GitHub Pages loads generated deterministic scenario JSON without a backend; a loopback-only Python standard-library server injects an in-memory capability token and exposes a thin versioned API that calls the existing AgentHarness directly.

**Tech Stack:** Python 3.11+, Python standard library HTTP server, pytest, HTML5, CSS, browser JavaScript, Open Design 0.17.0, GitHub Pages, GitHub Actions, GitLab CI.

**Scope:** This plan implements only the approved WebUI sub-project. Operating-system credential storage, package-index publication, and the student-owned final reflection require separate brainstorming/specification work after WebUI delivery; this plan must not silently implement them.

## Global Constraints

- No Web implementation starts until Task 1 design evidence and the different-agent cold-start gate are complete.
- Use superpowers:using-git-worktrees before implementation; do not implement directly in the current main checkout.
- Use a fresh bounded subagent per implementation task and apply spec-compliance review before code-quality review.
- Every behavior change follows Red -> Green -> Refactor; record the failing and passing commands in docs/AGENT_LOG.md.
- Preserve Python >= 3.11 and the default zero-third-party-runtime-dependency property.
- Do not introduce Node.js, npm, React, Vue, a frontend build system, WebSocket, or permissive CORS.
- Public DEMO MODE never calls an LLM, executes a tool, reads a user file, or receives an API Key.
- Local mode binds only to 127.0.0.1, fixes the workspace at startup, and permits only one active session.
- Never return API Keys, authorization headers, raw RunState dictionaries, .env.local contents, or absolute workspace paths to the browser.
- Scripted Mock runs only in a generated temporary fixture workspace; Real LLM uses the startup workspace.
- Cancellation is cooperative at Harness step boundaries and does not kill an in-flight LLM request or tool process.
- Reuse one packaged Web asset source for local serving and GitHub Pages.
- Do not rewrite historical process claims. Append truthful evidence from this stage.
- Do not modify REFLECTION.md content on the student's behalf.

> **2026-08-07 gate amendment:** The user explicitly waived the different-agent cold-start after Claude Code 2.1.92 could not authenticate. This overrides only the first constraint's cold-start blocking effect after the waiver documentation is committed. The gate remains unsatisfied and must be disclosed as a course-process gap; it must never be reported as passed.

## File Structure

### New production files

- src/safe_harness/web_events.py — project internal Harness events into bounded, redacted browser JSON.
- src/safe_harness/demo_scenarios.py — construct deterministic Mock Harness runtimes and public scenario payloads.
- src/safe_harness/web_runtime.py — define runtime handles/factory protocol and build real or scripted Harness instances.
- src/safe_harness/web_sessions.py — own session state, background execution, approvals, cancellation, retention, and event cursors.
- src/safe_harness/web_api.py — route typed local requests, validate the capability token, and return safe JSON/static responses.
- src/safe_harness/web_server.py — adapt ThreadingHTTPServer to WebApplication and expose the safe-harness-web CLI.
- src/safe_harness/web_assets/index.html — shared single-page semantic markup and empty token bootstrap slot.
- src/safe_harness/web_assets/styles.css — DESIGN.md-derived responsive visual system.
- src/safe_harness/web_assets/app.js — DEMO playback and LOCAL API state controller.
- src/safe_harness/web_assets/scenarios.json — generated, committed deterministic public catalog.
- demos/build_web_scenarios.py — regenerate scenarios.json from real Mock Harness runs.
- .github/workflows/pages.yml — test and deploy static assets to GitHub Pages.
- .gitlab-ci.yml — course-required unit-test job.

### New tests

- tests/test_web_cancellation.py — core cancellation state and events.
- tests/test_web_events.py — projection, redaction, truncation, and approval projection.
- tests/test_web_scenarios.py — five scenario semantics and deterministic catalog generation.
- tests/test_web_sessions.py — one-active-session state machine, events, approvals, cancellation, and failures.
- tests/test_web_runtime.py — real/scripted runtime construction and workspace isolation.
- tests/test_web_api.py — token, Host, JSON, routes, static injection, and safe errors.
- tests/test_web_server.py — loopback socket smoke test and CLI argument contract.
- tests/test_web_assets.py — static asset structure, relative references, accessibility hooks, and catalog linkage.
- tests/test_web_integration.py — end-to-end local Scripted Mock session through the API layer.

### Modified files

- src/safe_harness/models.py — add cancelled RunStatus.
- src/safe_harness/agent.py — add cooperative cancellation callback and explicit cancel method.
- demos/mechanism_demo.py — reuse packaged scenario primitives where doing so removes duplication without changing output.
- src/safe_harness/__init__.py — bump package version to 0.3.0.
- pyproject.toml — package Web assets and add safe-harness-web entry point.
- README.md — public/local WebUI, install, security boundary, and exact commands.
- docs/PLAN.md — make this detailed plan the active execution plan while preserving the historical baseline summary.
- docs/SPEC_PROCESS.md — record cold-start questions and specification revisions.
- docs/AGENT_LOG.md — record skills, subagents, Red/Green evidence, reviews, commits, and human changes.
- docs/COLD_START_VALIDATION.md — distinguish the 0.2.0 install cold start from the new different-agent spec cold start.
- docs/DELIVERABLES.md — add design evidence, WebUI URL, distribution, and CI artifacts.
- docs/PROJECT_STATUS.md — update after every completed task.

## Dependency Graph

~~~text
Task 1 Open Design evidence
       |
       v
Different-agent spec cold start and revision gate
       |
       +-------------------+
       v                   v
Task 2 Cancellation    Task 3 Event projection
       |                   |
       +---------+---------+
                 v
         Task 4 Demo scenarios
                 |
                 v
         Task 5 Session manager
                 |
                 v
         Task 6 Runtime factory
                 |
                 v
         Task 7 HTTP API/server
                 |
        +--------+---------+
        v                  v
 Task 8 Frontend     Task 9 Packaging/CI
        +--------+---------+
                 v
      Task 10 Integration verification
                 |
                 v
      Task 11 Documentation and PR handoff
~~~

Tasks 2 and 3 are logically independent and may run in separate worktrees. Task 9 may begin after Task 7, but its final asset checks wait for Task 8.

## Per-Task Completion Gate

Every implementation task ends with the same gate:

1. Implementation subagent reports the exact RED and GREEN commands, changed files, and commit hash.
2. Main agent inspects the diff and reruns the focused test plus the full test suite.
3. Fresh spec reviewer receives the task text, relevant SPEC sections, and diff; Critical/Important gaps are fixed.
4. Fresh quality reviewer receives the accepted spec result and diff; security, maintainability, and test-quality findings are fixed.
5. Main agent reruns verification, records reviewer findings and human changes in docs/AGENT_LOG.md, and updates docs/PROJECT_STATUS.md plus this plan's task checkbox/commit hash.

---

### Task 1: Generate and approve the Open Design visual contract

**Files:**
- Create: docs/design/DESIGN.md
- Create: docs/design/webui-prototype.html
- Create: docs/design/webui-overview.png
- Create: docs/design/OPEN_DESIGN_PROCESS.md
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: docs/superpowers/specs/2026-08-05-webui-design.md sections 4–5 and 11.
- Produces: named color/spacing/type/component tokens in DESIGN.md and an approved static prototype that Task 8 must translate without adding a framework.

- [ ] **Step 1: Download the pinned official Windows installer and checksum**

Run in PowerShell outside the repository:

~~~powershell
$download = Join-Path $env:TEMP 'open-design-0.17.0'
New-Item -ItemType Directory -Force -Path $download | Out-Null
$base = 'https://github.com/nexu-io/open-design/releases/download/open-design-v0.17.0'
Invoke-WebRequest "$base/open-design-0.17.0-win-x64-setup.exe" -OutFile "$download/open-design-0.17.0-win-x64-setup.exe"
Invoke-WebRequest "$base/open-design-0.17.0-win-x64-setup.exe.sha256" -OutFile "$download/open-design-0.17.0-win-x64-setup.exe.sha256"
$expected = ((Get-Content "$download/open-design-0.17.0-win-x64-setup.exe.sha256" -Raw).Trim() -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash "$download/open-design-0.17.0-win-x64-setup.exe" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw 'Open Design installer checksum mismatch' }
~~~

Expected: no exception and actual equals expected. Official release: https://github.com/nexu-io/open-design/releases/tag/open-design-v0.17.0.

- [ ] **Step 2: Install and launch Open Design**

~~~powershell
Start-Process "$download/open-design-0.17.0-win-x64-setup.exe" -Wait
~~~

Open the installed app, select the local Codex runtime, and create a project named Safe Coding Agent Harness WebUI. Do not enter this project's LLM API Key into the design artifact or repository.

- [ ] **Step 3: Select the exact design inputs**

Choose prototype mode, the dashboard design template, and a restrained dark developer-tool design system. Apply the official design-brief skill to structure the brief, frontend-design to generate the artifact, and design-review for each critique pass. Require these semantic tokens in DESIGN.md: background, surface, border, text, muted, allow, ask, deny, demo-mode, live-mode, focus-ring; spacing scale 4/8/12/16/24/32; monospace code style; reduced-motion rule.

- [ ] **Step 4: Submit the approved design brief**

Use this exact brief:

~~~text
Design a single-page dashboard for Safe Coding Agent Harness. Use native HTML, CSS, and JavaScript only: no React, Vue, npm, external CDN, or build step. The visual center is a chronological execution timeline. Include a task/scenario panel, always-visible DEMO MODE or LOCAL LIVE MODE badge, structured LLM action cards, ALLOW/ASK/DENY governance cards, tool/test feedback, event details, an approval panel, audit export, empty/loading/error/cancelled states, and responsive stacking below 768px. Color must not be the only status signal. Include keyboard focus and prefers-reduced-motion behavior. Populate the prototype with safe fake events only; never include an API Key or real local path.
~~~

- [ ] **Step 5: Run three critique iterations**

Use these exact follow-ups, one per iteration:

~~~text
1. Make the execution timeline the strongest visual hierarchy and remove decorative elements that compete with it.
2. Make ALLOW, ASK, and DENY distinguishable by label, icon/shape, and color; make approval hard to trigger accidentally.
3. Audit 1280px, 768px, and 390px layouts, keyboard focus order, contrast, empty/error states, and reduced motion.
~~~

- [ ] **Step 6: Export and record evidence**

Export the final HTML to docs/design/webui-prototype.html, the design system to docs/design/DESIGN.md, and a 1280px screenshot to docs/design/webui-overview.png. In docs/design/OPEN_DESIGN_PROCESS.md record version 0.17.0, dashboard template, selected design system, design-brief/frontend-design/design-review skills, all four prompts above, accepted suggestions, rejected suggestions, and the user's manual changes.

- [ ] **Step 7: Verify the design artifact contract**

~~~powershell
Test-Path docs\design\DESIGN.md
Test-Path docs\design\webui-prototype.html
Test-Path docs\design\webui-overview.png
rg -n "allow|ask|deny|demo-mode|live-mode|focus-ring|prefers-reduced-motion" docs\design\DESIGN.md docs\design\webui-prototype.html
rg -n "React|Vue|https://|api[_-]?key|sk-[A-Za-z0-9]" docs\design
~~~

Expected: the first three commands return True; the required tokens are found; forbidden framework/CDN/credential scan has no findings except explanatory prose that is manually reviewed.

- [ ] **Step 8: Obtain human visual approval**

Show DESIGN.md, the prototype, and the 1280px screenshot to the user. Record the user's approval or requested changes in OPEN_DESIGN_PROCESS.md; do not commit an unapproved visual direction.

- [ ] **Step 9: Commit the approved design evidence**

~~~powershell
git add docs/design docs/AGENT_LOG.md docs/PROJECT_STATUS.md
git commit -m "design: define Open Design WebUI contract"
~~~

Record the commit hash in docs/PLAN.md before continuing.

### Pre-Implementation Gate: Different-agent cold start

After Task 1, use Claude, Gemini, Cursor Agent, or another agent type different from Codex in a new session and disposable worktree. Provide the repository plus only docs/SPEC.md, docs/PLAN.md, this detailed plan, and docs/design. Do not provide this conversation or verbal clarification.

Use this exact prompt:

~~~text
You are performing a cold-start specification test, not a normal coding assignment. Read only docs/SPEC.md, docs/PLAN.md, docs/superpowers/plans/2026-08-05-webui-implementation.md, and docs/design. Inspect repository code only as needed to attempt Task 2 and Task 3. Do not ask for prior chat history. Follow the written TDD steps exactly. If any interface, expected failure, security rule, or file boundary is ambiguous, stop at that point and ask a precise question instead of guessing. Report: the first ambiguous sentence, your attempted interpretation, every missing prerequisite, and the diff you produced before stopping.
~~~

Record the other agent type/version, questions, divergent interpretations, diff, and resulting SPEC/PLAN revisions in docs/SPEC_PROCESS.md. Keep its branch until the evidence is recorded; merge or discard its code only after human review. No formal implementation proceeds until the revised documents are recommitted and approved.

**2026-08-07 disposition:** Claude Code 2.1.92 was selected and an isolated `cold-start/claude-webui` worktree was created from `5120698`. A fresh environment passed 44 tests, but the Claude invocation stopped at `Not logged in` before reading the specification or producing a diff. The user first cancelled the attempt and then explicitly decided to skip this gate completely. The clean disposable worktree and branch were deleted. After the waiver documentation commit, Task 2 may start; no cold-start question, interpretation, diff, or PASS claim exists.

### Task 2: Add cooperative Harness cancellation

**Files:**
- Create: tests/test_web_cancellation.py
- Modify: src/safe_harness/models.py
- Modify: src/safe_harness/agent.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: AgentHarness constructor and RunState from the 0.2.0 baseline.
- Produces: RunStatus.CANCELLED; AgentHarness(..., should_cancel: Callable[[], bool] | None = None); AgentHarness.cancel(state: RunState) -> RunState; event type cancelled.

- [ ] **Step 1: Write the RED test for step-boundary cancellation**

Create tests/test_web_cancellation.py with:

~~~python
from pathlib import Path

from safe_harness.agent import AgentHarness
from safe_harness.governance import Guardrail
from safe_harness.llm import ScriptedMockLLM
from safe_harness.models import Action, ActionKind, RunStatus
from safe_harness.tools import ToolDispatcher


def test_cancellation_stops_before_the_next_llm_decision(tmp_path: Path) -> None:
    requested = False

    def observer(event: dict) -> None:
        nonlocal requested
        if event["event"] == "tool_result":
            requested = True

    llm = ScriptedMockLLM([
        Action(ActionKind.READ_FILE, {"path": "missing.txt"}),
        Action(ActionKind.FINISH),
    ])
    harness = AgentHarness(
        llm,
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
        observer=observer,
        should_cancel=lambda: requested,
    )

    state = harness.run("stop after the first tool")

    assert state.status == RunStatus.CANCELLED
    assert len(llm.contexts) == 1
    assert state.history[-1]["event"] == "cancelled"
~~~

- [ ] **Step 2: Run the focused test and capture RED**

~~~powershell
python -m pytest tests/test_web_cancellation.py::test_cancellation_stops_before_the_next_llm_decision -v
~~~

Expected: FAIL because AgentHarness does not accept should_cancel and RunStatus has no CANCELLED member.

- [ ] **Step 3: Add the status and cancellation callback**

In models.py add CANCELLED = "cancelled". In AgentHarness.__init__ add the optional callback and store it. At the top of each continue_run loop, before llm.decide, call a private helper that changes status and records a cancelled event when requested.

~~~python
def _cancel_if_requested(self, state: RunState) -> bool:
    if self.should_cancel is None or not self.should_cancel():
        return False
    state.status = RunStatus.CANCELLED
    self._record(state, {"event": "cancelled", "status": state.status.value, "step": state.step})
    self._persist_memory_if_terminal(state)
    return True
~~~

- [ ] **Step 4: Run the focused test and capture GREEN**

~~~powershell
python -m pytest tests/test_web_cancellation.py::test_cancellation_stops_before_the_next_llm_decision -v
~~~

Expected: PASS.

- [ ] **Step 5: Write the RED test for cancelling an approval pause**

~~~python
def test_cancel_clears_a_pending_approval(tmp_path: Path) -> None:
    harness = AgentHarness(
        ScriptedMockLLM([Action(ActionKind.RUN_COMMAND, {"command": "python --version"})]),
        Guardrail(tmp_path),
        ToolDispatcher(tmp_path),
    )
    pending = harness.run("inspect Python")

    cancelled = harness.cancel(pending)

    assert cancelled.status == RunStatus.CANCELLED
    assert cancelled.pending_action is None
    assert cancelled.history[-1]["event"] == "cancelled"
~~~

- [ ] **Step 6a: Run the approval-cancel test and capture RED**

Run the focused test. Expected: FAIL with AttributeError for AgentHarness.cancel.

- [ ] **Step 6b: Implement explicit cancellation**

Implement cancel so only running or awaiting_approval states can change; clear pending_action; record once; persist terminal memory. Calling it for an already terminal state raises ValueError("run is already terminal").

- [ ] **Step 6c: Rerun the approval-cancel test and capture GREEN**

Run the same focused test. Expected: PASS.

- [ ] **Step 7: Run focused and full regression tests**

~~~powershell
python -m pytest tests/test_web_cancellation.py tests/test_harness.py -q
python -m pytest -q
~~~

Expected: all tests pass and the prior 44-test baseline is not reduced.

- [ ] **Step 8: Commit the cancellation task**

~~~powershell
git add src/safe_harness/models.py src/safe_harness/agent.py tests/test_web_cancellation.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add cooperative harness cancellation"
~~~

### Task 3: Project internal events into safe Web JSON

**Files:**
- Create: src/safe_harness/web_events.py
- Create: tests/test_web_events.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: Mapping events emitted by AgentHarness observer; Action; redact_sensitive_text.
- Produces: project_event(event: Mapping[str, Any]) -> dict[str, Any]; project_pending_action(action: Action, trace_id: str, step: int, approval_id: str) -> dict[str, Any].

- [ ] **Step 1: Write the RED projection test**

~~~python
from safe_harness.web_events import project_event


def test_project_event_redacts_bounds_and_drops_raw_content() -> None:
    secret = "sk-not-a-real-secret-123456789"
    projected = project_event({
        "trace_id": "trace-1",
        "event": "tool_result",
        "step": 2,
        "action": "run_tests",
        "ok": False,
        "summary": f"token={secret}",
        "data": {
            "exit_code": 1,
            "stdout": "x" * 9000 + secret,
            "stderr": "failure",
            "content": "private file body",
            "authorization": f"Bearer {secret}",
        },
    })

    serialized = str(projected)
    assert secret not in serialized
    assert "[REDACTED]" in serialized
    assert projected["data"]["exit_code"] == 1
    assert len(projected["data"]["stdout"]) == 8000
    assert "content" not in projected["data"]
    assert "authorization" not in projected["data"]
~~~

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_web_events.py::test_project_event_redacts_bounds_and_drops_raw_content -v
~~~

Expected: import failure because web_events.py does not exist.

- [ ] **Step 3: Implement the minimal event projector**

Define MAX_WEB_TEXT_CHARS = 8000, a top-level field allowlist, and a tool data allowlist containing exit_code, error_type, stdout, stderr, stdout_truncated, stderr_truncated, path, entries, and truncated. Every output string passes through redact_sensitive_text and slicing. Never copy content, authorization, headers, request, or arbitrary nested keys.

~~~python
def _safe_text(value: str) -> str:
    return redact_sensitive_text(value)[:MAX_WEB_TEXT_CHARS]


def project_event(event: Mapping[str, Any]) -> dict[str, Any]:
    projected: dict[str, Any] = {}
    # Copy only explicitly typed allowlisted fields; project data separately.
    return projected
~~~

- [ ] **Step 4a: Rerun the projection test and capture GREEN**

Rerun the focused test. Expected: PASS.

- [ ] **Step 4b: Write additional RED type-boundary tests**

Add tests proving bool is not accepted as int, list_files entries keep only name/type, and an unknown event remains serializable without copying unknown fields.

- [ ] **Step 4c: Implement the additional type boundaries and capture GREEN**

Change only the projector allowlist/type checks required by Step 4b, then run tests/test_web_events.py and expect PASS.

- [ ] **Step 5: Add the pending approval projection test**

~~~python
from safe_harness.models import Action, ActionKind
from safe_harness.web_events import project_pending_action


def test_pending_action_uses_one_time_id_without_write_content() -> None:
    event = project_pending_action(
        Action(ActionKind.WRITE_FILE, {"path": "src/app.py", "content": "private body"}),
        trace_id="trace-1",
        step=3,
        approval_id="approval-1",
    )

    assert event == {
        "trace_id": "trace-1",
        "event": "approval_required",
        "step": 3,
        "action": "write_file",
        "target": "src/app.py",
        "approval_id": "approval-1",
    }
~~~

- [ ] **Step 6a: Run the pending-action test and capture RED**

Run the focused pending-action test. Expected: FAIL because project_pending_action is absent.

- [ ] **Step 6b: Implement the action-specific safe target**

Use path for list/read/write, command for run_command, and no target for other kinds. Never include write content.

- [ ] **Step 6c: Rerun Web event tests and capture GREEN**

Run all tests in tests/test_web_events.py. Expected: PASS.

- [ ] **Step 7a: Run full event-projector verification**

~~~powershell
python -m pytest tests/test_web_events.py -q
python -m pytest -q
~~~

- [ ] **Step 7b: Commit the event-projector task**

~~~powershell
git add src/safe_harness/web_events.py tests/test_web_events.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add safe Web event projection"
~~~

### Task 4: Build deterministic scenario runtimes and public catalog

**Files:**
- Create: src/safe_harness/demo_scenarios.py
- Create: demos/build_web_scenarios.py
- Create: src/safe_harness/web_assets/scenarios.json
- Create: tests/test_web_scenarios.py
- Modify: demos/mechanism_demo.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: AgentHarness cancellation interface, project_event, ScriptedMockLLM, Guardrail, ToolDispatcher, MemoryStore.
- Produces: SCENARIO_IDS; DemoRuntime; create_demo_runtime(scenario_id, observer, should_cancel) -> DemoRuntime; build_demo_catalog() -> dict[str, Any].

- [ ] **Step 1: Write the RED catalog shape test**

~~~python
from safe_harness.demo_scenarios import SCENARIO_IDS, build_demo_catalog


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
~~~

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_web_scenarios.py::test_catalog_contains_all_five_terminal_scenarios -v
~~~

Expected: import failure because demo_scenarios.py does not exist.

- [ ] **Step 3: Implement DemoRuntime and fixture creation**

~~~python
@dataclass
class DemoRuntime:
    task: str
    harness: AgentHarness
    workspace_label: str
    _temporary_directory: TemporaryDirectory[str]

    def close(self) -> None:
        self._temporary_directory.cleanup()
~~~

create_demo_runtime must create a fresh temporary directory. test-repair writes the broken calculator fixture and uses run_tests/read/write/run_tests/finish. policy-denial requests rm -rf important.txt. human-approval requests python --version then finish. cross-session-memory first writes a completed seed run to MemoryStore and then returns a second Harness. max-steps uses repeated safe reads with max_steps=2.

- [ ] **Step 4a: Run the catalog shape test and capture GREEN**

Run the focused shape test after Step 3. Expected: PASS.

- [ ] **Step 4b: Write scenario behavioral tests**

Add one test per scenario asserting failed->passed, no tool_result after DENY, ASK before decision, memory_loaded count > 0, and final MAX_STEPS. Run them once and record failures for unimplemented behavior.

- [ ] **Step 4c: Implement the missing scenario behavior and capture GREEN**

Implement only the behavior identified by Step 4b, rerun tests/test_web_scenarios.py, and expect PASS.

- [ ] **Step 5: Add RED determinism and secret tests**

~~~python
def test_public_catalog_is_repeatable_and_contains_no_local_secrets() -> None:
    first = build_demo_catalog()
    second = build_demo_catalog()

    assert first == second
    text = json.dumps(first, ensure_ascii=False)
    assert "sk-" not in text
    assert ".env.local" not in text
    assert str(Path.cwd().resolve()) not in text
~~~

- [ ] **Step 6: Normalize demo-only identifiers and approval branches**

Replace random runtime trace IDs in public payloads with demo-<scenario-id>. For human-approval, generate separate approve and reject event arrays from fresh runtimes. Remove stdout/stderr and timing text from public payloads while retaining ok, summary, and exit_code; local live events keep their bounded output. Do not add timestamps. Sort JSON keys and preserve a fixed scenario order.

- [ ] **Step 7: Add the generator and committed-file equality test**

demos/build_web_scenarios.py accepts --output Path and writes json.dumps(build_demo_catalog(), ensure_ascii=False, indent=2, sort_keys=True) plus one newline.

~~~python
def test_committed_catalog_matches_generated() -> None:
    path = resources.files("safe_harness").joinpath("web_assets/scenarios.json")
    committed = json.loads(path.read_text(encoding="utf-8"))
    assert committed == build_demo_catalog()
~~~

Run the generator once to create scenarios.json, then rerun the test and expect PASS.

- [ ] **Step 8: Reuse stable fixture helpers in mechanism_demo.py**

Import shared broken/fixed/test source constants or fixture creation from demo_scenarios.py. Keep the mechanism demo's printed lines and assertions unchanged. Do not make the CLI demo depend on static JSON.

- [ ] **Step 9a: Run scenario verification**

~~~powershell
python -m pytest tests/test_web_scenarios.py tests/test_mechanism_demo.py -q
python demos\mechanism_demo.py
python -m pytest -q
~~~

- [ ] **Step 9b: Commit the scenario task**

~~~powershell
git add src/safe_harness/demo_scenarios.py src/safe_harness/web_assets/scenarios.json demos/build_web_scenarios.py demos/mechanism_demo.py tests/test_web_scenarios.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add deterministic Web demo scenarios"
~~~

### Task 5: Implement the thread-safe Web session state machine

**Files:**
- Create: src/safe_harness/web_runtime.py
- Create: src/safe_harness/web_sessions.py
- Create: tests/test_web_sessions.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: AgentHarness.run, continue_run, resolve_approval, cancel; project_event; project_pending_action.
- Produces: RuntimeHandle; RuntimeFactory protocol; SessionManager.create_real/create_scripted/get/events/resolve_approval/cancel/wait; SessionView; typed session exceptions.

- [ ] **Step 1a: Define the runtime boundary**

Create RuntimeHandle and RuntimeFactory in web_runtime.py:

~~~python
@dataclass
class RuntimeHandle:
    task: str
    harness: AgentHarness
    workspace_label: str
    close: Callable[[], None]


class RuntimeFactory(Protocol):
    def create_real(
        self,
        task: str,
        max_steps: int,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle: ...

    def create_scripted(
        self,
        scenario_id: str,
        observer: Callable[[dict[str, Any]], None],
        should_cancel: Callable[[], bool],
    ) -> RuntimeHandle: ...
~~~

- [ ] **Step 1b: Write the RED happy-path test**

In tests/test_web_sessions.py create a FakeRuntimeFactory backed by ScriptedMockLLM([Action(ActionKind.FINISH)]), then write:

~~~python
def test_scripted_session_finishes_and_exposes_cursor_events(factory) -> None:
    manager = SessionManager(factory)
    created = manager.create_scripted("test-repair")
    final = manager.wait(created.session_id, timeout_seconds=2)

    assert final.status == "completed"
    events = manager.events(created.session_id, after_sequence=0)
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert events[-1]["event"] == "finished"
~~~

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_web_sessions.py::test_scripted_session_finishes_and_exposes_cursor_events -v
~~~

Expected: import failure for web_sessions.py.

- [ ] **Step 3: Implement minimal records, background run, and cursor reads**

Use secrets.token_urlsafe(18) for session IDs, threading.RLock for shared fields, threading.Event for cancellation, and a daemon Thread per active execution. Store projected events as {"sequence": n, ...event}. SessionView is a frozen dataclass containing session_id, trace_id, status, step, workspace_label, pending_approval, created_at, updated_at.

wait(session_id, timeout_seconds) joins only the current worker thread and raises TimeoutError when still alive. Keep at most 20 terminal records, removing oldest terminal sessions before a new session; never evict the active one.

- [ ] **Step 4a: Run the happy-path test and capture GREEN**

Run the focused happy-path test after Step 3. Expected: PASS.

- [ ] **Step 4b: Write the one-active-session RED test**

Use a BlockingLLM whose decide waits on a threading.Event. Start one real session and assert a second create call raises SessionConflict("another session is active"). Release the first LLM in a finally block so the test cannot hang. Run once and expect FAIL until the atomic conflict rule exists.

- [ ] **Step 5: Implement the conflict and retention rules**

Treat running and awaiting_approval as active. Perform the check and record insertion under the same lock. Rerun the focused tests and expect PASS.

- [ ] **Step 6: Add the RED approval-ID tests**

Create a Fake runtime with run_command("python --version") then finish. Assert the manager emits approval_required with a non-empty approval_id; a wrong ID raises SessionConflict; the correct ID continues; reusing it raises SessionConflict and does not add a second tool_result.

- [ ] **Step 7: Implement approval continuation**

When a worker returns awaiting_approval, create secrets.token_urlsafe(18) approval_id and append project_pending_action. resolve_approval compares the submitted ID under lock, invalidates it before calling Harness, records the result, and launches a new continuation thread only when state returns running.

- [ ] **Step 8: Add RED cancellation and worker-failure tests**

Assert cancel sets the Event for a running session; awaiting approval cancels immediately through AgentHarness.cancel; a Fake LLM RuntimeError becomes a safe ERROR event and status failed; the exception text is redacted and no traceback field exists.

- [ ] **Step 9: Implement cancellation/failure mapping and cleanup**

The worker catches Exception at the Web boundary, records only exception class plus a fixed safe message, and changes the Web session status to failed. It always calls RuntimeHandle.close after a terminal state. It must not close an awaiting-approval runtime.

- [ ] **Step 10a: Verify the session manager**

~~~powershell
python -m pytest tests/test_web_sessions.py -q
python -m pytest -q
~~~

- [ ] **Step 10b: Commit the session-manager task**

~~~powershell
git add src/safe_harness/web_runtime.py src/safe_harness/web_sessions.py tests/test_web_sessions.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add Web session state machine"
~~~

### Task 6: Build real and scripted local runtime factories

**Files:**
- Modify: src/safe_harness/web_runtime.py
- Create: tests/test_web_runtime.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: RuntimeFactory protocol, create_demo_runtime, policy/load_settings, MemoryStore, AuditLogWriter, Guardrail, ToolDispatcher.
- Produces: LocalRuntimeFactory(workspace: Path, policy_path: Path, env_file: Path); real_llm_configured() -> bool; safe_config() -> dict[str, Any].

- [ ] **Step 1: Write the RED configuration-status test**

~~~python
from pathlib import Path

from safe_harness.web_runtime import LocalRuntimeFactory


def test_safe_config_never_returns_credentials_or_absolute_workspace(tmp_path: Path) -> None:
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
~~~

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_web_runtime.py::test_safe_config_never_returns_credentials_or_absolute_workspace -v
~~~

Expected: LocalRuntimeFactory import failure.

- [ ] **Step 3: Implement configuration-only behavior**

Resolve workspace once in __init__. safe_config catches LLMRequestError and returns only the four fields above. real_llm_configured delegates to safe_config. Never store the API key in the returned dictionary or an exception message.

- [ ] **Step 4: Add the RED scripted-workspace isolation test**

~~~python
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
~~~

- [ ] **Step 5: Implement scripted runtime delegation**

Call create_demo_runtime and adapt its close method into RuntimeHandle. Do not pass the startup workspace to the demo builder.

- [ ] **Step 6: Add the RED real-runtime construction test without network**

Create a fake env file and policy path. Call create_real but do not call harness.run. Assert runtime.task, workspace_label, max_steps, Guardrail workspace, ToolDispatcher workspace, MemoryStore, combined observer, and cancellation callback are wired. Assert max_steps 0 and 51 raise ValueError("max_steps must be between 1 and 50").

- [ ] **Step 7: Implement real runtime construction and observer composition**

Load policy and settings once per runtime. Combine the session observer and AuditLogWriter so each receives a copied event; preserve AgentHarness observer-failure isolation. RuntimeHandle.close for real workspaces is a no-op.

- [ ] **Step 8a: Verify the runtime factory**

~~~powershell
python -m pytest tests/test_web_runtime.py tests/test_web_sessions.py -q
python -m pytest -q
~~~

- [ ] **Step 8b: Commit the runtime-factory task**

~~~powershell
git add src/safe_harness/web_runtime.py tests/test_web_runtime.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add local Web runtime factory"
~~~

### Task 7: Implement the authenticated local HTTP application and server

**Files:**
- Create: src/safe_harness/web_api.py
- Create: src/safe_harness/web_server.py
- Create: tests/test_web_api.py
- Create: tests/test_web_server.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: SessionManager and LocalRuntimeFactory.
- Produces: WebRequest; WebResponse; WebApplication.handle(request) -> WebResponse; serve(workspace, policy_path, env_file, port) -> None; main() -> int.

- [ ] **Step 1: Write RED tests for health and token enforcement**

~~~python
def test_health_is_public_but_config_requires_the_process_token(app) -> None:
    health = app.handle(WebRequest("GET", "/api/v1/health", {"host": "127.0.0.1:8765"}, b""))
    denied = app.handle(WebRequest("GET", "/api/v1/config", {"host": "127.0.0.1:8765"}, b""))
    allowed = app.handle(WebRequest(
        "GET",
        "/api/v1/config",
        {"host": "127.0.0.1:8765", "x-safe-harness-token": app.request_token},
        b"",
    ))

    assert health.status == 200
    assert json.loads(health.body)["mode"] == "local"
    assert denied.status == 403
    assert allowed.status == 200
    assert "api_key" not in allowed.body.decode("utf-8").lower()
~~~

- [ ] **Step 2a: Run the health/token test and capture RED**

~~~powershell
python -m pytest tests/test_web_api.py::test_health_is_public_but_config_requires_the_process_token -v
~~~

Expected: web_api import failure.

- [ ] **Step 2b: Create typed request/response primitives and minimal routes**

Add frozen WebRequest(method, target, headers, body) and WebResponse(status, headers, body), then implement only health/config routing and JSON responses.

- [ ] **Step 2c: Rerun the health/token test and capture GREEN**

Run the same focused test. Expected: PASS.

- [ ] **Step 3: Add RED Host, CORS, content-type, body-size, and unknown-field tests**

Assert an evil.example Host returns 403/code invalid_host; missing or wrong token returns 403/code forbidden; OPTIONS returns 405/code method_not_allowed without CORS headers; POST without application/json returns 415/code unsupported_media_type; body over 65536 bytes returns 413/code request_too_large; unknown request fields return 400/code invalid_request. Every error JSON has exactly {"error": {"code": string, "message": string}} and no reflected request data.

- [ ] **Step 4: Implement the common request security gate**

Accept Host names 127.0.0.1 and localhost, with an optional numeric port. Lowercase headers once. Require the process token for all API paths except health. Use hmac.compare_digest. Reject unsupported methods and never reflect request bodies in errors. Use this CSP for local HTML: default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'.

- [ ] **Step 5: Add RED session-route tests**

Using a fake SessionManager, test these exact bodies and mappings:

~~~json
{"mode":"real","task":"repair tests","max_steps":8}
{"mode":"scripted","scenario_id":"test-repair"}
{"approval_id":"approval-1","approved":true}
~~~

Verify create -> 201, get/events/audit -> 200, wrong session -> 404, active conflict/stale approval -> 409, cancel -> 202, and invalid mode/max_steps -> 400.

- [ ] **Step 6: Implement versioned API routes**

Implement only the routes listed in the approved design. Parse the public query parameter after as a non-negative integer and pass it to SessionManager.events as after_sequence. Audit returns {"version": 1, "session_id": id, "events": [...]}. Never expose a generic file, shell, workspace-selection, or credential endpoint.

- [ ] **Step 7: Add RED static-index token injection tests**

Create a temporary asset root containing index.html with content="" on meta[name=safe-harness-token]. Assert GET / injects the process token only into the response, does not alter the file, and sets Content-Security-Policy, X-Content-Type-Options: nosniff, Referrer-Policy: no-referrer, and Cache-Control: no-store for HTML. Assert traversal such as /../.env returns 404.

- [ ] **Step 8: Implement safe static serving**

Serve only index.html, styles.css, app.js, and scenarios.json from the configured asset root. Set explicit content types. CSS/JS/scenario assets may use no-cache during local development. Reject resolved paths outside the asset root.

- [ ] **Step 9: Write RED socket and CLI tests**

Start the server on port 0 in a daemon test thread, request /api/v1/health with urllib.request, and assert 200 JSON. Run python -m safe_harness.web_server --help and assert --workspace, --policy, --env-file, and --port appear while --host does not.

- [ ] **Step 10: Adapt ThreadingHTTPServer and implement main**

Create a handler factory closing over WebApplication. Implement do_GET, do_POST, do_HEAD, and safe log_message that never prints request bodies or tokens. Read at most 65537 bytes. serve binds exactly ("127.0.0.1", port). main resolves arguments, prints only the local URL and safe workspace label, calls serve, handles KeyboardInterrupt, and returns 0.

- [ ] **Step 11a: Verify the HTTP application/server**

~~~powershell
python -m pytest tests/test_web_api.py tests/test_web_server.py -q
python -m pytest -q
~~~

- [ ] **Step 11b: Commit the HTTP task**

~~~powershell
git add src/safe_harness/web_api.py src/safe_harness/web_server.py tests/test_web_api.py tests/test_web_server.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add secure local Web API"
~~~

### Task 8: Translate the approved Open Design prototype into shared assets

**Files:**
- Create: src/safe_harness/web_assets/index.html
- Create: src/safe_harness/web_assets/styles.css
- Create: src/safe_harness/web_assets/app.js
- Create: tests/test_web_assets.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: docs/design/DESIGN.md, docs/design/webui-prototype.html, scenarios.json, and all Task 7 API contracts.
- Produces: a no-build single-page UI with stable DOM IDs and functions detectMode, loadDemoCatalog, startDemo, advanceDemo, startLocalSession, pollLocalSession, decideApproval, cancelLocalSession, and exportAudit.

- [ ] **Step 1: Write the RED static contract test**

~~~python
from importlib import resources


def _asset(name: str) -> str:
    return resources.files("safe_harness").joinpath(f"web_assets/{name}").read_text(encoding="utf-8")


def test_index_exposes_accessible_dashboard_contract() -> None:
    html = _asset("index.html")

    for required_id in (
        "mode-badge", "workspace-label", "scenario-select", "task-input",
        "start-button", "pause-button", "next-button", "restart-button",
        "cancel-button", "timeline", "event-details", "approval-panel",
        "approve-button", "reject-button", "audit-output", "export-button",
    ):
        assert f'id="{required_id}"' in html
    assert '<meta name="safe-harness-token" content="">' in html
    assert 'href="styles.css"' in html
    assert 'src="app.js"' in html
    assert "https://" not in html
~~~

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_web_assets.py::test_index_exposes_accessible_dashboard_contract -v
~~~

Expected: FileNotFoundError for index.html.

- [ ] **Step 3: Create semantic HTML from the approved prototype**

Use header, main, aside, section, ol, details, pre, button, label, textarea, select, and output elements. Add aria-live="polite" to the status and timeline update regions; use a dialog-like approval section with an explicit heading. Keep the token meta content empty in the committed file.

- [ ] **Step 4a: Rerun the HTML test and capture GREEN**

Run the focused HTML test after Step 3. Expected: PASS.

- [ ] **Step 4b: Write the CSS contract RED test**

~~~python
def test_css_implements_design_tokens_and_accessibility_modes() -> None:
    css = _asset("styles.css")
    for token in ("--background", "--surface", "--allow", "--ask", "--deny", "--focus-ring"):
        assert token in css
    assert "@media (max-width: 768px)" in css
    assert "prefers-reduced-motion: reduce" in css
    assert ":focus-visible" in css
~~~

- [ ] **Step 4c: Run the CSS contract test and capture RED**

Run tests/test_web_assets.py::test_css_implements_design_tokens_and_accessibility_modes. Expected: FAIL because styles.css is absent or lacks the required tokens.

- [ ] **Step 5: Implement DESIGN.md-derived CSS**

Copy exact approved token values from docs/design/DESIGN.md into :root custom properties. Implement the three-column desktop grid and vertical mobile stack. Give ALLOW/ASK/DENY visible text labels and distinct border/icon treatments; do not rely only on color. Motion durations become 0.01ms under reduced-motion.

- [ ] **Step 5b: Run the CSS contract test and capture GREEN**

Run tests/test_web_assets.py::test_css_implements_design_tokens_and_accessibility_modes. Expected: PASS.

- [ ] **Step 6: Add the RED JavaScript safety/contract test**

~~~python
def test_javascript_uses_relative_endpoints_and_safe_text_rendering() -> None:
    script = _asset("app.js")
    for name in (
        "detectMode", "loadDemoCatalog", "startDemo", "advanceDemo",
        "startLocalSession", "pollLocalSession", "decideApproval",
        "cancelLocalSession", "exportAudit",
    ):
        assert f"function {name}" in script or f"async function {name}" in script
    assert 'fetch("api/v1/health"' in script
    assert 'fetch("scenarios.json"' in script
    assert "X-Safe-Harness-Token" in script
    assert ".textContent" in script
    assert ".innerHTML" not in script
    assert "localStorage" not in script
~~~

- [ ] **Step 6b: Run the JavaScript contract test and capture RED**

Run tests/test_web_assets.py::test_javascript_uses_relative_endpoints_and_safe_text_rendering. Expected: FAIL because app.js is absent or lacks the required functions.

- [ ] **Step 7: Implement mode detection and DEMO playback**

Read the token from the meta tag into a module-scoped variable only. detectMode fetches the relative health endpoint; non-200/network failure enters DEMO MODE. loadDemoCatalog validates version 1 and the five IDs before enabling Start. Implement start/pause/next/restart/speed through one in-memory playback cursor. human-approval pauses until the approve/reject button selects the matching branch.

- [ ] **Step 8: Implement LOCAL session control**

Real mode submits mode/task/max_steps; scripted mode submits mode/scenario_id. Poll events every 500ms with the URL query after set to the last rendered sequence. Stop polling at terminal status. Show approval controls only for approval_required and send its one-time approval_id. Cancellation changes the label to “waiting for current step” until cancelled arrives.

- [ ] **Step 9: Implement safe rendering and export**

Create DOM elements with document.createElement and set textContent for every event value. Never concatenate event data into HTML. Render event type, step, action, decision, summary, status, and bounded data. Export audit using Blob, URL.createObjectURL, a temporary download anchor, and URL.revokeObjectURL.

- [ ] **Step 10a: Run automated asset verification**

~~~powershell
python -m pytest tests/test_web_assets.py -q
~~~

- [ ] **Step 10b: Run the local server for visual verification**

~~~powershell
python -m safe_harness.web_server --workspace . --port 8765
~~~

Open http://127.0.0.1:8765 in a browser. Verify 1280px, 768px, and 390px layouts; keyboard-only start/next/approval/export; DEMO and LOCAL labels; each terminal state; reduced motion; no console errors; and no Key/path in Network responses. Save updated screenshots only when they document an approved material change.

- [ ] **Step 11a: Run frontend regression verification**

~~~powershell
python -m pytest tests/test_web_assets.py tests/test_web_api.py -q
python -m pytest -q
~~~

- [ ] **Step 11b: Commit the frontend task**

~~~powershell
git add src/safe_harness/web_assets/index.html src/safe_harness/web_assets/styles.css src/safe_harness/web_assets/app.js tests/test_web_assets.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "feat: add dual-mode Harness WebUI"
~~~

### Task 9: Package the WebUI and add Pages/GitLab delivery pipelines

**Files:**
- Modify: src/safe_harness/__init__.py
- Modify: pyproject.toml
- Create: tests/test_delivery_config.py
- Create: .github/workflows/pages.yml
- Create: .gitlab-ci.yml
- Modify: .github/workflows/tests.yml
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: web_server.main and the complete web_assets directory.
- Produces: package version 0.3.0, safe-harness-web console command, wheel-contained assets, GitHub Pages deployment, and GitLab unit-test job.

- [ ] **Step 1: Write RED packaging tests**

~~~python
from importlib import resources
from pathlib import Path
import subprocess
import sys

import safe_harness


def test_web_assets_and_version_are_installed() -> None:
    assert safe_harness.__version__ == "0.3.0"
    root = resources.files("safe_harness").joinpath("web_assets")
    assert root.joinpath("index.html").is_file()
    assert root.joinpath("styles.css").is_file()
    assert root.joinpath("app.js").is_file()
    assert root.joinpath("scenarios.json").is_file()


def test_web_cli_help_is_available() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "safe_harness.web_server", "--help"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0
    assert "--workspace" in completed.stdout
~~~

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_delivery_config.py::test_web_assets_and_version_are_installed -v
~~~

Expected: FAIL because version is 0.2.0 or package data is absent.

- [ ] **Step 3: Add package metadata and entry point**

Set __version__ = "0.3.0". Add this exact pyproject configuration while retaining safe-harness:

~~~toml
[project.scripts]
safe-harness = "safe_harness.cli:main"
safe-harness-web = "safe_harness.web_server:main"

[tool.setuptools.package-data]
safe_harness = [
  "web_assets/*.html",
  "web_assets/*.css",
  "web_assets/*.js",
  "web_assets/*.json",
]
~~~

Rerun both packaging tests and expect PASS.

- [ ] **Step 4: Write RED CI contract tests**

~~~python
def test_course_and_pages_workflows_have_required_jobs() -> None:
    gitlab = Path(".gitlab-ci.yml").read_text(encoding="utf-8")
    pages = Path(".github/workflows/pages.yml").read_text(encoding="utf-8")

    assert "unit-test:" in gitlab
    assert "python -m pytest -q" in gitlab
    assert "python demos/mechanism_demo.py" in gitlab
    assert "pages: write" in pages
    assert "id-token: write" in pages
    assert "actions/upload-pages-artifact@v5" in pages
    assert "actions/deploy-pages@v5" in pages
    assert "path: src/safe_harness/web_assets" in pages
~~~

- [ ] **Step 5a: Run the CI contract test and capture RED**

Run tests/test_delivery_config.py::test_course_and_pages_workflows_have_required_jobs. Expected: FAIL because .gitlab-ci.yml or pages.yml is absent.

- [ ] **Step 5b: Add .gitlab-ci.yml**

~~~yaml
stages:
  - test

unit-test:
  stage: test
  image: python:3.11-slim
  timeout: 10m
  script:
    - python -m pip install -e ".[dev]"
    - python -m pytest -q
    - python demos/mechanism_demo.py
~~~

Rerun the test; expected failure now points only to pages.yml being absent.

- [ ] **Step 6: Add the GitHub Pages workflow**

~~~yaml
name: Pages

on:
  push:
    branches: ["main"]
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  test-and-build:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
          cache: pip
      - run: python -m pip install -e ".[dev]"
      - run: python -m pytest -q
      - run: python demos/mechanism_demo.py
      - run: python demos/build_web_scenarios.py --output src/safe_harness/web_assets/scenarios.json
      - run: git diff --exit-code -- src/safe_harness/web_assets/scenarios.json
      - uses: actions/configure-pages@v6
      - uses: actions/upload-pages-artifact@v5
        with:
          path: src/safe_harness/web_assets

  deploy:
    needs: test-and-build
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    runs-on: ubuntu-latest
    steps:
      - name: Deploy
        id: deployment
        uses: actions/deploy-pages@v5
~~~

- [ ] **Step 7: Strengthen the existing test workflow**

After wheel build, add a step that lists the wheel and fails unless safe_harness/web_assets/index.html, styles.css, app.js, and scenarios.json appear. Keep all CI paths offline and without secrets.

- [ ] **Step 8: Verify wheel content and workflows**

~~~powershell
python -m pytest tests/test_delivery_config.py -q
python -m pip wheel . --no-deps --wheel-dir dist
python -m zipfile -l dist\safe_coding_agent_harness-0.3.0-py3-none-any.whl
python -m pytest -q
~~~

Expected: wheel list includes all four Web assets; tests pass.

- [ ] **Step 9: Commit the packaging/CI task**

~~~powershell
git add src/safe_harness/__init__.py pyproject.toml tests/test_delivery_config.py .github/workflows/pages.yml .github/workflows/tests.yml .gitlab-ci.yml docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "build: package and deploy Harness WebUI"
~~~

### Task 10: Verify the full local Web feedback and approval loops

**Files:**
- Create: tests/test_web_integration.py
- Modify: docs/AGENT_LOG.md
- Modify: docs/PROJECT_STATUS.md

**Interfaces:**
- Consumes: WebApplication, SessionManager, LocalRuntimeFactory, packaged scenarios and assets.
- Produces: repeatable end-to-end proof that authenticated API requests drive actual Scripted Mock Harness runs without touching the user's workspace.

- [ ] **Step 1: Write the RED repair-loop integration test**

Create an application with LocalRuntimeFactory(tmp_path, policy_path, missing env file). Read the injected token from the returned index HTML, POST {"mode":"scripted","scenario_id":"test-repair"}, poll the returned session until terminal, and assert the event sequence contains run_tests false, read_file, write_file, run_tests true, and finished completed. Assert a marker in tmp_path remains unchanged.

- [ ] **Step 2: Run RED**

~~~powershell
python -m pytest tests/test_web_integration.py::test_scripted_repair_runs_through_authenticated_api -v
~~~

Expected: FAIL at the first missing or inconsistent integration boundary; record the exact boundary rather than weakening the assertion.

- [ ] **Step 3: Make the smallest integration corrections**

Correct only adapter mismatches: request field names, token extraction, session serialization, cursor numbering, runtime cleanup, or terminal mapping. Do not duplicate Harness logic in the API.

- [ ] **Step 4: Add approval approve/reject integration tests**

Run human-approval twice from fresh sessions. First assert no tool_result before approval, send approved=true, then observe one tool_result and completed. Second send approved=false and observe approval_rejected plus denied without tool_result.

- [ ] **Step 5: Add cancellation and failure integration tests**

Use a controllable Fake runtime to request cancellation during a running step and assert cancelled. Use a throwing LLM and assert failed plus a safe ERROR event without traceback or fake secret.

- [ ] **Step 6: Run the complete automated verification matrix**

~~~powershell
python -m pytest -q
python demos\mechanism_demo.py
python -m compileall -q src tests demos
python demos\build_web_scenarios.py --output src\safe_harness\web_assets\scenarios.json
git diff --exit-code -- src\safe_harness\web_assets\scenarios.json
python -m pip wheel . --no-deps --wheel-dir dist
~~~

Expected: zero test failures, mechanism demo PASS, compileall exit 0, generated catalog unchanged, wheel build exit 0.

- [ ] **Step 7: Perform a clean wheel smoke test**

~~~powershell
$smoke = Join-Path $env:TEMP ("safe-harness-web-smoke-" + [guid]::NewGuid())
python -m venv $smoke
& "$smoke\Scripts\python.exe" -m pip install "dist\safe_coding_agent_harness-0.3.0-py3-none-any.whl"
& "$smoke\Scripts\safe-harness.exe" --version
& "$smoke\Scripts\safe-harness-web.exe" --help
& "$smoke\Scripts\python.exe" -c "from importlib import resources; print(resources.files('safe_harness').joinpath('web_assets/index.html').is_file())"
~~~

Expected: version 0.3.0, Web CLI help exit 0, final command prints True. Resolve and inspect $smoke before deleting it with Remove-Item -LiteralPath $smoke -Recurse.

- [ ] **Step 8: Commit the integration-test task**

~~~powershell
git add tests/test_web_integration.py docs/AGENT_LOG.md docs/PROJECT_STATUS.md docs/PLAN.md
git commit -m "test: verify Web Harness end to end"
~~~

### Task 11: Complete documentation, public deployment, review, and PR handoff

**Files:**
- Modify: README.md
- Modify: docs/PLAN.md
- Modify: docs/SPEC_PROCESS.md
- Modify: docs/AGENT_LOG.md
- Modify: docs/COLD_START_VALIDATION.md
- Modify: docs/DELIVERABLES.md
- Modify: docs/PROJECT_STATUS.md
- Do not modify: docs/REFLECTION.md prose on the student's behalf

**Interfaces:**
- Consumes: all verified commands, commit hashes, review findings, cold-start evidence, wheel path, and deployed Pages URL.
- Produces: truthful submission-facing instructions and traceable completion evidence.

- [ ] **Step 1: Update README with exact user paths**

Add sections for Public Demo, Local WebUI, mode differences, secure configuration status, installation from wheel, WebUI CLI command, GitHub Pages architecture, known limits, and directory structure. Use the expected public URL https://mikasa-79.github.io/safe-coding-agent-harness/ and mark it available only after a successful Pages deployment; do not claim success before checking it.

- [ ] **Step 2: Update process and cold-start evidence**

Append the different-agent type/version, exact cold-start prompt, questions, misinterpretations, produced diff, human decisions, and before/after SPEC/PLAN changes to SPEC_PROCESS and COLD_START_VALIDATION. In AGENT_LOG record every task's skill, subagent, RED/GREEN command, review outcome, commit, and manual modification.

- [ ] **Step 3: Update PLAN, status, and deliverable index**

Mark each actually completed task with its commit hash. Leave incomplete tasks unchecked. Add design assets, Web files, Pages workflow, GitLab job, wheel, tests, public URL, and known gaps to DELIVERABLES and PROJECT_STATUS.

- [ ] **Step 4: Run final local verification before any completion claim**

~~~powershell
python -m pytest -q
python demos\mechanism_demo.py
python -m compileall -q src tests demos
python -m pip wheel . --no-deps --wheel-dir dist
git diff --check
git status --short --branch
git ls-files | rg "(^|/)(\.env|\.env\.local)$|\.venv|\.safe-harness"
git grep -n -E "sk-[A-Za-z0-9]{20,}|Bearer[[:space:]]+[A-Za-z0-9._-]{20,}"
~~~

Expected: tests and demo pass, build exits 0, diff check is clean, no generated/secret files are tracked, and any credential-pattern match is confirmed to be an explicit fake test fixture.

- [ ] **Step 5: Invoke formal two-stage final review**

Use superpowers:requesting-code-review. First reviewer checks every WebUI acceptance criterion and course process requirement against the diff. After fixes and re-verification, a fresh reviewer checks security, concurrency, error handling, accessibility, packaging, and test quality. Record all Critical/Important findings and resolutions.

- [ ] **Step 6: Commit documentation**

~~~powershell
git add README.md docs/PLAN.md docs/SPEC_PROCESS.md docs/AGENT_LOG.md docs/COLD_START_VALIDATION.md docs/DELIVERABLES.md docs/PROJECT_STATUS.md
git commit -m "docs: document WebUI delivery evidence"
~~~

- [ ] **Step 7: Invoke branch-finishing workflow**

Use superpowers:finishing-a-development-branch. Present merge, PR, keep, or discard choices. For course evidence, choose PR unless the human explicitly selects another option. Do not push, open, merge, or delete branches without the selected workflow step.

- [ ] **Step 8: Verify remote CI and Pages after merge**

After human-authorized push/PR/merge, confirm branch CI, PR CI, merged-main CI, the GitLab-compatible unit-test definition, Pages deployment, and https://mikasa-79.github.io/safe-coding-agent-harness/. Only then update status from “designed/in progress” to “deployed”.

## Plan-Level Definition of Done

- Open Design 0.17.0 evidence and human-approved DESIGN.md/prototype are committed.
- The unsuccessful Claude Code attempt, explicit user waiver, and resulting spec/plan revisions are committed before implementation; the different-type Agent cold-start remains unsatisfied and is not reported as passed.
- Every implementation task has real RED/GREEN, bounded subagent, spec review, quality review, verification, and commit evidence.
- Public DEMO MODE exposes five deterministic scenarios without backend or Key.
- Local LIVE mode directly calls AgentHarness, enforces loopback/token/Host/JSON/workspace/session controls, supports approval and cooperative cancellation, and never exposes secrets.
- Package 0.3.0 includes all Web assets and both console commands.
- GitHub Actions tests/builds/deploys Pages; .gitlab-ci.yml contains unit-test.
- Full tests, mechanism demo, compileall, deterministic catalog check, wheel build, and clean wheel smoke pass.
- README and docs report actual evidence; PROJECT_STATUS is updated after every task; REFLECTION remains student-owned.

## Execution Handoff

Plan execution must begin with superpowers:using-git-worktrees. After Task 1 and either completion or an explicitly documented waiver of the different-agent cold-start gate, choose exactly one execution mode:

1. Subagent-Driven (recommended) — use superpowers:subagent-driven-development, one fresh bounded subagent per task, with the two-stage gate above.
2. Inline Execution — use superpowers:executing-plans in batches with review checkpoints.
