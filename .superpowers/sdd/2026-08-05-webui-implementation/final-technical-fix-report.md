# Safe Coding Agent Harness WebUI — final technical fix report

Date: 2026-08-11
Branch/worktree: `feature/webui`, `.worktrees/feature-webui`
Binding input: `final-technical-review.md`
Implementation commit: `5609f0a` (`fix: harden Web projection and cleanup lifecycle`)
Status at report creation: implementation locally verified; one scoped final re-review pending

## Scope and method

This was the single authorized implementation wave for the two stage-2 Important findings. I read the binding review, approved plan/spec, ledger boundaries, the four named production modules, and the adjacent event/session/API/integration tests before editing. I followed `systematic-debugging`, `test-driven-development`, `receiving-code-review`, and `verification-before-completion` guidance. No production edit preceded the RED runs.

Production scope remained exactly:

- `src/safe_harness/web_events.py`
- `src/safe_harness/web_sessions.py`

Regression scope remained exactly:

- `tests/test_web_events.py`
- `tests/test_web_sessions.py`
- `tests/test_web_integration.py`

Required evidence/status updates are in this report, `docs/AGENT_LOG.md`, `docs/PLAN.md`, and `docs/PROJECT_STATUS.md`. I did not edit `web_api.py`, `tools.py`, design sources, CI, credentials, or `docs/REFLECTION.md`, and performed no remote/push/PR action.

## Phase 1 — reproduction and root-cause trace

### Important 1: incomplete browser path projection

Hypothesis: the leak was caused by different browser string fields taking different sanitizer paths, not by the individual producers. Evidence confirmed:

1. `ToolDispatcher._read_file()` puts the resolved OS path from `OSError` into `ToolResult.summary`.
2. `AgentHarness` records that summary, and records `ActionParseError` text as a `reason`.
3. `project_event()` routed only stdout/stderr through `_safe_output`; summary, reason, status, decision, trace/action strings, and `error_type` used `_safe_text`, which previously performed secret redaction and slicing only.
4. `_safe_command()` used a boundary set without backtick and did not treat ANSI CSI transitions as visible boundaries.
5. the safe-URL branch scanned drive/rooted-Windows/UNC forms but not a slash-prefixed value at a query/fragment value boundary.
6. `WebApplication` correctly serializes the already-projected events for both `/events` and `/audit`, so fixing a later HTTP/UI layer would leave other browser consumers exposed.

The independent read-only probe printed:

```text
SUMMARY= cannot read missing.txt: [Errno 2] No such file or directory: 'C:\\Users\\...\\Temp\\webui-final-probe-...\\missing.txt'
REASON= unknown action kind '/home/alice/workspace/private.py'; allowed: ...
COMMAND_EVENT= python `/home/alice/workspace/private.py`
COMMAND_PENDING= python `/home/alice/workspace/private.py`
ANSI_EVENT= 'python \x1b[31m/home/alice/workspace/private.py\x1b[0m'
ANSI_PENDING= 'python \x1b[31m/home/alice/workspace/private.py\x1b[0m'
URL_OUTPUT= https://example.test/report?workspace=/home/alice/workspace#root=/tmp/private
```

The first two probe attempts did not exercise production: one referenced the nonexistent `.venv/Scripts` path, and one lacked `PYTHONPATH=src`. The immediately repeated source-path probe above succeeded; these setup errors are not counted as defect evidence.

### Important 2: terminal publication before runtime cleanup

Hypothesis: terminal status itself doubled as cleanup ownership, but the code assigned it before calling close. Evidence confirmed:

1. `_apply_state_locked()` copied `state.status.value` directly into the public record.
2. `_run_worker()`, synchronous approval denial, and synchronous approval-pause cancellation called `_close_if_terminal()` only after that assignment.
3. `_create()` treated only public `running`/`awaiting_approval` as active, so the record stopped owning the one-runtime slot before close completed.
4. close failure called `_fail_record()` and changed the already-visible terminal to `failed`.
5. `wait()` joined the current worker, but synchronous close had no worker/event lifecycle for it to await.

The independent close-barrier probe printed:

```text
VISIBLE_WHILE_CLOSE_BLOCKED= completed
SECOND_CREATED_BEFORE_FIRST_CLOSE= True
CLOSE_CALLS= 2
FIRST_VISIBLE_BEFORE_FAILED_CLOSE= completed
VISIBLE_AFTER_FAILED_CLOSE= failed
```

Recent-history inspection showed the path scanners were added in `0b60bb7`, `5678132`, and `e9a7a16`, while the session state machine and prior startup-race hardening came from `8eda620`, `8960424`, and `8f6fc72`. The new defects were boundary omissions in those otherwise working patterns, not a need to change Harness, ToolDispatcher, or WebApplication semantics.

## RED — tests first

No production file had been modified when these commands ran.

```powershell
& '.\.venv\bin\python.exe' -m pytest tests/test_web_events.py -q -k "real_missing_file_summary_path or real_action_parse_error_path or posix_paths_in_url_query_and_fragment_only or command_event_and_pending_target_redact_wrapped_absolute_paths"
```

Result: `5 failed, 86 deselected in 0.29s`. The real temp basename remained in the missing-file summary, the POSIX parse path and URL values remained clear, and both backtick/ANSI event targets remained unchanged.

```powershell
& '.\.venv\bin\python.exe' -m pytest tests/test_web_sessions.py -q -k "initial_terminal_status_stays_hidden or second_session_while_runtime_cleanup or continuation_terminal_status_stays_hidden or synchronous_terminal_paths_publish_only_after_cleanup or close_failure_is_the_first_and_only"
```

Result: `6 failed, 23 deselected in 0.49s`. Initial/continuation cleanup exposed `completed`, synchronous paths exposed `denied`/`cancelled`, close-failure setup exposed `completed`, and second create `DID NOT RAISE SessionConflict`.

```powershell
& '.\.venv\bin\python.exe' -m pytest tests/test_web_integration.py -q -k "real_missing_file_path_is_absent or api_hides_terminal or api_close_failure_is_the_first"
```

Result: `3 failed, 5 deselected in 0.28s`. The authenticated event/audit payload retained the temp basename, and API GET returned `completed` during both successful and failing blocked close.

Total RED: 14 deliberately failing behavior nodes. All failures were expected assertions against current production; there were no collection errors, fixture errors, skips, or browser-test weakening.

## GREEN — minimal production changes

### Central browser free-text scrubber

- `_safe_text()` now applies existing secret redaction, then the display/path scanner, then the 8000-character bound. Therefore all explicitly allowlisted free-text fields share one fail-closed path without expanding the allowlist.
- stdout/stderr delegate to that same route.
- the command boundary scanner recognizes backtick and ANSI CSI transitions; existing fail-closed whole-command redaction remains unchanged.
- URL main scheme/authority/path stays visible. A slash beginning a query/fragment component value (component start or after `=`, `&`, or `;`) is redacted like existing drive/rooted/UNC values. Relative and percent-encoded URL values remain visible.
- existing path-field omission, secret redaction, ANSI/CRLF/wrapper preservation, typed fields, and post-redaction truncation remain intact.

### Internal cleanup lifecycle

- `_SessionRecord.lifecycle` is internal and moves `active -> finalizing -> terminal`.
- a pending terminal status is kept private while public status is `running`; a finalization Event covers cleanup performed outside a live worker.
- finalizing records retain one-runtime ownership and cannot be evicted or bypassed by create.
- exactly one caller claims close. After close, one lock acquisition publishes the intended terminal; close error adds one safe error and upgrades the pending result to `failed` before the first terminal view.
- `_fail_record()` and `_apply_state_locked()` refuse to mutate an already published terminal.
- the shared path covers initial workers, continuation workers, synchronous denial/cancel, execution failures, close failures, and continuation-start failures. Awaiting approval still owns an open runtime without closing it.

## GREEN and verification evidence

Focused GREEN commands/results:

```text
tests/test_web_events.py                                           91 passed in 0.18s
new SessionManager lifecycle selection                              6 passed, 23 deselected in 0.25s
tests/test_web_sessions.py                                         29 passed in 1.56s
new API/audit selection                                             3 passed, 5 deselected in 0.14s
event + session + integration + API                               177 passed in 3.50s
```

First complete verification on the implementation tree:

```powershell
& '.\.venv\bin\python.exe' -m pytest -q
# 297 passed in 72.14s (0:01:12)

& '.\.venv\bin\python.exe' demos\mechanism_demo.py
# deterministic mechanism demo: PASS

py -3.11 -m compileall -q src tests demos
# exit 0

& '.\.venv\bin\python.exe' demos\build_web_scenarios.py --output src\safe_harness\web_assets\scenarios.json
git diff --exit-code -- src/safe_harness/web_assets/scenarios.json
# both exit 0; no canonical diff

git diff --check
# exit 0
```

The full suite included the existing non-skippable browser tests; no skip/xfail or browser gate was changed.

Final exact-tree verification after the required status/report update:

```powershell
& '.\.venv\bin\python.exe' -m pytest -q
# 297 passed in 65.52s (0:01:05)

& '.\.venv\bin\python.exe' demos\mechanism_demo.py
# deterministic mechanism demo: PASS

py -3.11 -m compileall -q src tests demos
# exit 0

& '.\.venv\bin\python.exe' demos\build_web_scenarios.py --output src\safe_harness\web_assets\scenarios.json
# exit 0
```

## Changed files and decisions

Implementation commit `5609f0a` changes:

- `src/safe_harness/web_events.py`
- `src/safe_harness/web_sessions.py`
- `tests/test_web_events.py`
- `tests/test_web_sessions.py`
- `tests/test_web_integration.py`

Evidence/status update changes:

- `.superpowers/sdd/2026-08-05-webui-implementation/final-technical-fix-report.md`
- `docs/AGENT_LOG.md`
- `docs/PLAN.md`
- `docs/PROJECT_STATUS.md`

Decisions:

- no producer-specific sanitization in `tools.py`; central projection is the browser trust boundary;
- no Web API rewrite; API already serializes projected state/events correctly;
- no public `finalizing` status added, preserving the approved status schema and frontend behavior;
- no lock held across `RuntimeHandle.close()`, preserving responsiveness and avoiding deadlock;
- no unrelated deferred Minor was implemented;
- no remote/course limitation was reclassified.

## Remaining concerns and disposition

No known local blocker remains for the two binding Important findings. The privacy-favoring nested-URL over-redaction Minor and all other ledger-deferred Minors remain outside this wave. Hosted CI/GitLab/Pages/public URL, formal package publication, OS-backed credential storage, branch finishing, the waived-unsatisfied cold start, and student-owned `REFLECTION.md` remain pending.

The requested single scoped final re-review has not yet occurred at the time of this implementation report and must be the next technical gate. No second implementation wave is claimed or assumed.
