"use strict";

const requestToken = document.querySelector('meta[name="safe-harness-token"]').content;
const DEMO_SCENARIO_IDS = [
  "test-repair",
  "policy-denial",
  "human-approval",
  "cross-session-memory",
  "max-steps",
];
const TERMINAL_STATUSES = new Set([
  "completed",
  "failed",
  "denied",
  "max_steps",
  "cancelled",
]);
const MAX_EVENT_TEXT = 8000;
const EVENT_LABELS = Object.freeze({
  run_started: "运行开始",
  memory_loaded: "记忆加载",
  decision: "LLM 决策",
  governance: "治理决策",
  tool_result: "工具反馈",
  approval_required: "需要审批",
  approval_approved: "审批通过",
  approval_rejected: "审批拒绝",
  finished: "执行完成",
  stopped: "执行停止",
  memory_saved: "记忆保存",
  cancelled: "执行取消",
});
const ACTION_LABELS = Object.freeze({
  run_tests: "运行测试",
  read_file: "读取文件",
  write_file: "写入文件",
  run_command: "运行命令",
  finish: "结束任务",
});
const STATUS_LABELS = Object.freeze({
  running: "运行中",
  awaiting_approval: "等待审批",
  completed: "已完成",
  failed: "失败",
  denied: "已拒绝",
  max_steps: "达到步骤上限",
  cancelled: "已取消",
  idle: "空闲",
});
const DECISION_LABELS = Object.freeze({
  allow: "允许执行",
  ask: "需要人工审批",
  deny: "拒绝执行",
});

const elements = {
  modeBadge: document.getElementById("mode-badge"),
  workspaceLabel: document.getElementById("workspace-label"),
  scenarioSelect: document.getElementById("scenario-select"),
  scenarioPurpose: document.getElementById("scenario-purpose"),
  sessionMode: document.getElementById("session-mode"),
  taskInput: document.getElementById("task-input"),
  maxSteps: document.getElementById("max-steps"),
  playbackSpeed: document.getElementById("playback-speed"),
  startButton: document.getElementById("start-button"),
  pauseButton: document.getElementById("pause-button"),
  nextButton: document.getElementById("next-button"),
  restartButton: document.getElementById("restart-button"),
  cancelButton: document.getElementById("cancel-button"),
  timeline: document.getElementById("timeline"),
  eventDetails: document.getElementById("event-details"),
  eventDetailsOutput: document.getElementById("event-details-output"),
  statusOutput: document.getElementById("status-output"),
  stateView: document.getElementById("state-view"),
  stateMark: document.querySelector("#state-view .state-mark"),
  stateHeading: document.getElementById("state-heading"),
  stateDescription: document.getElementById("state-description"),
  approvalPanel: document.getElementById("approval-panel"),
  approvalAction: document.getElementById("approval-action"),
  approvalTarget: document.getElementById("approval-target"),
  approvalConsequence: document.getElementById("approval-consequence"),
  approveButton: document.getElementById("approve-button"),
  rejectButton: document.getElementById("reject-button"),
  auditOutput: document.getElementById("audit-output"),
  exportButton: document.getElementById("export-button"),
  approvalDialog: document.getElementById("approval-dialog"),
  confirmationAction: document.getElementById("confirmation-action"),
  confirmationTarget: document.getElementById("confirmation-target"),
  confirmationConsequence: document.getElementById("confirmation-consequence"),
  approvalAck: document.getElementById("approval-ack"),
  approvalCancel: document.getElementById("approval-cancel"),
  approvalConfirm: document.getElementById("approval-confirm"),
};

const uiState = {
  mode: "demo",
  catalog: [],
  activeScenario: null,
  demoEvents: [],
  demoCursor: 0,
  demoPaused: false,
  demoAwaitingBranch: false,
  demoTimer: null,
  localSessionId: null,
  localStatus: null,
  lastSequence: 0,
  pendingApproval: null,
  pollTimer: null,
  localGeneration: 0,
  pollInFlight: false,
  pollController: null,
  actionController: null,
  connectionError: false,
  approvalSubmitting: false,
  cancelling: false,
  cancelRecoveryPending: false,
  auditEvents: [],
};

function boundedText(value) {
  if (value === undefined || value === null) return "";
  return String(value).slice(0, MAX_EVENT_TEXT);
}

function localizedLabel(labels, value) {
  const key = boundedText(value);
  return labels[key] || key;
}

function safeEventProjection(event) {
  const projection = {
    event: boundedText(event.event),
    step: Number.isInteger(event.step) ? event.step : null,
    action: boundedText(event.action),
    decision: boundedText(event.decision),
    summary: boundedText(event.summary),
    status: boundedText(event.status),
    target: boundedText(event.target),
    data: {},
  };
  if (event.data && typeof event.data === "object" && !Array.isArray(event.data)) {
    for (const [key, value] of Object.entries(event.data).slice(0, 32)) {
      if (["string", "number", "boolean"].includes(typeof value)) {
        projection.data[boundedText(key)] = typeof value === "string" ? boundedText(value) : value;
      } else if (Array.isArray(value)) {
        projection.data[boundedText(key)] = value.slice(0, 64).map((item) => boundedText(item));
      }
    }
  }
  return projection;
}

function clearElement(element) {
  while (element.firstChild) element.removeChild(element.firstChild);
}

function setStatus(message) {
  elements.statusOutput.textContent = message;
}

function focusRunStatus() {
  elements.statusOutput.focus();
}

function showState(kind, heading, description) {
  elements.stateView.hidden = false;
  elements.stateView.className = `state-view state-${kind}`;
  elements.stateMark.textContent = {
    loading: "…",
    empty: "空",
    error: "错误",
    connection_error: "连接",
    cancelled: "取消",
    max_steps: "上限",
  }[kind] || "状态";
  elements.stateHeading.textContent = heading;
  elements.stateDescription.textContent = description;
}

function hideState() {
  elements.stateView.hidden = true;
}

function requestHeaders(includeJson = false) {
  const headers = { "X-Safe-Harness-Token": requestToken };
  if (includeJson) headers["Content-Type"] = "application/json";
  return headers;
}

async function readJsonResponse(response) {
  let payload;
  try {
    payload = await response.json();
  } catch (error) {
    throw new Error("服务器返回了无效 JSON", { cause: error });
  }
  if (!response.ok) {
    const code = payload && payload.error && typeof payload.error.code === "string"
      ? payload.error.code
      : "request_failed";
    throw new Error(`请求失败：${code}`);
  }
  return payload;
}

async function detectMode() {
  try {
    const response = await fetch("api/v1/health", { cache: "no-store" });
    if (!response.ok) throw new Error("health unavailable");
    const payload = await response.json();
    if (!payload || payload.mode !== "local") throw new Error("unexpected health response");
    uiState.mode = "local";
    elements.modeBadge.textContent = "LOCAL LIVE MODE";
    elements.modeBadge.classList.add("local");
    await loadLocalConfig();
  } catch (error) {
    uiState.mode = "demo";
    elements.modeBadge.textContent = "DEMO MODE";
    elements.modeBadge.classList.remove("local");
    elements.workspaceLabel.textContent = "内置安全演示数据 · 不访问真实环境";
  }
  updateInputMode();
  return uiState.mode;
}

async function loadLocalConfig() {
  const response = await fetch("api/v1/config", {
    cache: "no-store",
    headers: requestHeaders(),
  });
  const config = await readJsonResponse(response);
  elements.workspaceLabel.textContent = boundedText(config.workspace_label) || "已授权本地工作区";
  if (Number.isInteger(config.max_steps_min)) elements.maxSteps.min = String(config.max_steps_min);
  if (Number.isInteger(config.max_steps_max)) elements.maxSteps.max = String(config.max_steps_max);
  const realOption = elements.sessionMode.querySelector('option[value="real"]');
  if (realOption) realOption.disabled = config.real_llm_configured !== true;
}

function validDemoCatalog(payload) {
  if (!payload || payload.version !== 1 || !Array.isArray(payload.scenarios)) return false;
  if (payload.scenarios.length !== DEMO_SCENARIO_IDS.length) return false;
  const ids = payload.scenarios.map((scenario) => scenario && scenario.id);
  if (new Set(ids).size !== DEMO_SCENARIO_IDS.length) return false;
  if (!DEMO_SCENARIO_IDS.every((id) => ids.includes(id))) return false;
  return payload.scenarios.every((scenario) => (
    typeof scenario.task === "string"
    && typeof scenario.purpose === "string"
    && typeof scenario.status === "string"
    && Array.isArray(scenario.events)
  ));
}

async function loadDemoCatalog() {
  elements.startButton.disabled = true;
  try {
    const response = await fetch("scenarios.json", { cache: "no-store" });
    if (!response.ok) throw new Error("scenario catalog unavailable");
    const payload = await response.json();
    if (!validDemoCatalog(payload)) throw new Error("scenario catalog failed validation");
    uiState.catalog = payload.scenarios;
    clearElement(elements.scenarioSelect);
    for (const scenario of uiState.catalog) {
      const option = document.createElement("option");
      option.value = scenario.id;
      option.textContent = `${scenario.id} · ${scenario.task}`;
      elements.scenarioSelect.appendChild(option);
    }
    elements.scenarioSelect.disabled = false;
    elements.startButton.disabled = false;
    updateScenarioCopy();
    return uiState.catalog;
  } catch (error) {
    uiState.catalog = [];
    elements.scenarioSelect.disabled = true;
    elements.startButton.disabled = true;
    setStatus("场景目录验证失败");
    showState("error", "无法加载安全场景", "未启动任何工具、LLM、写入或外部请求。请重试页面加载。");
    return [];
  }
}

function selectedScenario() {
  return uiState.catalog.find((scenario) => scenario.id === elements.scenarioSelect.value) || null;
}

function updateScenarioCopy() {
  const scenario = selectedScenario();
  elements.scenarioPurpose.textContent = scenario
    ? scenario.purpose
    : "DEMO MODE 不调用后端工具或 LLM。";
}

function updateInputMode() {
  const local = uiState.mode === "local";
  elements.sessionMode.disabled = !local;
  const real = local && elements.sessionMode.value === "real";
  elements.taskInput.disabled = !real;
  elements.maxSteps.disabled = !real;
  elements.playbackSpeed.disabled = local;
  elements.pauseButton.hidden = local;
  elements.nextButton.hidden = local;
}

function clearTimers() {
  if (uiState.demoTimer !== null) window.clearTimeout(uiState.demoTimer);
  if (uiState.pollTimer !== null) window.clearTimeout(uiState.pollTimer);
  uiState.demoTimer = null;
  uiState.pollTimer = null;
}

function abortRequest(controller) {
  if (controller) controller.abort();
}

function invalidateLocalRequests() {
  if (uiState.pollTimer !== null) window.clearTimeout(uiState.pollTimer);
  uiState.pollTimer = null;
  uiState.localGeneration += 1;
  abortRequest(uiState.pollController);
  abortRequest(uiState.actionController);
  uiState.pollController = null;
  uiState.actionController = null;
  uiState.pollInFlight = false;
  return uiState.localGeneration;
}

function isCurrentLocalRequest(generation, sessionId = null) {
  return uiState.mode === "local"
    && generation === uiState.localGeneration
    && (sessionId === null || sessionId === uiState.localSessionId);
}

function isAbortError(error) {
  return error && error.name === "AbortError";
}

function setApprovalControlsDisabled(disabled) {
  elements.approveButton.disabled = disabled;
  elements.rejectButton.disabled = disabled;
}

function scheduleLocalPoll(generation, sessionId, delay = 500) {
  if (!isCurrentLocalRequest(generation, sessionId) || TERMINAL_STATUSES.has(uiState.localStatus)) return;
  if (uiState.pollTimer !== null) window.clearTimeout(uiState.pollTimer);
  uiState.pollTimer = window.setTimeout(() => {
    uiState.pollTimer = null;
    pollLocalSession(generation, sessionId);
  }, delay);
}

function resumeLocalPolling() {
  const generation = uiState.localGeneration;
  const sessionId = uiState.localSessionId;
  if (!isCurrentLocalRequest(generation, sessionId) || TERMINAL_STATUSES.has(uiState.localStatus)) return;
  uiState.connectionError = false;
  elements.restartButton.textContent = "重新开始";
  elements.restartButton.disabled = true;
  setStatus("LOCAL LIVE MODE · 正在恢复会话同步");
  if (uiState.pollTimer !== null) window.clearTimeout(uiState.pollTimer);
  uiState.pollTimer = null;
  pollLocalSession(generation, sessionId);
}

function resetRunSurface() {
  clearTimers();
  clearElement(elements.timeline);
  elements.eventDetailsOutput.textContent = "尚未选择事件。";
  elements.eventDetails.open = false;
  uiState.auditEvents = [];
  uiState.pendingApproval = null;
  uiState.cancelling = false;
  uiState.cancelRecoveryPending = false;
  uiState.approvalSubmitting = false;
  setApprovalControlsDisabled(false);
  elements.approvalPanel.hidden = true;
  elements.auditOutput.textContent = "尚无可导出的事件。";
  elements.exportButton.disabled = true;
  elements.cancelButton.textContent = "取消执行";
}

function startDemo() {
  const scenario = selectedScenario();
  if (!scenario) return;
  invalidateLocalRequests();
  resetRunSurface();
  uiState.activeScenario = scenario;
  uiState.demoEvents = scenario.events;
  uiState.demoCursor = 0;
  uiState.demoPaused = false;
  uiState.demoAwaitingBranch = false;
  uiState.localSessionId = null;
  uiState.localStatus = null;
  elements.workspaceLabel.textContent = scenario.workspace_label;
  elements.pauseButton.textContent = "暂停";
  elements.pauseButton.disabled = false;
  elements.nextButton.disabled = false;
  elements.restartButton.disabled = false;
  elements.cancelButton.disabled = false;
  elements.startButton.disabled = true;
  showState("loading", "正在加载执行事件", "正在读取确定性安全演示数据；不会连接工具或 LLM。");
  setStatus(`DEMO · ${scenario.task}`);
  uiState.demoTimer = window.setTimeout(advanceDemo, 120);
}

function scheduleDemoAdvance() {
  if (uiState.demoPaused || uiState.demoAwaitingBranch) return;
  const delay = Number(elements.playbackSpeed.value) || 1200;
  uiState.demoTimer = window.setTimeout(advanceDemo, delay);
}

function advanceDemo() {
  if (!uiState.activeScenario || uiState.demoAwaitingBranch) return;
  if (uiState.demoTimer !== null) window.clearTimeout(uiState.demoTimer);
  uiState.demoTimer = null;
  if (uiState.demoCursor >= uiState.demoEvents.length) {
    if (uiState.activeScenario.id === "human-approval" && uiState.activeScenario.status === "awaiting_approval") {
      uiState.demoAwaitingBranch = true;
      uiState.demoPaused = true;
      showApproval({
        event: "approval_required",
        approval_id: "demo-human-approval",
        action: "run_command",
        target: "python --version",
      });
      setStatus("DEMO · 等待审批 · 需要人工决定");
      return;
    }
    finishDemo(uiState.activeScenario.status);
    return;
  }
  hideState();
  const event = uiState.demoEvents[uiState.demoCursor];
  uiState.demoCursor += 1;
  renderEvent(event, uiState.demoCursor);
  if (uiState.demoCursor >= uiState.demoEvents.length) {
    advanceDemo();
  } else {
    scheduleDemoAdvance();
  }
}

function finishDemo(status) {
  uiState.localStatus = status;
  elements.pauseButton.disabled = true;
  elements.nextButton.disabled = true;
  elements.cancelButton.disabled = true;
  elements.startButton.disabled = false;
  elements.restartButton.disabled = false;
  elements.approvalPanel.hidden = true;
  setTerminalView(status);
  updateAuditSummary(status);
}

function cancelDemo() {
  if (!uiState.activeScenario) return;
  clearTimers();
  uiState.demoPaused = true;
  uiState.demoAwaitingBranch = false;
  elements.approvalPanel.hidden = true;
  const cancellation = {
    event: "cancelled",
    status: "cancelled",
    step: uiState.demoCursor,
    summary: "用户取消了内存中的确定性演示；未应用补丁或外部副作用。",
  };
  renderEvent(cancellation, uiState.auditEvents.length + 1);
  finishDemo("cancelled");
}

async function startLocalSession() {
  if (uiState.mode !== "local") return;
  const mode = elements.sessionMode.value;
  let payload;
  if (mode === "real") {
    const task = elements.taskInput.value.trim();
    const maxSteps = Number(elements.maxSteps.value);
    const min = Number(elements.maxSteps.min);
    const max = Number(elements.maxSteps.max);
    if (!task || !Number.isInteger(maxSteps) || maxSteps < min || maxSteps > max) {
      setStatus("请输入任务，并使用有效的最大步骤数");
      return;
    }
    payload = { mode: "real", task, max_steps: maxSteps };
  } else {
    const scenario = selectedScenario();
    if (!scenario) return;
    payload = { mode: "scripted", scenario_id: scenario.id };
  }

  const generation = invalidateLocalRequests();
  resetRunSurface();
  uiState.localSessionId = null;
  uiState.localStatus = null;
  uiState.lastSequence = 0;
  uiState.connectionError = false;
  elements.startButton.disabled = true;
  elements.restartButton.disabled = true;
  elements.restartButton.textContent = "重新开始";
  elements.cancelButton.disabled = false;
  showState("loading", "正在启动本地会话", "仅连接当前回环服务器；治理和审批边界保持启用。");
  setStatus("LOCAL LIVE MODE · 正在创建受控会话");
  const controller = new AbortController();
  uiState.actionController = controller;
  try {
    const response = await fetch("api/v1/sessions", {
      method: "POST",
      headers: requestHeaders(true),
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    if (!isCurrentLocalRequest(generation)) return;
    const session = await readJsonResponse(response);
    if (!isCurrentLocalRequest(generation)) return;
    if (!session || typeof session.session_id !== "string" || typeof session.status !== "string") {
      throw new Error("服务器返回了无效会话视图");
    }
    uiState.localSessionId = session.session_id;
    elements.workspaceLabel.textContent = boundedText(session.workspace_label);
    handleSessionView(session, generation, session.session_id);
    if (isCurrentLocalRequest(generation, session.session_id) && !TERMINAL_STATUSES.has(uiState.localStatus)) {
      await pollLocalSession(generation, session.session_id);
    }
  } catch (error) {
    if (!isCurrentLocalRequest(generation) || isAbortError(error)) return;
    handleConnectionError(error, generation, null);
  } finally {
    if (uiState.actionController === controller) uiState.actionController = null;
  }
}

async function pollLocalSession(
  generation = uiState.localGeneration,
  expectedSessionId = uiState.localSessionId,
) {
  if (!isCurrentLocalRequest(generation, expectedSessionId)
      || !expectedSessionId
      || TERMINAL_STATUSES.has(uiState.localStatus)
      || uiState.pollInFlight) return;
  if (uiState.pollTimer !== null) window.clearTimeout(uiState.pollTimer);
  uiState.pollTimer = null;
  const sessionId = encodeURIComponent(expectedSessionId);
  const controller = new AbortController();
  uiState.pollController = controller;
  uiState.pollInFlight = true;
  try {
    const afterSequence = uiState.lastSequence;
    const eventsResponse = await fetch(
      `api/v1/sessions/${sessionId}/events?after=${afterSequence}`,
      { cache: "no-store", headers: requestHeaders(), signal: controller.signal },
    );
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    const eventPayload = await readJsonResponse(eventsResponse);
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    if (Array.isArray(eventPayload.events)) {
      for (const event of eventPayload.events) {
        if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
        if (!event || !Number.isInteger(event.sequence) || event.sequence <= uiState.lastSequence) continue;
        renderEvent(event, event.sequence);
        uiState.lastSequence = event.sequence;
      }
    }
    const sessionResponse = await fetch(`api/v1/sessions/${sessionId}`, {
      cache: "no-store",
      headers: requestHeaders(),
      signal: controller.signal,
    });
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    const session = await readJsonResponse(sessionResponse);
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    handleSessionView(session, generation, expectedSessionId);
  } catch (error) {
    if (!isCurrentLocalRequest(generation, expectedSessionId) || isAbortError(error)) return;
    handleConnectionError(error, generation, expectedSessionId);
  } finally {
    if (uiState.pollController === controller) {
      uiState.pollController = null;
      uiState.pollInFlight = false;
    }
  }
  scheduleLocalPoll(generation, expectedSessionId);
}

function handleSessionView(session, generation, expectedSessionId) {
  if (!isCurrentLocalRequest(generation, expectedSessionId)
      || !session
      || typeof session.status !== "string"
      || TERMINAL_STATUSES.has(uiState.localStatus)) return false;
  const nextStatus = boundedText(session.status);
  uiState.localStatus = nextStatus;
  uiState.connectionError = false;
  elements.restartButton.textContent = "重新开始";
  if (uiState.cancelRecoveryPending && !TERMINAL_STATUSES.has(nextStatus)) {
    uiState.cancelRecoveryPending = false;
    uiState.cancelling = false;
    elements.cancelButton.textContent = "重试取消";
  }
  const pending = session.status === "awaiting_approval"
    && session.pending_approval
    && session.pending_approval.event === "approval_required"
    ? session.pending_approval
    : null;
  if (pending && !uiState.cancelling && !uiState.approvalSubmitting) showApproval(pending);
  else {
    uiState.pendingApproval = null;
    elements.approvalPanel.hidden = true;
  }

  if (TERMINAL_STATUSES.has(uiState.localStatus)) {
    const terminalStatus = uiState.localStatus;
    invalidateLocalRequests();
    uiState.pendingApproval = null;
    uiState.cancelling = false;
    uiState.cancelRecoveryPending = false;
    uiState.approvalSubmitting = false;
    elements.approvalPanel.hidden = true;
    setApprovalControlsDisabled(true);
    elements.cancelButton.textContent = "取消执行";
    elements.cancelButton.disabled = true;
    elements.startButton.disabled = false;
    elements.restartButton.disabled = false;
    setTerminalView(terminalStatus);
  } else {
    setStatus(`LOCAL LIVE MODE · ${uiState.localStatus}`);
    elements.startButton.disabled = true;
    elements.restartButton.disabled = true;
    elements.cancelButton.disabled = uiState.cancelling;
    setApprovalControlsDisabled(uiState.cancelling || uiState.approvalSubmitting);
  }
  updateAuditSummary(uiState.localStatus);
  return true;
}

function showApproval(approval) {
  if (uiState.mode === "local" && (
    uiState.cancelling
    || uiState.approvalSubmitting
    || uiState.connectionError
    || TERMINAL_STATUSES.has(uiState.localStatus)
  )) return;
  uiState.pendingApproval = approval;
  const action = localizedLabel(ACTION_LABELS, approval.action) || "未命名操作";
  const target = boundedText(approval.target) || "未提供目标";
  const consequence = uiState.mode === "demo"
    ? "仅更新内存演示并记录决定；不访问真实环境。"
    : "继续当前受控本地会话；治理策略仍然生效。";
  elements.approvalAction.textContent = action;
  elements.approvalTarget.textContent = target;
  elements.approvalConsequence.textContent = consequence;
  elements.confirmationAction.textContent = action;
  elements.confirmationTarget.textContent = target;
  elements.confirmationConsequence.textContent = consequence;
  setApprovalControlsDisabled(false);
  elements.approvalPanel.hidden = false;
}

function openApprovalConfirmation() {
  if (!uiState.pendingApproval) return;
  elements.approvalAck.checked = false;
  elements.approvalConfirm.disabled = true;
  elements.approvalDialog.showModal();
  elements.approvalCancel.focus();
}

function closeApprovalConfirmation(returnFocus = true) {
  if (elements.approvalDialog.open) elements.approvalDialog.close("cancel");
  elements.approvalAck.checked = false;
  elements.approvalConfirm.disabled = true;
  if (returnFocus && !elements.approvalPanel.hidden) elements.approveButton.focus();
}

async function decideApproval(approved) {
  if (!uiState.pendingApproval
      || uiState.cancelling
      || uiState.approvalSubmitting
      || (uiState.mode === "local" && uiState.connectionError)
      || TERMINAL_STATUSES.has(uiState.localStatus)) return;
  const approval = uiState.pendingApproval;
  uiState.pendingApproval = null;
  elements.approvalPanel.hidden = true;
  setApprovalControlsDisabled(true);
  focusRunStatus();
  if (uiState.mode === "demo") {
    const branchName = approved ? "approve_events" : "reject_events";
    const statusName = approved ? "approve_status" : "reject_status";
    if (!Array.isArray(uiState.activeScenario[branchName])) {
      finishDemo("failed");
      return;
    }
    uiState.demoEvents = uiState.activeScenario[branchName];
    uiState.demoAwaitingBranch = false;
    uiState.demoPaused = false;
    uiState.activeScenario = { ...uiState.activeScenario, status: uiState.activeScenario[statusName] };
    setStatus(approved ? "DEMO · 审批已批准" : "DEMO · 审批已拒绝");
    advanceDemo();
    return;
  }

  if (!uiState.localSessionId) return;
  const expectedSessionId = uiState.localSessionId;
  const generation = invalidateLocalRequests();
  const sessionId = encodeURIComponent(expectedSessionId);
  const controller = new AbortController();
  uiState.actionController = controller;
  uiState.approvalSubmitting = true;
  try {
    const response = await fetch(`api/v1/sessions/${sessionId}/approval`, {
      method: "POST",
      headers: requestHeaders(true),
      body: JSON.stringify({ approval_id: approval.approval_id, approved: approved === true }),
      signal: controller.signal,
    });
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    const session = await readJsonResponse(response);
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    uiState.approvalSubmitting = false;
    handleSessionView(session, generation, expectedSessionId);
    if (isCurrentLocalRequest(generation, expectedSessionId) && !TERMINAL_STATUSES.has(uiState.localStatus)) {
      await pollLocalSession(generation, expectedSessionId);
    }
  } catch (error) {
    if (!isCurrentLocalRequest(generation, expectedSessionId) || isAbortError(error)) return;
    uiState.approvalSubmitting = false;
    handleConnectionError(error, generation, expectedSessionId);
    scheduleLocalPoll(generation, expectedSessionId);
  } finally {
    if (uiState.actionController === controller) uiState.actionController = null;
  }
}

async function cancelLocalSession() {
  if (!uiState.localSessionId || TERMINAL_STATUSES.has(uiState.localStatus) || uiState.cancelling) return;
  const expectedSessionId = uiState.localSessionId;
  const generation = invalidateLocalRequests();
  uiState.cancelling = true;
  uiState.cancelRecoveryPending = false;
  uiState.pendingApproval = null;
  elements.approvalPanel.hidden = true;
  setApprovalControlsDisabled(true);
  closeApprovalConfirmation(false);
  elements.cancelButton.textContent = "waiting for current step";
  elements.cancelButton.disabled = true;
  setStatus("LOCAL LIVE MODE · waiting for current step");
  focusRunStatus();
  const sessionId = encodeURIComponent(expectedSessionId);
  const controller = new AbortController();
  uiState.actionController = controller;
  try {
    const response = await fetch(`api/v1/sessions/${sessionId}/cancel`, {
      method: "POST",
      headers: requestHeaders(true),
      body: "{}",
      signal: controller.signal,
    });
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    const session = await readJsonResponse(response);
    if (!isCurrentLocalRequest(generation, expectedSessionId)) return;
    handleSessionView(session, generation, expectedSessionId);
    if (isCurrentLocalRequest(generation, expectedSessionId) && !TERMINAL_STATUSES.has(uiState.localStatus)) {
      await pollLocalSession(generation, expectedSessionId);
    }
  } catch (error) {
    if (!isCurrentLocalRequest(generation, expectedSessionId) || isAbortError(error)) return;
    uiState.cancelRecoveryPending = true;
    handleConnectionError(error, generation, expectedSessionId);
    scheduleLocalPoll(generation, expectedSessionId);
  } finally {
    if (uiState.actionController === controller) uiState.actionController = null;
  }
}

function eventPresentation(event) {
  if (event.event === "governance") {
    if (event.decision === "allow") return { className: "event-allow", label: "允许 ✓" };
    if (event.decision === "ask") return { className: "event-ask", label: "待审批 ?" };
    if (event.decision === "deny") return { className: "event-deny", label: "拒绝 ×" };
  }
  if (event.event === "approval_required") return { className: "event-ask", label: "待审批 ?" };
  if (event.event === "approval_approved") return { className: "event-allow", label: "允许 ✓" };
  if (event.event === "approval_rejected") return { className: "event-deny", label: "拒绝 ×" };
  if (event.event === "tool_result") {
    return event.ok === true
      ? { className: "event-pass", label: "通过 ✓" }
      : { className: "event-fail", label: "失败 ×" };
  }
  if (event.status === "completed") return { className: "event-pass", label: "通过 ✓" };
  if (["failed", "denied", "cancelled", "max_steps"].includes(event.status)) {
    return { className: "event-deny", label: `${localizedLabel(STATUS_LABELS, event.status)} ×` };
  }
  return { className: "event-neutral", label: "事件 ·" };
}

function renderEvent(rawEvent, sequence) {
  if (!rawEvent || typeof rawEvent !== "object") return;
  const event = safeEventProjection(rawEvent);
  const presentation = eventPresentation(rawEvent);
  const item = document.createElement("li");
  item.className = `timeline-event ${presentation.className}`;

  const node = document.createElement("span");
  node.className = "event-node";
  node.setAttribute("aria-hidden", "true");
  item.appendChild(node);

  const sequenceLabel = document.createElement("span");
  sequenceLabel.className = "event-sequence";
  sequenceLabel.textContent = `事件 ${String(sequence).padStart(2, "0")}`;
  item.appendChild(sequenceLabel);

  const card = document.createElement("article");
  card.className = "event-card";
  const topline = document.createElement("div");
  topline.className = "event-topline";
  const kind = document.createElement("span");
  kind.textContent = localizedLabel(EVENT_LABELS, event.event) || "未知事件";
  const status = document.createElement("span");
  status.className = "event-status";
  status.textContent = presentation.label;
  topline.append(kind, status);
  card.appendChild(topline);

  const title = document.createElement("h3");
  title.textContent = localizedLabel(ACTION_LABELS, event.action)
    || localizedLabel(STATUS_LABELS, event.status)
    || localizedLabel(EVENT_LABELS, event.event)
    || "事件";
  card.appendChild(title);
  const summary = document.createElement("p");
  summary.textContent = event.summary
    || localizedLabel(DECISION_LABELS, event.decision)
    || "已记录安全投影。";
  card.appendChild(summary);

  const details = document.createElement("details");
  const detailsSummary = document.createElement("summary");
  detailsSummary.textContent = "查看事件详情";
  const pre = document.createElement("pre");
  const serialized = JSON.stringify(event, null, 2).slice(0, MAX_EVENT_TEXT);
  pre.textContent = serialized;
  details.append(detailsSummary, pre);
  details.addEventListener("toggle", () => {
    if (details.open) elements.eventDetailsOutput.textContent = serialized;
  });
  card.appendChild(details);
  item.appendChild(card);
  elements.timeline.appendChild(item);
  elements.eventDetailsOutput.textContent = serialized;
  uiState.auditEvents.push(event);
  elements.exportButton.disabled = false;
  updateAuditSummary(uiState.localStatus || "running");
}

function setTerminalView(status) {
  const terminal = {
    completed: ["执行完成", "完整时间线已记录，可导出审计摘要。"],
    denied: ["危险操作已拒绝", "治理策略在工具执行前阻止了操作；没有外部副作用。"],
    max_steps: ["已达到步骤上限", "Harness 在配置边界停止；不会继续执行新的行动。"],
    failed: ["执行失败", "失败被限制在当前会话；错误输出保持安全且不含凭据或路径。"],
    cancelled: ["执行已取消", "未应用待审批补丁；当前步骤结束后没有继续行动或外部副作用。"],
  }[status] || ["执行已停止", "会话已进入终态。"];
  setStatus(terminal[0]);
  if (status === "completed") hideState();
  else showState(status === "cancelled" ? "cancelled" : status === "max_steps" ? "max_steps" : "error", terminal[0], terminal[1]);
}

function updateAuditSummary(status) {
  const modeLabel = uiState.mode === "local" ? "LOCAL LIVE MODE" : "DEMO MODE";
  elements.auditOutput.textContent = `${modeLabel}\nstatus: ${status || "idle"}\nevents: ${uiState.auditEvents.length}`;
}

async function exportAudit() {
  try {
    let audit;
    if (uiState.mode === "local" && uiState.localSessionId) {
      const sessionId = encodeURIComponent(uiState.localSessionId);
      const response = await fetch(`api/v1/sessions/${sessionId}/audit`, {
        cache: "no-store",
        headers: requestHeaders(),
      });
      audit = await readJsonResponse(response);
    } else {
      audit = {
        version: 1,
        mode: "demo",
        scenario_id: uiState.activeScenario ? uiState.activeScenario.id : null,
        status: uiState.localStatus || (uiState.activeScenario && uiState.activeScenario.status) || "idle",
        events: uiState.auditEvents,
        note: "安全虚构演示审计摘要；不含凭据、真实路径或外部响应。",
      };
    }
    const blob = new Blob([JSON.stringify(audit, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = uiState.mode === "local" ? "safe-harness-audit.json" : "safe-harness-demo-audit.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    elements.auditOutput.textContent = `${elements.auditOutput.textContent}\nexport: ready`;
  } catch (error) {
    setStatus("审计导出失败；未泄露会话数据");
  }
}

function handleConnectionError(error, generation, expectedSessionId) {
  if (!isCurrentLocalRequest(generation, expectedSessionId)) return false;
  uiState.connectionError = true;
  elements.approvalPanel.hidden = true;
  setApprovalControlsDisabled(true);
  setStatus("LOCAL LIVE MODE · 连接暂时中断");
  showState(
    "connection_error",
    "本地连接暂时中断",
    "当前 Harness 会话状态未知；未声明新的执行终态。页面将继续安全重试。",
  );
  if (expectedSessionId) {
    elements.startButton.disabled = true;
    elements.restartButton.textContent = "重试连接";
    elements.restartButton.disabled = false;
    elements.cancelButton.disabled = uiState.cancelling;
  } else {
    elements.startButton.disabled = false;
    elements.restartButton.textContent = "重新开始";
    elements.restartButton.disabled = true;
    elements.cancelButton.disabled = true;
  }
  updateAuditSummary(uiState.localStatus || "idle");
  return true;
}

function toggleDemoPause() {
  if (!uiState.activeScenario || uiState.demoAwaitingBranch) return;
  uiState.demoPaused = !uiState.demoPaused;
  elements.pauseButton.textContent = uiState.demoPaused ? "继续" : "暂停";
  if (uiState.demoPaused) {
    if (uiState.demoTimer !== null) window.clearTimeout(uiState.demoTimer);
    uiState.demoTimer = null;
    setStatus("DEMO · 已暂停，可逐事件检查");
  } else {
    setStatus("DEMO · 继续播放");
    scheduleDemoAdvance();
  }
}

function bindInteractions() {
  elements.scenarioSelect.addEventListener("change", updateScenarioCopy);
  elements.sessionMode.addEventListener("change", updateInputMode);
  elements.startButton.addEventListener("click", () => {
    if (uiState.mode === "demo") startDemo();
    else startLocalSession();
  });
  elements.pauseButton.addEventListener("click", toggleDemoPause);
  elements.nextButton.addEventListener("click", advanceDemo);
  elements.restartButton.addEventListener("click", () => {
    if (uiState.mode === "demo") startDemo();
    else if (uiState.connectionError && uiState.localSessionId) resumeLocalPolling();
    else startLocalSession();
  });
  elements.cancelButton.addEventListener("click", () => {
    if (uiState.mode === "demo") cancelDemo();
    else cancelLocalSession();
  });
  elements.approveButton.addEventListener("click", openApprovalConfirmation);
  elements.rejectButton.addEventListener("click", () => decideApproval(false));
  elements.exportButton.addEventListener("click", exportAudit);
  elements.approvalAck.addEventListener("change", () => {
    elements.approvalConfirm.disabled = !elements.approvalAck.checked;
  });
  elements.approvalCancel.addEventListener("click", () => closeApprovalConfirmation());
  elements.approvalConfirm.addEventListener("click", () => {
    if (!elements.approvalAck.checked) return;
    closeApprovalConfirmation(false);
    decideApproval(true);
  });
  elements.approvalDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeApprovalConfirmation();
  });
  elements.approvalDialog.addEventListener("keydown", (event) => {
    if (event.key !== "Tab") return;
    const focusable = [...elements.approvalDialog.querySelectorAll("button:not([disabled]), input:not([disabled])")];
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });
}

async function initialize() {
  bindInteractions();
  showState("loading", "正在检测运行模式", "只检查当前同源回环服务；不会调用工具或 LLM。");
  await detectMode();
  await loadDemoCatalog();
  if (uiState.catalog.length > 0) {
    showState("empty", "尚无执行事件", "开始后，受控行动和治理决策会按时间显示在这里。");
    setStatus("请选择场景并开始");
  }
}

initialize();
