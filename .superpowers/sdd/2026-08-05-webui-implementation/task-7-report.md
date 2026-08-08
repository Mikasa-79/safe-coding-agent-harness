# Task 7 Report: Authenticated loopback HTTP application and server

Date: 2026-08-08

Branch: `feature/webui`

Baseline: `decbc591b575fd7637f5d4e41839a1d0aab12483`

Commit: `feat: add secure local Web API` (the authoritative hash is emitted in the final handoff because a commit cannot contain its own hash)

## Scope delivered

- Added frozen `WebRequest` and `WebResponse` values plus `WebApplication.handle`.
- Added `serve(workspace, policy_path, env_file, port)` and `main()` using only the Python standard library.
- Adapted only the existing `SessionManager` and `LocalRuntimeFactory` boundaries.
- Served only the shared package-source `web_assets` root; no duplicate asset source was created.
- Did not implement Task 8 UI assets, Task 9 package-data/delivery, credential storage, design changes, or `REFLECTION.md`.

## RED / GREEN evidence

| Cycle | RED evidence | Minimal GREEN | Result |
| --- | --- | --- | --- |
| Health/config | `ModuleNotFoundError: No module named 'safe_harness.web_api'` | Frozen primitives, per-process token, health/config | `1 passed` |
| Common security gate | 10 failures: hostile Host and Origin still returned 200; OPTIONS returned 200; media/size/unknown-field returned 404 | Host/Origin/method/token/body/media/field gates | `18 passed` |
| Session routes | 13 failures: approved routes returned 404 and invalid values were not mapped | create/get/events/audit/approval/cancel dispatch and typed mappings | `33 passed` |
| Static boundary | 4 failures: index and three allowed assets returned 404 | four-file allowlist, response-only token injection, headers and resolved-root check | `41 passed` |
| Socket/CLI | collection error because `safe_harness.web_server` did not exist | loopback `ThreadingHTTPServer`, handler, CLI | `2 passed` |
| Config/JSON self-review | 2 failures: unsafe provider extras leaked; duplicate JSON key was accepted and created a session | explicit config allowlist and duplicate-key detector | `2 passed` |
| CLI resolution | policy/env remained relative | resolve workspace, policy and env before `serve` | `1 passed` |
| Unsupported socket methods | OPTIONS working control passed; PUT/PATCH/DELETE/TRACE produced 501 HTML (`4 failed`) | route all tested methods through the application gate | `5 passed` |

All RED failures were observed before the corresponding production change and failed for the intended missing or unsafe behavior.

## Protocol and security matrix

| Boundary | Accepted | Rejected / mapping | Leakage control |
| --- | --- | --- | --- |
| Bind | `127.0.0.1:<numeric port>` | no CLI `--host`; `serve` has a literal loopback bind | startup prints URL and workspace basename only |
| Host | `127.0.0.1` or `localhost`, optional numeric port | 403 `invalid_host` | fixed error; Host is not reflected |
| Origin | absent or exact `http://<Host>` | 403 `invalid_origin` | no CORS response headers; Origin is not reflected |
| Capability | health is public; all other `/api/` routes require `X-Safe-Harness-Token` | 403 `forbidden`; `hmac.compare_digest` | generated with `secrets`, memory only, never URL/log/disk/JSON |
| Methods | route-specific GET/HEAD or POST | 405 `method_not_allowed`, including OPTIONS/PUT/PATCH/DELETE/TRACE | fixed JSON, no framework HTML or request echo |
| JSON | `application/json` with optional parameters; object; exact fields; unique keys | 415 media, 400 malformed/type/unknown/duplicate fields | body never enters errors/logs |
| Size | at most 65536 request bytes | 413 `request_too_large`; adapter reads at most 65537 | oversized body not reflected |
| Sessions | create real/scripted 201; get/events/audit/approval 200; cancel 202 | 400 invalid, 404 unknown session, 409 conflict/stale approval | only `SessionView` and projected events serialized; no raw `RunState` |
| Config | four approved public fields | provider extras discarded | no credential, endpoint, env-file or absolute-path fields |
| Static | `/`, index.html, styles.css, app.js, scenarios.json | traversal/non-allowlist/missing file 404 | resolved-root check; explicit MIME; nosniff; no request reflection |
| HTML | in-memory replacement of empty safe-token meta content | missing/invalid placeholder is fixed 500 | source bytes unchanged; CSP, no-referrer, no-store |
| Logging | fixed `safe-harness local HTTP request` line | path/query/body/headers never formatted | socket test proves URL lure is absent from stderr |

Every error response has exactly `{"error":{"code":string,"message":string}}` and uses fixed messages.

## Verification outputs

```text
python -m pytest tests/test_web_api.py tests/test_web_server.py -q
51 passed in 3.58s

python -m pytest -q
210 passed in 14.70s

py -3.11 -m compileall -q src tests demos
exit 0 (no output)
```

The task tests used the existing development environment (`Python 3.14.3`); syntax compatibility was separately verified with Python 3.11. Final staged `git diff --check` is run immediately before commit.

## Concerns / deferred scope

- Task 8 has not yet added `index.html`, `styles.css`, or `app.js`; until then `/` correctly returns 404 while the committed `scenarios.json` remains servable.
- Task 9 still owns package-data declarations and installed-wheel resource validation; this task consumes the shared source path but does not claim wheel delivery yet.
- The capability protects local API calls from ambient browser requests but is intentionally process-memory state, not durable credential storage.
