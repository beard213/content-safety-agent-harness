let selectedCaseId = null;

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

function renderJson(target, payload) {
  target.textContent = JSON.stringify(payload, null, 2);
}

function pct(value) {
  return `${Math.round(Number(value || 0) * 100)}%`;
}

async function loadCases() {
  const cases = await api("/api/cases");
  $("caseCount").textContent = String(cases.length);
  $("caseList").innerHTML = "";
  cases.forEach((item) => {
    const button = document.createElement("button");
    button.className = "case-card";
    button.innerHTML = `<strong>${item.case_id}</strong><span>${item.risk_type} · ${item.human_label}</span><p>${item.title}</p>`;
    button.onclick = async () => {
      selectedCaseId = item.case_id;
      $("runBtn").disabled = false;
      document.querySelectorAll(".case-card").forEach((node) => node.classList.remove("active"));
      button.classList.add("active");
      renderJson($("caseDetail"), await api(`/api/cases/${item.case_id}`));
    };
    $("caseList").appendChild(button);
  });
}

function renderEvaluation(result) {
  $("scoreBadge").textContent = `${Math.round(result.evaluation.score * 100)} / 100`;
  $("evaluation").innerHTML = `
    <div class="summary-card ${result.evaluation.passed ? "pass" : "fail"}">
      <strong>${result.evaluation.passed ? "PASS" : "NEEDS REVIEW"} · ${escapeHtml(result.trace.strategy || "rag_repair")}</strong>
      <p>${escapeHtml(result.report.summary)}</p>
    </div>
    <h3>Evidence</h3>
    <ul>${result.report.evidence.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    <h3>Checks</h3>
    <pre class="code">${JSON.stringify(result.evaluation.checks, null, 2)}</pre>
    <h3>Trace Steps</h3>
    <ol class="step-list">${result.trace.steps.map((step) => `
      <li>
        <strong>${escapeHtml(step.tool)}</strong>
        <span>${escapeHtml(step.status)} · ${Number(step.duration_ms || 0).toFixed(2)} ms</span>
        ${step.score ? `<em>score ${Math.round(step.score * 100)} / 100</em>` : ""}
        ${step.after_score ? `<em>repair ${Math.round(step.before_score * 100)} -> ${Math.round(step.after_score * 100)}</em>` : ""}
      </li>`).join("")}</ol>
  `;
}

async function runSelectedCase() {
  if (!selectedCaseId) return;
  $("evaluation").textContent = "Running...";
  const result = await api(`/api/run/${selectedCaseId}`, { method: "POST", body: "{}" });
  renderEvaluation(result);
  await loadTraces();
}

async function loadTraces() {
  const traces = await api("/api/traces");
  $("traceList").innerHTML = "";
  if (!traces.length) {
    $("traceList").innerHTML = `<div class="empty">No traces yet.</div>`;
    return;
  }
  traces.slice(0, 12).forEach((trace) => {
    const row = document.createElement("div");
    row.className = "trace-row";
    row.innerHTML = `<strong>${trace.case_id}</strong><span>${trace.trace_id}</span><em>${Math.round((trace.score || 0) * 100)} / 100</em>`;
    row.onclick = async () => {
      const result = await api(`/api/replay/${trace.trace_id}`, { method: "POST", body: "{}" });
      renderEvaluation(result);
      await loadTraces();
    };
    $("traceList").appendChild(row);
  });
}

async function runBenchmark() {
  $("benchmarkResult").textContent = "Running benchmark...";
  $("benchmarkCards").innerHTML = "";
  $("reportLink").textContent = "Generating report...";
  const result = await api("/api/benchmark", {
    method: "POST",
    body: JSON.stringify({ strategies: ["no_rag", "strict_rag", "rag_repair"] }),
  });
  renderBenchmarkCards(result);
  renderReportLink(result.report);
  renderJson($("benchmarkResult"), result);
  await loadTraces();
}

function renderReportLink(report) {
  if (!report || !report.html_path) {
    $("reportLink").textContent = "Benchmark report not generated.";
    return;
  }
  $("reportLink").innerHTML = `
    <strong>Report Artifact</strong>
    <a href="/reports/benchmark_latest.html" target="_blank" rel="noreferrer">Open HTML Report</a>
    <span>${escapeHtml(report.html_path)}</span>
  `;
}

function renderBenchmarkCards(result) {
  const strategies = result.strategy_results || [];
  $("benchmarkCards").innerHTML = `
    <article class="metric-card accent">
      <span>Best Strategy</span>
      <strong>${escapeHtml(result.best_strategy || result.strategy)}</strong>
      <p>uplift ${Number(result.score_uplift_vs_first_strategy || 0).toFixed(4)}</p>
    </article>
    ${strategies.map((item) => `
      <article class="metric-card">
        <span>${escapeHtml(item.strategy)}</span>
        <strong>${Number(item.average_score || 0).toFixed(4)}</strong>
        <p>pass ${pct(item.pass_rate)} · evidence ${pct(item.evidence_coverage_rate)} · repair ${pct(item.repair_activation_rate)}</p>
      </article>`).join("")}
  `;
}

$("runBtn").onclick = runSelectedCase;
$("benchmarkBtn").onclick = runBenchmark;
$("reloadTracesBtn").onclick = loadTraces;

loadCases().then(loadTraces).catch((error) => {
  $("caseDetail").textContent = error.message;
});
