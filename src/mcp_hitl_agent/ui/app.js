const state = {
  examples: [],
  currentThreadId: null,
  currentResponse: null,
};

function byId(id) {
  return document.getElementById(id);
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `HTTP ${response.status}`);
  }
  return response.json();
}

function setJson(id, value) {
  byId(id).textContent = value ? JSON.stringify(value, null, 2) : "";
}

function updateSummary(response) {
  const card = byId("summaryCard");
  if (!response) {
    card.className = "summary-card empty";
    card.textContent = "Run a prompt to inspect the workflow.";
    return;
  }
  card.className = "summary-card";
  card.innerHTML = `
    <span class="pill">${response.phase}</span>
    <h3>${response.intent || "workflow"}</h3>
    <p>${response.final_response || "No final response yet."}</p>
    <p><strong>Retries:</strong> ${response.retry_count ?? 0}</p>
    <p><strong>Reflection notes:</strong> ${(response.reflection_notes || []).join(" | ") || "none"}</p>
  `;
}

function updateReviewCard(response) {
  const card = byId("reviewCard");
  const approveBtn = byId("approveBtn");
  const rejectBtn = byId("rejectBtn");
  if (!response || response.phase !== "needs_human" || !response.review_packet) {
    card.className = "summary-card empty";
    card.textContent = "No pending approval.";
    approveBtn.disabled = true;
    rejectBtn.disabled = true;
    return;
  }

  const packet = response.review_packet;
  card.className = "summary-card";
  card.innerHTML = `
    <span class="pill">needs_human</span>
    <h3>${packet.tool}</h3>
    <p>${response.final_response}</p>
    <p><strong>Reason:</strong> ${packet.reason}</p>
    <p><strong>Arguments:</strong> ${JSON.stringify(packet.arguments)}</p>
  `;
  approveBtn.disabled = false;
  rejectBtn.disabled = false;
}

async function refreshState() {
  const threadId = byId("threadId").value.trim();
  if (!threadId) {
    return;
  }
  try {
    const response = await fetchJson(`/agent/state/${encodeURIComponent(threadId)}`);
    state.currentThreadId = threadId;
    state.currentResponse = response;
    byId("phaseView").value = response.phase || "unknown";
    setJson("stateJson", response);
    setJson("responseJson", response);
    updateSummary(response);
    updateReviewCard(response);
  } catch (error) {
    updateSummary({
      phase: "error",
      intent: "state_refresh",
      final_response: error.message,
      retry_count: 0,
      reflection_notes: [],
    });
  }
}

async function runAgent() {
  const threadId = byId("threadId").value.trim() || `demo-${Date.now()}`;
  const userInput = byId("prompt").value;
  byId("threadId").value = threadId;
  const response = await fetchJson("/agent/run", {
    method: "POST",
    body: JSON.stringify({ thread_id: threadId, user_input: userInput }),
  });
  state.currentThreadId = threadId;
  state.currentResponse = response;
  byId("phaseView").value = response.phase || "unknown";
  setJson("responseJson", response);
  setJson("stateJson", response);
  updateSummary(response);
  updateReviewCard(response);
}

async function sendApproval(decision) {
  const threadId = byId("threadId").value.trim();
  const response = await fetchJson("/agent/approval", {
    method: "POST",
    body: JSON.stringify({ thread_id: threadId, decision }),
  });
  state.currentResponse = response;
  byId("phaseView").value = response.phase || "unknown";
  setJson("responseJson", response);
  setJson("stateJson", response);
  updateSummary(response);
  updateReviewCard(response);
}

async function loadExamples() {
  state.examples = await fetchJson("/agent/examples");
  const select = byId("exampleSelect");
  select.innerHTML = "";
  for (const item of state.examples) {
    const option = document.createElement("option");
    option.value = item.prompt;
    option.textContent = item.label;
    select.appendChild(option);
  }
}

function loadSelectedExample() {
  const prompt = byId("exampleSelect").value;
  byId("prompt").value = prompt;
}

async function init() {
  await loadExamples();
  loadSelectedExample();
  byId("loadExampleBtn").addEventListener("click", loadSelectedExample);
  byId("exampleSelect").addEventListener("change", loadSelectedExample);
  byId("runBtn").addEventListener("click", runAgent);
  byId("refreshBtn").addEventListener("click", refreshState);
  byId("approveBtn").addEventListener("click", () => sendApproval("approve"));
  byId("rejectBtn").addEventListener("click", () => sendApproval("reject"));
}

init().catch((error) => {
  updateSummary({
    phase: "error",
    intent: "ui_init",
    final_response: error.message,
    retry_count: 0,
    reflection_notes: [],
  });
});
