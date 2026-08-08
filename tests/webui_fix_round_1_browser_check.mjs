import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [browser, targetUrl, portText, scope = "lifecycle"] = process.argv.slice(2);
const port = Number(portText);
const profile = mkdtempSync(join(tmpdir(), "safe-harness-fix-round-1-"));
const child = spawn(browser, [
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
  throw new Error("Browser DevTools endpoint did not start");
}

function send(method, params = {}) {
  nextId += 1;
  ws.send(JSON.stringify({ id: nextId, method, params }));
  return new Promise((resolve, reject) => pendingCommands.set(nextId, { resolve, reject }));
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (response.exceptionDetails) {
    throw new Error(response.exceptionDetails.exception?.description || response.exceptionDetails.text);
  }
  return response.result.value;
}

async function waitFor(expression, timeoutMs = 10000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await evaluate(expression)) return;
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
  throw new Error(`Timed out waiting for ${expression}`);
}

async function pressKey(key, code = key) {
  const keyCode = key === "Enter" ? 13 : key === " " ? 32 : 0;
  const text = key === "Enter" ? "\r" : key === " " ? " " : "";
  await send("Input.dispatchKeyEvent", {
    type: "keyDown",
    key,
    code,
    text,
    unmodifiedText: text,
    windowsVirtualKeyCode: keyCode,
    nativeVirtualKeyCode: keyCode,
  });
  await send("Input.dispatchKeyEvent", {
    type: "keyUp",
    key,
    code,
    windowsVirtualKeyCode: keyCode,
    nativeVirtualKeyCode: keyCode,
  });
}

async function setViewport(width, height = 1800) {
  await send("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await new Promise((resolve) => setTimeout(resolve, 40));
}

async function reloadDemo() {
  await setViewport(1280, 1800);
  await send("Page.navigate", { url: targetUrl });
  await waitFor('document.getElementById("start-button") && !document.getElementById("start-button").disabled');
}

function installRaceTransport() {
  const state = {
    createCount: 0,
    eventCalls: {},
    sessionCalls: {},
    activeEvents: 0,
    maxActiveEvents: 0,
    approvalPosts: 0,
    held: {},
    cancelRelease: null,
    cancelReady: false,
    requests: 0,
  };
  window.__transport = state;

  const json = (payload, status = 200) => new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
  const view = (sessionId, status, pending = null) => ({
    session_id: sessionId,
    trace_id: `trace-${sessionId}`,
    status,
    step: 1,
    workspace_label: "controlled workspace",
    pending_approval: pending,
    created_at: "2026-08-08T00:00:00+00:00",
    updated_at: "2026-08-08T00:00:01+00:00",
  });
  const approval = (sessionId, suffix = sessionId) => ({
    sequence: 2,
    event: "approval_required",
    approval_id: `approval-${suffix}`,
    action: "write_file",
    target: `${suffix}-target`,
  });
  const event = (sequence, sessionId) => ({
    sequence,
    event: "tool_result",
    step: 1,
    action: "run_tests",
    status: "running",
    ok: true,
    summary: `${sessionId}-event-${sequence}`,
    data: { source: "controlled_transport" },
  });

  function beginEvent() {
    state.activeEvents += 1;
    state.maxActiveEvents = Math.max(state.maxActiveEvents, state.activeEvents);
  }
  function endEvent() {
    state.activeEvents -= 1;
  }
  function immediateEvents(payload) {
    beginEvent();
    return Promise.resolve(json(payload)).finally(endEvent);
  }
  function heldEvents(sessionId, payload, options) {
    beginEvent();
    return new Promise((resolve, reject) => {
      let settled = false;
      const signal = options.signal;
      const finish = (callback, value) => {
        if (settled) return;
        settled = true;
        if (signal) signal.removeEventListener("abort", abort);
        endEvent();
        callback(value);
      };
      const abort = () => finish(reject, new DOMException("Aborted", "AbortError"));
      if (signal?.aborted) {
        abort();
        return;
      }
      if (signal) signal.addEventListener("abort", abort, { once: true });
      state.held[sessionId] = {
        ready: true,
        release: () => finish(resolve, json(payload)),
      };
    });
  }

  window.fetch = async (input, options = {}) => {
    const url = String(input);
    const method = String(options.method || "GET").toUpperCase();
    state.requests += 1;
    if (url === "api/v1/sessions" && method === "POST") {
      state.createCount += 1;
      const sessionId = `session-${state.createCount}`;
      return json(view(sessionId, "running"), 201);
    }
    const match = url.match(/^api\/v1\/sessions\/([^/?]+)(?:\/(events|approval|cancel))?/);
    if (!match) throw new Error(`Unexpected controlled request: ${method} ${url}`);
    const sessionId = decodeURIComponent(match[1]);
    const route = match[2] || "session";
    if (route === "events") {
      state.eventCalls[sessionId] = (state.eventCalls[sessionId] || 0) + 1;
      const call = state.eventCalls[sessionId];
      if (call === 1) return immediateEvents({ session_id: sessionId, events: [event(1, sessionId)] });
      if (call === 2) return heldEvents(sessionId, { session_id: sessionId, events: [event(4, sessionId)] }, options);
      if (sessionId === "session-1" && call === 3) {
        return immediateEvents({ session_id: sessionId, events: [event(3, sessionId)] });
      }
      return immediateEvents({ session_id: sessionId, events: [] });
    }
    if (route === "session") {
      state.sessionCalls[sessionId] = (state.sessionCalls[sessionId] || 0) + 1;
      const call = state.sessionCalls[sessionId];
      if (sessionId === "session-1" && call === 2) return json(view(sessionId, "completed"));
      return json(view(sessionId, "awaiting_approval", approval(sessionId)));
    }
    if (route === "approval") {
      state.approvalPosts += 1;
      return json(view(sessionId, "running"));
    }
    if (route === "cancel") {
      state.cancelReady = true;
      return new Promise((resolve, reject) => {
        let settled = false;
        const signal = options.signal;
        const finish = (callback, value) => {
          if (settled) return;
          settled = true;
          if (signal) signal.removeEventListener("abort", abort);
          callback(value);
        };
        const abort = () => finish(reject, new DOMException("Aborted", "AbortError"));
        if (signal?.aborted) {
          abort();
          return;
        }
        if (signal) signal.addEventListener("abort", abort, { once: true });
        state.cancelRelease = () => finish(resolve, json(view(sessionId, "cancelled"), 202));
      });
    }
    throw new Error(`Unhandled controlled route: ${route}`);
  };

  uiState.mode = "local";
  elements.modeBadge.textContent = "LOCAL LIVE MODE";
  elements.modeBadge.classList.add("local");
  elements.sessionMode.value = "scripted";
  updateInputMode();
  elements.startButton.disabled = false;
}

function installFailureTransport(mode) {
  const state = { mode, createCount: 0, eventCalls: {}, requests: 0 };
  window.__transport = state;
  const json = (payload, status = 200) => new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
  const view = (sessionId, status) => ({
    session_id: sessionId,
    trace_id: `trace-${sessionId}`,
    status,
    step: 1,
    workspace_label: "controlled workspace",
    pending_approval: null,
    created_at: "2026-08-08T00:00:00+00:00",
    updated_at: "2026-08-08T00:00:01+00:00",
  });
  const event = (sessionId) => ({
    sequence: 1,
    event: "tool_result",
    step: 1,
    action: "run_tests",
    status: "completed",
    ok: true,
    summary: `${sessionId}-recovered`,
    data: { source: "controlled_transport" },
  });

  window.fetch = async (input, options = {}) => {
    const url = String(input);
    const method = String(options.method || "GET").toUpperCase();
    state.requests += 1;
    if (url === "api/v1/sessions" && method === "POST") {
      state.createCount += 1;
      const sessionId = `transport-${mode}-${state.createCount}`;
      return json(view(sessionId, mode === "terminal-create" ? "completed" : "running"), 201);
    }
    const match = url.match(/^api\/v1\/sessions\/([^/?]+)(?:\/(events))?/);
    if (!match) throw new Error(`Unexpected controlled request: ${method} ${url}`);
    const sessionId = decodeURIComponent(match[1]);
    const route = match[2] || "session";
    if (route === "events") {
      state.eventCalls[sessionId] = (state.eventCalls[sessionId] || 0) + 1;
      if (sessionId.endsWith("-1") && state.eventCalls[sessionId] === 1) {
        if (mode === "non-2xx") return json({ error: { code: "temporary_unavailable" } }, 503);
        if (mode === "invalid-json") return new Response("{", { status: 200, headers: { "Content-Type": "application/json" } });
        if (mode === "network-error") throw new TypeError("temporary network failure");
      }
      return json({ session_id: sessionId, events: [event(sessionId)] });
    }
    return json(view(sessionId, "completed"));
  };

  uiState.mode = "local";
  elements.modeBadge.textContent = "LOCAL LIVE MODE";
  elements.modeBadge.classList.add("local");
  elements.sessionMode.value = "scripted";
  updateInputMode();
  elements.startButton.disabled = false;
}

function installCancelFailureTransport() {
  const state = {
    createCount: 0,
    eventCalls: 0,
    sessionCalls: 0,
    cancelCalls: 0,
    approvalCalls: 0,
    activeCancelRequests: 0,
    maxActiveCancelRequests: 0,
    secondCancelRelease: null,
    requests: 0,
  };
  window.__transport = state;

  const json = (payload, status = 200) => new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
  const pendingApproval = {
    sequence: 2,
    event: "approval_required",
    approval_id: "approval-cancel-recovery",
    action: "write_file",
    target: "cancel-recovery-target",
  };
  const view = (status, pending = null) => ({
    session_id: "cancel-recovery-session",
    trace_id: "trace-cancel-recovery-session",
    status,
    step: 1,
    workspace_label: "controlled workspace",
    pending_approval: pending,
    created_at: "2026-08-08T00:00:00+00:00",
    updated_at: "2026-08-08T00:00:01+00:00",
  });
  const firstEvent = {
    sequence: 1,
    event: "tool_result",
    step: 1,
    action: "run_tests",
    status: "running",
    ok: true,
    summary: "cancel-recovery-event-1",
    data: { source: "controlled_transport" },
  };

  window.fetch = async (input, options = {}) => {
    const url = String(input);
    const method = String(options.method || "GET").toUpperCase();
    state.requests += 1;
    if (url === "api/v1/sessions" && method === "POST") {
      state.createCount += 1;
      return json(view("running"), 201);
    }
    const match = url.match(/^api\/v1\/sessions\/([^/?]+)(?:\/(events|approval|cancel))?/);
    if (!match) throw new Error(`Unexpected controlled request: ${method} ${url}`);
    const sessionId = decodeURIComponent(match[1]);
    if (sessionId !== "cancel-recovery-session") throw new Error(`Unexpected session: ${sessionId}`);
    const route = match[2] || "session";
    if (route === "events") {
      state.eventCalls += 1;
      return json({
        session_id: sessionId,
        events: state.eventCalls === 1 ? [firstEvent] : [],
      });
    }
    if (route === "session") {
      state.sessionCalls += 1;
      return json(view("awaiting_approval", pendingApproval));
    }
    if (route === "approval") {
      state.approvalCalls += 1;
      return json(view("running"));
    }
    if (route === "cancel") {
      state.cancelCalls += 1;
      state.activeCancelRequests += 1;
      state.maxActiveCancelRequests = Math.max(
        state.maxActiveCancelRequests,
        state.activeCancelRequests,
      );
      if (state.cancelCalls === 1) {
        state.activeCancelRequests -= 1;
        throw new TypeError("cancel request failed before delivery");
      }
      return new Promise((resolve, reject) => {
        let settled = false;
        const signal = options.signal;
        const finish = (callback, value) => {
          if (settled) return;
          settled = true;
          if (signal) signal.removeEventListener("abort", abort);
          state.activeCancelRequests -= 1;
          callback(value);
        };
        const abort = () => finish(reject, new DOMException("Aborted", "AbortError"));
        if (signal?.aborted) {
          abort();
          return;
        }
        if (signal) signal.addEventListener("abort", abort, { once: true });
        state.secondCancelRelease = () => finish(resolve, json(view("cancelled"), 202));
      });
    }
    throw new Error(`Unhandled controlled route: ${route}`);
  };

  uiState.mode = "local";
  elements.modeBadge.textContent = "LOCAL LIVE MODE";
  elements.modeBadge.classList.add("local");
  elements.sessionMode.value = "scripted";
  updateInputMode();
  elements.startButton.disabled = false;
}

async function installInPage(fn, argument) {
  const suffix = argument === undefined ? "()" : `(${JSON.stringify(argument)})`;
  await evaluate(`(${fn.toString()})${suffix}`);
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
    if (message.method === "Runtime.exceptionThrown") {
      consoleErrors.push(message.params.exceptionDetails.exception?.description || message.params.exceptionDetails.text);
    }
    if (message.method === "Console.messageAdded" && message.params.message.level === "error") {
      consoleErrors.push(message.params.message.text);
    }
  };
  await send("Runtime.enable");
  await send("Console.enable");
  await send("Page.enable");
  await reloadDemo();

  await evaluate(`(() => {
    const scenario = document.getElementById("scenario-select");
    scenario.value = "human-approval";
    scenario.dispatchEvent(new Event("change", { bubbles: true }));
    document.getElementById("playback-speed").value = "2400";
    document.getElementById("start-button").click();
    document.getElementById("pause-button").click();
    for (let index = 0; index < 4; index += 1) document.getElementById("next-button").click();
  })()`);
  await waitFor('!document.getElementById("approval-panel").hidden');

  const viewports = [];
  for (const width of [1280, 899, 821, 820, 769, 768, 390]) {
    await setViewport(width);
    viewports.push(await evaluate(`(() => {
      const rounded = (value) => Math.round(value);
      const grid = document.querySelector(".dashboard-grid");
      const task = document.querySelector(".task-panel");
      const timeline = document.querySelector(".timeline-panel");
      const review = document.querySelector(".review-panel");
      const eventCard = document.querySelector(".event-card");
      const gridRect = grid.getBoundingClientRect();
      const taskRect = task.getBoundingClientRect();
      const timelineRect = timeline.getBoundingClientRect();
      const reviewRect = review.getBoundingClientRect();
      const overflowNodes = [...document.querySelectorAll("body *")].filter((node) => {
        const rect = node.getBoundingClientRect();
        return rect.left < -0.5 || rect.right > window.innerWidth + 0.5;
      });
      return {
        width: window.innerWidth,
        grid: rounded(gridRect.width),
        columns: getComputedStyle(grid).gridTemplateColumns,
        task: rounded(taskRect.width),
        timeline: rounded(timelineRect.width),
        review: rounded(reviewRect.width),
        eventCard: rounded(eventCard.getBoundingClientRect().width),
        taskX: rounded(taskRect.x),
        timelineX: rounded(timelineRect.x),
        reviewX: rounded(reviewRect.x),
        stacked: timelineRect.top < taskRect.top && taskRect.top < reviewRect.top,
        overflow: document.documentElement.scrollWidth !== window.innerWidth || overflowNodes.length > 0,
      };
    })()`));
  }

  await setViewport(1280, 1000);
  await evaluate('document.getElementById("approve-button").focus()');
  await pressKey("Enter");
  await waitFor('document.getElementById("approval-dialog").open');
  await evaluate('document.getElementById("approval-ack").focus()');
  await pressKey(" ", "Space");
  await waitFor('!document.getElementById("approval-confirm").disabled');
  await evaluate('document.getElementById("approval-confirm").focus()');
  await pressKey("Enter");
  await waitFor('document.getElementById("approval-panel").hidden');
  const approvedFocus = await evaluate(`(() => {
    const active = document.activeElement;
    const rect = active.getBoundingClientRect();
    return {
      id: active.id,
      visible: rect.width > 0 && rect.height > 0 && getComputedStyle(active).visibility !== "hidden",
      ring: getComputedStyle(active).boxShadow !== "none",
    };
  })()`);

  await evaluate(`(() => {
    document.getElementById("restart-button").click();
    document.getElementById("pause-button").click();
    for (let index = 0; index < 4; index += 1) document.getElementById("next-button").click();
    document.getElementById("reject-button").focus();
  })()`);
  await pressKey("Enter");
  await waitFor('document.getElementById("approval-panel").hidden');
  const rejectedFocus = await evaluate(`(() => {
    const active = document.activeElement;
    const rect = active.getBoundingClientRect();
    return {
      id: active.id,
      visible: rect.width > 0 && rect.height > 0 && getComputedStyle(active).visibility !== "hidden",
      ring: getComputedStyle(active).boxShadow !== "none",
    };
  })()`);

  let race = null;
  let terminalOnCreate = null;
  let cancelRecovery = null;
  const transportFailures = [];
  if (scope === "lifecycle") {
  await reloadDemo();
  await installInPage(installRaceTransport);
  await evaluate("startLocalSession()");
  await waitFor('window.__transport.held["session-1"]?.ready === true', 4000);
  await evaluate(`(() => {
    document.getElementById("approve-button").click();
    document.getElementById("approval-ack").click();
    document.getElementById("approval-confirm").click();
  })()`);
  await waitFor('document.getElementById("status-output").textContent === "执行完成"');
  await evaluate("decideApproval(true)");
  const approvalPostsAfterDuplicate = await evaluate("window.__transport.approvalPosts");

  await evaluate('document.getElementById("restart-button").click()');
  await waitFor(`!document.getElementById("approval-panel").hidden
    && document.getElementById("approval-target").textContent === "session-2-target"`);
  await evaluate('window.__transport.held["session-1"]?.release()');
  await new Promise((resolve) => setTimeout(resolve, 700));
  const restartState = await evaluate(`(() => ({
    target: document.getElementById("approval-target").textContent,
    lastSequence: uiState.lastSequence,
  }))()`);

  await waitFor('window.__transport.held["session-2"]?.ready === true', 4000);
  await evaluate('document.getElementById("cancel-button").click()');
  await waitFor("window.__transport.cancelReady === true");
  const cancelInterlock = await evaluate(`(() => ({
    panelHidden: document.getElementById("approval-panel").hidden,
    approveDisabled: document.getElementById("approve-button").disabled,
    rejectDisabled: document.getElementById("reject-button").disabled,
  }))()`);
  await evaluate('document.getElementById("reject-button").click()');
  await new Promise((resolve) => setTimeout(resolve, 100));
  const approvalPostsAfterCancelAttempt = await evaluate("window.__transport.approvalPosts");
  await evaluate("window.__transport.cancelRelease()");
  await waitFor('document.getElementById("status-output").textContent === "执行已取消"');
  const terminalRequestCount = await evaluate("window.__transport.requests");
  await evaluate('window.__transport.held["session-2"]?.release()');
  await new Promise((resolve) => setTimeout(resolve, 750));
  const finalState = await evaluate(`(() => ({
    status: document.getElementById("status-output").textContent,
    requestDelta: window.__transport.requests - ${terminalRequestCount},
    lastSequence: uiState.lastSequence,
    maxActiveEvents: window.__transport.maxActiveEvents,
  }))()`);

  for (const mode of ["non-2xx", "invalid-json", "network-error"]) {
    await reloadDemo();
    await installInPage(installFailureTransport, mode);
    await evaluate("startLocalSession()");
    const initial = await evaluate(`(() => ({
      mode: window.__transport.mode,
      initialStatus: document.getElementById("status-output").textContent,
      localStatus: uiState.localStatus,
      auditStatus: document.getElementById("audit-output").textContent.split("\\n")[1],
      startDisabled: document.getElementById("start-button").disabled,
      retryEnabled: !document.getElementById("restart-button").disabled,
      retryLabel: document.getElementById("restart-button").textContent,
    }))()`);
    await evaluate('document.getElementById("restart-button").click()');
    await waitFor('document.getElementById("status-output").textContent === "执行完成"');
    initial.recoveredStatus = await evaluate('document.getElementById("status-output").textContent');
    initial.createCount = await evaluate("window.__transport.createCount");
    transportFailures.push(initial);
  }

  await reloadDemo();
  await installInPage(installFailureTransport, "terminal-create");
  await evaluate("startLocalSession()");
  terminalOnCreate = await evaluate(`(() => ({
    status: document.getElementById("status-output").textContent,
    localStatus: uiState.localStatus,
    startDisabled: document.getElementById("start-button").disabled,
    eventCalls: Object.values(window.__transport.eventCalls).reduce((total, count) => total + count, 0),
  }))()`);

  race = {
    maxActiveEventRequests: finalState.maxActiveEvents,
    approvalPostsAfterDuplicate,
    restartTarget: restartState.target,
    restartLastSequence: restartState.lastSequence,
    cancelInterlock,
    approvalPostsAfterCancelAttempt,
    finalStatus: finalState.status,
    terminalRequestDelta: finalState.requestDelta,
    finalLastSequence: finalState.lastSequence,
  };
  }

  if (scope === "cancel-recovery") {
    await reloadDemo();
    await installInPage(installCancelFailureTransport);
    await evaluate("startLocalSession()");
    await waitFor('uiState.localStatus === "awaiting_approval" && !document.getElementById("approval-panel").hidden');
    await evaluate('document.getElementById("cancel-button").click()');
    await waitFor(`window.__transport.cancelCalls === 1
      && uiState.localStatus === "awaiting_approval"
      && uiState.connectionError === false`, 4000);

    const afterRecovery = await evaluate(`(() => ({
      cancelling: uiState.cancelling,
      localStatus: uiState.localStatus,
      approvalHidden: document.getElementById("approval-panel").hidden,
      approveDisabled: document.getElementById("approve-button").disabled,
      rejectDisabled: document.getElementById("reject-button").disabled,
      cancelDisabled: document.getElementById("cancel-button").disabled,
      cancelLabel: document.getElementById("cancel-button").textContent,
      restartDisabled: document.getElementById("restart-button").disabled,
      cancelCalls: window.__transport.cancelCalls,
    }))()`);

    await evaluate(`(() => {
      document.getElementById("approve-button").click();
      document.getElementById("approval-ack").click();
      document.getElementById("approval-confirm").click();
    })()`);
    await waitFor(`window.__transport.approvalCalls === 1
      && uiState.localStatus === "awaiting_approval"
      && !document.getElementById("approval-panel").hidden`, 4000);
    const approvalCallsAfterRecovery = await evaluate("window.__transport.approvalCalls");

    await evaluate('document.getElementById("cancel-button").click()');
    await new Promise((resolve) => setTimeout(resolve, 150));
    const retryIssued = await evaluate("window.__transport.cancelCalls === 2");
    let retryOwnership = null;
    let afterTerminal = null;
    if (retryIssued) {
      retryOwnership = await evaluate(`(() => ({
        cancelCalls: window.__transport.cancelCalls,
        activeCancelRequests: window.__transport.activeCancelRequests,
        maxActiveCancelRequests: window.__transport.maxActiveCancelRequests,
        panelHidden: document.getElementById("approval-panel").hidden,
        approveDisabled: document.getElementById("approve-button").disabled,
        rejectDisabled: document.getElementById("reject-button").disabled,
        cancelDisabled: document.getElementById("cancel-button").disabled,
      }))()`);
      await evaluate(`(() => {
        decideApproval(true);
        decideApproval(false);
        cancelLocalSession();
      })()`);
      await new Promise((resolve) => setTimeout(resolve, 100));
      retryOwnership.approvalCallsAfterBlockedAttempts = await evaluate("window.__transport.approvalCalls");
      retryOwnership.cancelCallsAfterBlockedAttempt = await evaluate("window.__transport.cancelCalls");
      await evaluate("window.__transport.secondCancelRelease()");
      await waitFor('uiState.localStatus === "cancelled"');
      const terminalRequestCount = await evaluate("window.__transport.requests");
      await evaluate(`(() => {
        cancelLocalSession();
        decideApproval(true);
      })()`);
      await new Promise((resolve) => setTimeout(resolve, 700));
      afterTerminal = await evaluate(`(() => ({
        localStatus: uiState.localStatus,
        cancelling: uiState.cancelling,
        panelHidden: document.getElementById("approval-panel").hidden,
        approveDisabled: document.getElementById("approve-button").disabled,
        rejectDisabled: document.getElementById("reject-button").disabled,
        cancelDisabled: document.getElementById("cancel-button").disabled,
        restartDisabled: document.getElementById("restart-button").disabled,
        terminalRequestDelta: window.__transport.requests - ${terminalRequestCount},
        cancelCalls: window.__transport.cancelCalls,
        approvalCalls: window.__transport.approvalCalls,
      }))()`);
    }
    cancelRecovery = {
      afterRecovery,
      approvalCallsAfterRecovery,
      retryIssued,
      retryOwnership,
      afterTerminal,
    };
  }

  process.stdout.write(JSON.stringify({
    viewports,
    focus: { approved: approvedFocus, rejected: rejectedFocus },
    ...(scope === "lifecycle" ? { race, transportFailures, terminalOnCreate } : {}),
    ...(scope === "cancel-recovery" ? { cancelRecovery } : {}),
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
