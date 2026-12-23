const byId = id => document.getElementById(id);
const element = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
async function loadStatus() {
  const data = await api("/api/status");
  byId("mode").textContent = (data.mode === "demo" ? "Demo data" : "Live data") + " · " + (data.llm ? "LLM enabled" : "Local retrieval");
  byId("mode").textContent += data.langsmith ? " · LangSmith enabled" : " · Local tracing";
  byId("sources").replaceChildren(...["Gmail", "Notion", "Jira"].map(name => {
    const row = element("div", name, "source");
    row.append(element("small", data.sources.includes(name) ? (data.mode === "demo" ? "Demo" : "Connected") : "Not configured"));
    return row;
  }));
}
function displayTrace(result) {
  byId("trace").replaceChildren(...result.trace.map(step => {
    const box = element("div", undefined, "step");
    box.append(element("strong", step.stage), element("pre", typeof step.detail === "string" ? step.detail : JSON.stringify(step.detail, null, 2)));
    return box;
  }));
  byId("citations").replaceChildren(...result.citations.map(source => {
    const box = element("div", undefined, "citation");
    box.append(element("strong", source.title), element("p", source.source + " · " + source.id), element("p", source.text.slice(0, 250)));
    if (source.url.startsWith("https://")) {
      const link = element("a", "Open source ↗");
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      box.append(link);
    }
    return box;
  }));
  if (!result.citations.length) byId("citations").append(element("div", "No evidence returned.", "empty"));
}
byId("chat-form").addEventListener("submit", async event => {
  event.preventDefault();
  const question = byId("question").value.trim();
  if (!question || byId("send").disabled) return;
  byId("intro").classList.add("hidden");
  byId("messages").append(element("div", question, "bubble user"));
  const response = element("div", "Investigating…", "bubble assistant");
  byId("messages").append(response);
  byId("send").disabled = true;
  byId("question").value = "";
  try {
    const result = await api("/api/chat", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({question})});
    response.textContent = result.answer;
    displayTrace(result);
    if (result.approval) {
      const actions = element("div", undefined, "approval");
      const confirm = element("button", "Approve action", "approve");
      const cancel = element("button", "Cancel", "cancel");
      actions.append(confirm, cancel);
      response.append(actions);
      async function decide(approved) {
        confirm.disabled = cancel.disabled = true;
        try {
          const outcome = await api("/api/approvals/" + result.approval.id, {
            method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({approved})
          });
          actions.replaceChildren(element("p", outcome.message + (outcome.key ? " " + outcome.key : "")));
        } catch (error) {
          actions.replaceChildren(element("p", error.message, "error"));
        }
      }
      confirm.addEventListener("click", () => decide(true));
      cancel.addEventListener("click", () => decide(false));
    }
  } catch (error) {
    response.textContent = error.message;
    response.classList.add("error");
  } finally {
    byId("send").disabled = false;
  }
});
document.querySelectorAll("[data-prompt]").forEach(button => button.addEventListener("click", () => {
  byId("question").value = button.dataset.prompt;
  byId("chat-form").requestSubmit();
}));
async function showMemory() {
  const data = await api("/api/memory");
  const box = byId("memory-content");
  box.replaceChildren(element("h3", "Saved facts"));
  for (const fact of data.facts) box.append(element("p", fact));
  if (!data.facts.length) box.append(element("p", "No saved facts. Ask the assistant to remember something."));
  box.append(element("h3", "Recent questions"));
  for (const turn of data.recent) box.append(element("p", turn.question));
}
async function showMetrics() {
  const data = await api("/api/metrics");
  const box = byId("metric-content");
  const cards = element("div", undefined, "metric-cards");
  const average = data.length ? Math.round(data.reduce((sum, run) => sum + run.latency_ms, 0) / data.length) : 0;
  for (const [label, value] of [["Requests", data.length], ["Avg. latency", average + " ms"], ["Blocked requests", data.filter(r => r.status === "blocked").length], ["Validated citations", data.filter(r => r.citation_valid).length]]) {
    const card = element("div", label, "metric-card");
    card.append(element("strong", value));
    cards.append(card);
  }
  const wrap = element("div", undefined, "table-wrap");
  const table = element("table");
  const header = element("tr");
  for (const name of ["Status", "Latency", "Evidence", "Tokens", "Tool failures"]) header.append(element("th", name));
  table.append(header);
  for (const run of data) {
    const row = element("tr");
    for (const value of [run.status, run.latency_ms + " ms", run.retrieved, run.token_usage, run.tool_failures]) row.append(element("td", String(value)));
    table.append(row);
  }
  wrap.append(table);
  box.replaceChildren(cards, wrap);
}
document.querySelectorAll("[data-view]").forEach(button => button.addEventListener("click", async () => {
  const view = button.dataset.view;
  document.querySelectorAll(".nav").forEach(nav => nav.classList.toggle("active", nav === button));
  document.querySelectorAll(".view").forEach(section => section.classList.toggle("hidden", section.id !== view));
  byId("heading").textContent = {chat: "Research workspace", memory: "Memory", metrics: "Evaluation metrics"}[view];
  try {
    if (view === "memory") await showMemory();
    if (view === "metrics") await showMetrics();
  } catch (error) {
    byId(view === "memory" ? "memory-content" : "metric-content").textContent = error.message;
  }
}));
loadStatus().catch(error => { byId("mode").textContent = error.message; });
