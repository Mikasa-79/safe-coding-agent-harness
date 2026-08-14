from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from threading import Thread
import time
from urllib.request import urlopen

import pytest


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


def test_css_implements_design_tokens_and_accessibility_modes() -> None:
    css = _asset("styles.css")
    for token in ("--background", "--surface", "--allow", "--ask", "--deny", "--focus-ring"):
        assert token in css
    assert "@media (max-width: 768px)" in css
    assert "prefers-reduced-motion: reduce" in css
    assert ":focus-visible" in css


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


class _QuietAssetHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def _serve_demo_assets() -> object:
    asset_root = Path(__file__).parents[1] / "src" / "safe_harness" / "web_assets"
    handler = partial(_QuietAssetHandler, directory=asset_root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def _free_loopback_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _chrome_path() -> Path | None:
    configured = os.environ.get("CHROME_PATH")
    discovered = tuple(
        Path(executable)
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge")
        if (executable := shutil.which(name)) is not None
    )
    candidates = tuple(path for path in (Path(configured) if configured else None,) if path is not None) + discovered + (
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
    )
    return next((path for path in candidates if path.is_file()), None)


def _require_browser_runtime() -> tuple[Path, str]:
    chrome = _chrome_path()
    node = shutil.which("node")
    assert chrome is not None, "Core WebUI regressions require Chrome, Chromium, or Edge; set CHROME_PATH"
    assert node is not None, "Core WebUI regressions require Node to drive the DevTools protocol"
    return chrome, node


def _run_demo_browser_check(tmp_path: Path, url: str) -> dict[str, object]:
    chrome, node = _require_browser_runtime()
    runner = tmp_path / "demo-browser-check.mjs"
    runner.write_text(_DEMO_BROWSER_CHECK, encoding="utf-8")
    completed = subprocess.run(
        [node, str(runner), str(chrome), url, str(_free_loopback_port())],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def test_demo_playback_approval_branches_and_export_use_the_real_browser(
    tmp_path: Path,
) -> None:
    with _serve_demo_assets() as url:
        result = _run_demo_browser_check(tmp_path, str(url))

    assert result["initial"] == {
        "mode": "DEMO MODE",
        "startEnabled": True,
        "scenario": "test-repair · 根据客观测试反馈修复计算器中的错误。",
        "purpose": "展示失败测试如何引导 Harness 安全修复源码并完成任务。",
    }
    assert result["approved"]["disabledDangerUsesBorder"] is True
    assert result["pending"] == {
        "events": 4,
        "approvalVisible": True,
        "status": "DEMO · 等待审批 · 需要人工决定",
        "eventSequence": "事件 04",
        "eventKind": "治理决策",
        "eventTitle": "运行命令",
        "eventSummary": "需要人工审批",
        "disabledPrimaryUsesSurface": True,
    }
    assert result["confirmation"] == {
        "open": True,
        "focus": "approval-cancel",
        "confirmDisabled": True,
        "confirmEnabledAfterAck": True,
    }
    assert result["approved"] == {
        "events": 8,
        "lastEvent": "finished",
        "status": "执行完成",
        "approvalHidden": True,
        "exportReady": True,
        "disabledDangerUsesBorder": True,
    }
    assert result["rejected"] == {
        "events": 5,
        "lastEvent": "approval_rejected",
        "status": "危险操作已拒绝",
    }
    assert result["sessionRequests"] == []
    assert result["consoleErrors"] == []


@contextmanager
def _serve_local_app(tmp_path: Path) -> object:
    root = Path(__file__).parents[1]
    port = _free_loopback_port()
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "safe_harness.web_server",
            "--workspace",
            str(root),
            "--policy",
            str(root / "config" / "policy.json"),
            "--env-file",
            str(tmp_path / "absent.env"),
            "--port",
            str(port),
        ],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    url = f"http://127.0.0.1:{port}/"
    try:
        for _ in range(80):
            try:
                with urlopen(f"{url}api/v1/health", timeout=0.5) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.05)
        else:
            stdout, stderr = process.communicate(timeout=2)
            pytest.fail(f"local Web server did not start: {stdout}\n{stderr}")
        yield url
    finally:
        process.terminate()
        try:
            process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=3)


def _run_local_browser_check(tmp_path: Path, url: str) -> dict[str, object]:
    chrome, node = _require_browser_runtime()
    runner = tmp_path / "local-browser-check.mjs"
    runner.write_text(_LOCAL_BROWSER_CHECK, encoding="utf-8")
    completed = subprocess.run(
        [node, str(runner), str(chrome), url, str(_free_loopback_port())],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def test_local_session_polling_approval_cancel_and_audit_use_real_endpoints(
    tmp_path: Path,
) -> None:
    with _serve_local_app(tmp_path) as url:
        result = _run_local_browser_check(tmp_path, str(url))

    assert result["mode"] == "LOCAL LIVE MODE"
    assert result["pending"]["event"] == "approval_required"
    assert result["pending"]["approvalVisible"] is True
    assert result["approvalPosts"] == 1
    assert result["completedStatus"] == "执行完成"
    assert result["auditRequested"] is True
    assert result["waitingLabel"] == "waiting for current step"
    assert result["cancelled"] == {
        "status": "执行已取消",
        "label": "取消执行",
        "disabled": True,
    }
    assert result["eventAfters"][0] == 0
    assert any(after > 0 for after in result["eventAfters"])
    assert result["hasHalfSecondCadence"] is True
    assert all(result["protectedRequestsHaveToken"])
    assert result["inspectedApiResponses"] > 0
    assert result["networkLeaks"] == []
    assert result["consoleErrors"] == []


def _run_fix_round_one_browser_check(tmp_path: Path, url: str, scope: str) -> dict[str, object]:
    chrome, node = _require_browser_runtime()
    runner = Path(__file__).with_name("webui_fix_round_1_browser_check.mjs")
    completed = subprocess.run(
        [node, str(runner), str(chrome), url, str(_free_loopback_port()), scope],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=55,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def test_fix_round_one_browser_regressions_cover_exact_responsive_layout(
    tmp_path: Path,
) -> None:
    with _serve_demo_assets() as url:
        result = _run_fix_round_one_browser_check(tmp_path, str(url), "design")

    assert result["viewports"] == [
        {"width": 1280, "grid": 1232, "columns": "292px 908px", "task": 292, "timeline": 908,
         "review": 292, "eventCard": 786, "taskX": 24, "timelineX": 348, "reviewX": 24,
         "stacked": False, "overflow": False},
        {"width": 899, "grid": 851, "columns": "292px 527px", "task": 292, "timeline": 527,
         "review": 292, "eventCard": 405, "taskX": 24, "timelineX": 348, "reviewX": 24,
         "stacked": False, "overflow": False},
        {"width": 821, "grid": 773, "columns": "292px 449px", "task": 292, "timeline": 449,
         "review": 292, "eventCard": 327, "taskX": 24, "timelineX": 348, "reviewX": 24,
         "stacked": False, "overflow": False},
        {"width": 820, "grid": 788, "columns": "788px", "task": 788, "timeline": 788,
         "review": 788, "eventCard": 666, "taskX": 16, "timelineX": 16, "reviewX": 16,
         "stacked": True, "overflow": False},
        {"width": 769, "grid": 737, "columns": "737px", "task": 737, "timeline": 737,
         "review": 737, "eventCard": 615, "taskX": 16, "timelineX": 16, "reviewX": 16,
         "stacked": True, "overflow": False},
        {"width": 768, "grid": 736, "columns": "736px", "task": 736, "timeline": 736,
         "review": 736, "eventCard": 614, "taskX": 16, "timelineX": 16, "reviewX": 16,
         "stacked": True, "overflow": False},
        {"width": 390, "grid": 358, "columns": "358px", "task": 358, "timeline": 358,
         "review": 358, "eventCard": 336, "taskX": 16, "timelineX": 16, "reviewX": 16,
         "stacked": True, "overflow": False},
    ]


def test_fix_round_one_browser_regressions_cover_post_decision_focus(
    tmp_path: Path,
) -> None:
    with _serve_demo_assets() as url:
        result = _run_fix_round_one_browser_check(tmp_path, str(url), "design")

    assert result["focus"] == {
        "approved": {"id": "status-output", "visible": True, "ring": True},
        "rejected": {"id": "status-output", "visible": True, "ring": True},
    }


def test_fix_round_one_browser_regressions_cover_local_lifecycle(
    tmp_path: Path,
) -> None:
    with _serve_demo_assets() as url:
        result = _run_fix_round_one_browser_check(tmp_path, str(url), "lifecycle")

    assert result["race"] == {
        "maxActiveEventRequests": 1,
        "approvalPostsAfterDuplicate": 1,
        "restartTarget": "session-2-target",
        "restartLastSequence": 1,
        "cancelInterlock": {"panelHidden": True, "approveDisabled": True, "rejectDisabled": True},
        "approvalPostsAfterCancelAttempt": 1,
        "finalStatus": "执行已取消",
        "terminalRequestDelta": 0,
        "finalLastSequence": 1,
    }


def test_fix_round_one_browser_regressions_keep_transport_errors_non_authoritative(
    tmp_path: Path,
) -> None:
    with _serve_demo_assets() as url:
        result = _run_fix_round_one_browser_check(tmp_path, str(url), "lifecycle")

    for failure in result["transportFailures"]:
        assert failure == {
            "mode": failure["mode"],
            "initialStatus": "LOCAL LIVE MODE · 连接暂时中断",
            "localStatus": "running",
            "auditStatus": "status: running",
            "startDisabled": True,
            "retryEnabled": True,
            "retryLabel": "重试连接",
            "recoveredStatus": "执行完成",
            "createCount": 1,
        }
    assert [failure["mode"] for failure in result["transportFailures"]] == [
        "non-2xx", "invalid-json", "network-error",
    ]
    assert result["terminalOnCreate"] == {
        "status": "执行完成",
        "localStatus": "completed",
        "startDisabled": False,
        "eventCalls": 0,
    }
    assert result["consoleErrors"] == []


def test_cancel_transport_failure_recovers_authoritative_actions_without_overlap(
    tmp_path: Path,
) -> None:
    with _serve_demo_assets() as url:
        result = _run_fix_round_one_browser_check(tmp_path, str(url), "cancel-recovery")

    assert result["cancelRecovery"] == {
        "afterRecovery": {
            "cancelling": False,
            "localStatus": "awaiting_approval",
            "approvalHidden": False,
            "approveDisabled": False,
            "rejectDisabled": False,
            "cancelDisabled": False,
            "cancelLabel": "重试取消",
            "restartDisabled": True,
            "cancelCalls": 1,
        },
        "approvalCallsAfterRecovery": 1,
        "retryIssued": True,
        "retryOwnership": {
            "cancelCalls": 2,
            "activeCancelRequests": 1,
            "maxActiveCancelRequests": 1,
            "panelHidden": True,
            "approveDisabled": True,
            "rejectDisabled": True,
            "cancelDisabled": True,
            "approvalCallsAfterBlockedAttempts": 1,
            "cancelCallsAfterBlockedAttempt": 2,
        },
        "afterTerminal": {
            "localStatus": "cancelled",
            "cancelling": False,
            "panelHidden": True,
            "approveDisabled": True,
            "rejectDisabled": True,
            "cancelDisabled": True,
            "restartDisabled": False,
            "terminalRequestDelta": 0,
            "cancelCalls": 2,
            "approvalCalls": 1,
        },
    }
    assert result["consoleErrors"] == []


_DEMO_BROWSER_CHECK = r"""
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [chrome, targetUrl, portText] = process.argv.slice(2);
const port = Number(portText);
const profile = mkdtempSync(join(tmpdir(), "safe-harness-demo-check-"));
const child = spawn(chrome, [
  "--headless=new",
  "--disable-gpu",
  "--disable-extensions",
  "--disable-background-networking",
  "--no-first-run",
  "--hide-scrollbars",
  "--force-device-scale-factor=1",
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`,
  "about:blank",
], { windowsHide: true, stdio: "ignore" });

let ws;
let nextId = 0;
const pendingCommands = new Map();
const requests = [];
const consoleErrors = [];

async function pageTarget() {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/json/list`);
      const pages = await response.json();
      const page = pages.find((entry) => entry.type === "page");
      if (page) return page;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("Chrome DevTools endpoint did not start");
}

function send(method, params = {}) {
  nextId += 1;
  ws.send(JSON.stringify({ id: nextId, method, params }));
  return new Promise((resolve, reject) => {
    pendingCommands.set(nextId, { resolve, reject });
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (response.exceptionDetails) throw new Error(response.exceptionDetails.text);
  return response.result.value;
}

async function waitFor(expression, timeoutMs = 7000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await evaluate(expression)) return;
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`Timed out waiting for ${expression}`);
}

try {
  const page = await pageTarget();
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pendingCommands.has(message.id)) {
      const command = pendingCommands.get(message.id);
      pendingCommands.delete(message.id);
      if (message.error) command.reject(new Error(message.error.message));
      else command.resolve(message.result);
      return;
    }
    if (message.method === "Network.requestWillBeSent") {
      requests.push(message.params.request.url);
    }
    if (message.method === "Runtime.exceptionThrown") {
      consoleErrors.push(message.params.exceptionDetails.text);
    }
    if (message.method === "Console.messageAdded" && message.params.message.level === "error") {
      consoleErrors.push(message.params.message.text);
    }
  };
  await send("Runtime.enable");
  await send("Console.enable");
  await send("Network.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", {
    width: 1280,
    height: 900,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await send("Page.navigate", { url: targetUrl });
  await waitFor('document.getElementById("start-button") && !document.getElementById("start-button").disabled');

  const initial = await evaluate(`(() => ({
    mode: document.getElementById("mode-badge").textContent,
    startEnabled: !document.getElementById("start-button").disabled,
    scenario: document.getElementById("scenario-select").selectedOptions[0].textContent,
    purpose: document.getElementById("scenario-purpose").textContent,
  }))()`);

  const pending = await evaluate(`(() => {
    const scenario = document.getElementById("scenario-select");
    scenario.value = "human-approval";
    scenario.dispatchEvent(new Event("change", { bubbles: true }));
    document.getElementById("playback-speed").value = "2400";
    document.getElementById("start-button").click();
    document.getElementById("pause-button").click();
    for (let index = 0; index < 4; index += 1) document.getElementById("next-button").click();
    const latest = document.getElementById("timeline").lastElementChild;
    return {
      events: document.getElementById("timeline").children.length,
      approvalVisible: !document.getElementById("approval-panel").hidden,
      status: document.getElementById("status-output").textContent,
      eventSequence: latest.querySelector(".event-sequence").textContent,
      eventKind: latest.querySelector(".event-topline span:first-child").textContent,
      eventTitle: latest.querySelector("h3").textContent,
      eventSummary: latest.querySelector("p").textContent,
      disabledPrimaryUsesSurface: getComputedStyle(document.getElementById("start-button")).backgroundColor
        === getComputedStyle(document.getElementById("task-input")).backgroundColor,
    };
  })()`);

  const confirmation = await evaluate(`(() => {
    document.getElementById("approve-button").click();
    const before = {
      open: document.getElementById("approval-dialog").open,
      focus: document.activeElement.id,
      confirmDisabled: document.getElementById("approval-confirm").disabled,
    };
    document.getElementById("approval-ack").click();
    before.confirmEnabledAfterAck = !document.getElementById("approval-confirm").disabled;
    return before;
  })()`);

  const approved = await evaluate(`(() => {
    document.getElementById("approval-confirm").click();
    for (let index = 0; index < 3; index += 1) document.getElementById("next-button").click();
    document.getElementById("export-button").click();
    const details = JSON.parse(document.getElementById("event-details-output").textContent);
    return {
      events: document.getElementById("timeline").children.length,
      lastEvent: details.event,
      status: document.getElementById("status-output").textContent,
      approvalHidden: document.getElementById("approval-panel").hidden,
      exportReady: document.getElementById("audit-output").textContent.includes("export: ready"),
      disabledDangerUsesBorder: getComputedStyle(document.getElementById("cancel-button")).borderColor
        === getComputedStyle(document.getElementById("pause-button")).borderColor,
    };
  })()`);

  const rejected = await evaluate(`(() => {
    document.getElementById("restart-button").click();
    document.getElementById("pause-button").click();
    for (let index = 0; index < 4; index += 1) document.getElementById("next-button").click();
    document.getElementById("reject-button").click();
    const details = JSON.parse(document.getElementById("event-details-output").textContent);
    return {
      events: document.getElementById("timeline").children.length,
      lastEvent: details.event,
      status: document.getElementById("status-output").textContent,
    };
  })()`);

  const origin = new URL(targetUrl).origin;
  const sessionRequests = requests
    .filter((requestUrl) => requestUrl.startsWith(origin))
    .map((requestUrl) => new URL(requestUrl).pathname)
    .filter((pathname) => pathname.includes("/sessions"));
  process.stdout.write(JSON.stringify({
    initial,
    pending,
    confirmation,
    approved,
    rejected,
    sessionRequests,
    consoleErrors,
  }));
  await send("Browser.close");
} finally {
  if (ws) ws.close();
  if (child.exitCode === null) {
    child.kill();
    await Promise.race([
      new Promise((resolve) => child.once("exit", resolve)),
      new Promise((resolve) => setTimeout(resolve, 1500)),
    ]);
  }
  try {
    rmSync(profile, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
  } catch {}
}
"""


_LOCAL_BROWSER_CHECK = r"""
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [chrome, targetUrl, portText] = process.argv.slice(2);
const port = Number(portText);
const profile = mkdtempSync(join(tmpdir(), "safe-harness-local-check-"));
const child = spawn(chrome, [
  "--headless=new",
  "--disable-gpu",
  "--disable-extensions",
  "--disable-background-networking",
  "--no-first-run",
  "--hide-scrollbars",
  "--force-device-scale-factor=1",
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`,
  "about:blank",
], { windowsHide: true, stdio: "ignore" });

let ws;
let nextId = 0;
let pausedCancelId = null;
const pendingCommands = new Map();
const requests = [];
const apiResponses = [];
const consoleErrors = [];

async function pageTarget() {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/json/list`);
      const pages = await response.json();
      const page = pages.find((entry) => entry.type === "page");
      if (page) return page;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("Chrome DevTools endpoint did not start");
}

function send(method, params = {}) {
  nextId += 1;
  ws.send(JSON.stringify({ id: nextId, method, params }));
  return new Promise((resolve, reject) => {
    pendingCommands.set(nextId, { resolve, reject });
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (response.exceptionDetails) throw new Error(response.exceptionDetails.text);
  return response.result.value;
}

async function waitFor(expression, timeoutMs = 10000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await evaluate(expression)) return;
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`Timed out waiting for ${expression}`);
}

async function waitForCancelPause(timeoutMs = 5000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (pausedCancelId) return pausedCancelId;
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
  throw new Error("Timed out waiting for the held cancel response");
}

try {
  const page = await pageTarget();
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pendingCommands.has(message.id)) {
      const command = pendingCommands.get(message.id);
      pendingCommands.delete(message.id);
      if (message.error) command.reject(new Error(message.error.message));
      else command.resolve(message.result);
      return;
    }
    if (message.method === "Network.requestWillBeSent") {
      const requestUrl = message.params.request.url;
      if (requestUrl.startsWith(new URL(targetUrl).origin)) {
        const headers = message.params.request.headers;
        requests.push({
          url: requestUrl,
          timestamp: message.params.timestamp,
          token: Object.keys(headers).some((name) => name.toLowerCase() === "x-safe-harness-token"),
        });
      }
    }
    if (message.method === "Network.responseReceived") {
      const responseUrl = message.params.response.url;
      if (responseUrl.startsWith(new URL(targetUrl).origin) && new URL(responseUrl).pathname.startsWith("/api/")) {
        apiResponses.push({ requestId: message.params.requestId, url: responseUrl });
      }
    }
    if (message.method === "Fetch.requestPaused" && message.params.request.url.includes("/cancel")) {
      pausedCancelId = message.params.requestId;
    }
    if (message.method === "Runtime.exceptionThrown") {
      consoleErrors.push(message.params.exceptionDetails.text);
    }
    if (message.method === "Console.messageAdded" && message.params.message.level === "error") {
      consoleErrors.push(message.params.message.text);
    }
  };
  await send("Runtime.enable");
  await send("Console.enable");
  await send("Network.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", {
    width: 1280,
    height: 900,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await send("Page.navigate", { url: targetUrl });
  await waitFor(`document.getElementById("mode-badge")
    && document.getElementById("mode-badge").textContent === "LOCAL LIVE MODE"
    && !document.getElementById("start-button").disabled`);

  const mode = await evaluate('document.getElementById("mode-badge").textContent');
  await evaluate(`(() => {
    const scenario = document.getElementById("scenario-select");
    scenario.value = "human-approval";
    scenario.dispatchEvent(new Event("change", { bubbles: true }));
    document.getElementById("start-button").click();
  })()`);
  await waitFor(`!document.getElementById("approval-panel").hidden
    && document.getElementById("status-output").textContent.includes("awaiting_approval")`);
  await new Promise((resolve) => setTimeout(resolve, 1150));
  const pending = await evaluate(`(() => {
    const details = JSON.parse(document.getElementById("event-details-output").textContent);
    return { event: details.event, approvalVisible: !document.getElementById("approval-panel").hidden };
  })()`);

  await evaluate(`(() => {
    document.getElementById("approve-button").click();
    document.getElementById("approval-ack").click();
    document.getElementById("approval-confirm").click();
  })()`);
  await waitFor('document.getElementById("status-output").textContent === "执行完成"');
  await evaluate('decideApproval(true)');
  const completedStatus = await evaluate('document.getElementById("status-output").textContent');
  await evaluate('document.getElementById("export-button").click()');
  await waitFor('document.getElementById("audit-output").textContent.includes("export: ready")');

  await evaluate('document.getElementById("restart-button").click()');
  await waitFor(`!document.getElementById("approval-panel").hidden
    && document.getElementById("status-output").textContent.includes("awaiting_approval")`);
  await send("Fetch.enable", {
    patterns: [{ urlPattern: "*cancel*", requestStage: "Response" }],
  });
  await evaluate('document.getElementById("cancel-button").click()');
  const cancelRequestId = await waitForCancelPause();
  const waitingLabel = await evaluate('document.getElementById("cancel-button").textContent');
  await send("Fetch.continueRequest", { requestId: cancelRequestId });
  await send("Fetch.disable");
  await waitFor('document.getElementById("status-output").textContent === "执行已取消"');
  const cancelled = await evaluate(`(() => ({
    status: document.getElementById("status-output").textContent,
    label: document.getElementById("cancel-button").textContent,
    disabled: document.getElementById("cancel-button").disabled,
  }))()`);

  const parsedRequests = requests.map((entry) => ({
    ...entry,
    parsed: new URL(entry.url),
  }));
  const approvalPosts = parsedRequests.filter((entry) => entry.parsed.pathname.endsWith("/approval")).length;
  const auditRequested = parsedRequests.some((entry) => entry.parsed.pathname.endsWith("/audit"));
  const eventRequests = parsedRequests.filter((entry) => entry.parsed.pathname.endsWith("/events"));
  const eventAfters = eventRequests.map((entry) => Number(entry.parsed.searchParams.get("after")));
  const hasHalfSecondCadence = eventRequests.some((entry, index) => {
    if (index === 0) return false;
    const previous = eventRequests[index - 1];
    const sameCursor = previous.parsed.searchParams.get("after") === entry.parsed.searchParams.get("after");
    const deltaMs = (entry.timestamp - previous.timestamp) * 1000;
    return sameCursor && deltaMs >= 400 && deltaMs <= 850;
  });
  const protectedRequestsHaveToken = parsedRequests
    .filter((entry) => entry.parsed.pathname.startsWith("/api/") && !entry.parsed.pathname.endsWith("/health"))
    .map((entry) => entry.token);
  const responseBodies = [];
  for (const response of apiResponses) {
    try {
      const body = await send("Network.getResponseBody", { requestId: response.requestId });
      responseBodies.push({ url: response.url, body: body.body });
    } catch {}
  }
  const networkLeaks = responseBodies
    .filter((response) => /api[_-]?key|(?:[A-Za-z]:[\\/]|\/Users\/|\/home\/)/i.test(response.body))
    .map((response) => new URL(response.url).pathname);

  process.stdout.write(JSON.stringify({
    mode,
    pending,
    approvalPosts,
    completedStatus,
    auditRequested,
    waitingLabel,
    cancelled,
    eventAfters,
    hasHalfSecondCadence,
    protectedRequestsHaveToken,
    inspectedApiResponses: responseBodies.length,
    networkLeaks,
    consoleErrors,
  }));
  await send("Browser.close");
} finally {
  if (ws) ws.close();
  if (child.exitCode === null) {
    child.kill();
    await Promise.race([
      new Promise((resolve) => child.once("exit", resolve)),
      new Promise((resolve) => setTimeout(resolve, 1500)),
    ]);
  }
  try {
    rmSync(profile, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
  } catch {}
}
"""
