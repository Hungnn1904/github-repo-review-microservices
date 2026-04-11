const gatewayBaseUrl = window.APP_CONFIG?.gatewayBaseUrl || "http://localhost:8080";

const repoUrlInput = document.getElementById("repoUrl");
const analyzeBtn = document.getElementById("analyzeBtn");
const scoreBand = document.getElementById("scoreBand");
const scoreRing = document.getElementById("scoreRing");
const scoreSummary = document.getElementById("scoreSummary");
const componentBreakdown = document.getElementById("componentBreakdown");
const signals = document.getElementById("signals");
const insights = document.getElementById("insights");
const activity = document.getElementById("activity");
const performanceTables = document.getElementById("performanceTables");
const history = document.getElementById("history");

function setRing(value) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0));
  scoreRing.style.background = `conic-gradient(#5fe3c2 ${clamped * 3.6}deg, rgba(255,255,255,0.08) 0deg)`;
  scoreRing.textContent = `${clamped}`;
}

function renderList(items, emptyText = "No data available.") {
  if (!items || !items.length) return `<div class="signal-item"><span>${emptyText}</span></div>`;
  return items.map((item) => `<div class="signal-item"><strong>${item.title}</strong><span>${item.value}</span></div>`).join("");
}

function renderKvList(items, emptyText = "No data available.") {
  if (!items || !items.length) return `<div class="signal-item"><span>${emptyText}</span></div>`;
  return items.map((item) => `
    <div class="signal-item">
      <strong>${item.title}</strong>
      <span>${item.value}</span>
      ${item.note ? `<div class="component-comment">${item.note}</div>` : ""}
    </div>
  `).join("");
}

function asNumber(value, digits = 2) {
  const num = Number(value);
  if (!Number.isFinite(num)) return "0";
  return num.toFixed(digits);
}

function renderMetricsTable(title, rows) {
  if (!rows || !rows.length) {
    return `<div class="table-card"><strong>${title}</strong><p class="summary">No data available.</p></div>`;
  }
  return `
    <div class="table-card">
      <strong>${title}</strong>
      <table class="metrics-table">
        <thead>
          <tr><th>Metric</th><th>Value</th></tr>
        </thead>
        <tbody>
          ${rows.map((row) => `<tr><td>${row.metric}</td><td>${row.value}</td></tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function renderBullets(title, items) {
  if (!items || !items.length) return `<div><strong>${title}</strong><ul><li>None</li></ul></div>`;
  return `<div><strong>${title}</strong><ul>${items.map((item) => `<li>${item}</li>`).join("")}</ul></div>`;
}

function scoreBandLabel(value) {
  if (value >= 85) return "excellent";
  if (value >= 70) return "strong";
  if (value >= 50) return "moderate";
  return "weak";
}

function criterionComment(key, rawScore, snapshot) {
  const repo = snapshot?.repo || {};
  const docs = snapshot?.documentation || {};
  const structure = snapshot?.structure || {};
  const activitySignals = snapshot?.activity || {};

  if (key === "documentation") {
    const readme = docs.readme_present ? "README available" : "README missing";
    const length = Number(docs.readme_length || 0);
    return `${readme}; readme length ${length} chars. Documentation quality is ${scoreBandLabel(rawScore)}.`;
  }
  if (key === "engineering") {
    const tests = structure.has_tests ? "tests detected" : "tests not detected";
    const ci = structure.has_ci ? "CI workflow detected" : "CI workflow not detected";
    const docker = structure.has_dockerfile ? "Dockerfile detected" : "Dockerfile not detected";
    return `${tests}, ${ci}, ${docker}. Engineering readiness is ${scoreBandLabel(rawScore)}.`;
  }
  if (key === "activity") {
    const commits = Number(activitySignals.commit_count_90d || 0);
    const contributors = Number(activitySignals.contributor_count || 0);
    const prs = Number(activitySignals.open_pull_requests || 0);
    return `${commits} commits (90d), ${contributors} contributors, ${prs} open PRs. Activity level is ${scoreBandLabel(rawScore)}.`;
  }
  if (key === "maintainability") {
    const issues = Number(repo.open_issues || 0);
    const closed = Number(repo.closed_issues || 0);
    const rate = Number(repo.issue_resolution_rate || 0) * 100;
    return `${issues} open issues, ${closed} closed issues, ${rate.toFixed(0)}% issue resolution rate. Maintainability outlook is ${scoreBandLabel(rawScore)}.`;
  }
  return `Criterion quality is ${scoreBandLabel(rawScore)}.`;
}

function computeComponentPoints(analysis) {
  const breakdown = analysis?.breakdown || {};
  const weights = analysis?.scoring_weights || {};
  const criteriaOrder = ["documentation", "engineering", "activity", "maintainability"];
  return criteriaOrder.map((key) => {
    const raw = Math.max(0, Math.min(100, Number(breakdown[key]) || 0));
    const weight = Number(weights[key]) || 0;
    const points = Math.round(raw * weight);
    return { key, raw, weight, points };
  });
}

function renderComponentBreakdown(analysis, snapshot) {
  if (!analysis) {
    componentBreakdown.innerHTML = `
      <strong>Detailed score breakdown</strong>
      <p class="summary">Run analysis to see component points and detailed comments.</p>
    `;
    return;
  }

  const labelMap = {
    documentation: "Documentation",
    engineering: "Engineering",
    activity: "Activity",
    maintainability: "Maintainability",
  };
  const rows = computeComponentPoints(analysis);
  const total = rows.reduce((sum, row) => sum + row.points, 0);
  const renderedRows = rows.map((row) => {
    const weightPct = Math.round((row.weight || 0) * 100);
    const comment = criterionComment(row.key, row.raw, snapshot);
    return `
      <div class="component-item">
        <div class="component-head">
          <strong>${labelMap[row.key]}</strong>
          <span>${row.points} pts</span>
        </div>
        <div class="component-meta">Raw ${row.raw}/100 · Weight ${weightPct}% · Contribution ${row.points} pts</div>
        <div class="component-comment">${comment}</div>
      </div>
    `;
  }).join("");

  const sumPoints = rows.reduce((sum, row) => sum + row.points, 0);
  componentBreakdown.innerHTML = `
    <strong>Detailed score breakdown</strong>
    <div class="component-total">Total score: ${total} = ${rows.map((r) => r.points).join(" + ")} = ${sumPoints}</div>
    <div class="component-list">${renderedRows}</div>
  `;
}

function renderBreakdownLoading() {
  componentBreakdown.innerHTML = `
    <strong>Detailed score breakdown</strong>
    <p class="summary">Analyzing repository and calculating component points...</p>
  `;
}

function renderBreakdownError(message) {
  componentBreakdown.innerHTML = `
    <strong>Detailed score breakdown</strong>
    <p class="summary">Cannot show detailed breakdown for this run.</p>
    <div class="component-item">
      <div class="component-comment">${message || "Unknown error"}</div>
    </div>
  `;
}

function renderPerformance(snapshot, analysis) {
  const fetchPerf = snapshot?.metadata?.performance || {};
  const analysisPerf = analysis?.performance || {};
  const fetchRows = [
    { metric: "Inspect duration", value: `${Math.round(Number(fetchPerf.inspect_duration_ms || 0))} ms` },
    { metric: "GitHub API calls", value: String(fetchPerf.github_api_calls ?? 0) },
    { metric: "GitHub API failures", value: String(fetchPerf.github_api_failures ?? 0) },
    { metric: "GitHub API total time", value: `${asNumber(fetchPerf.github_api_total_time_ms)} ms` },
    { metric: "GitHub API avg latency", value: `${asNumber(fetchPerf.github_api_avg_latency_ms)} ms` },
  ];
  const analyzeRows = [
    { metric: "Analyze duration", value: `${Math.round(Number(analysisPerf.analysis_duration_ms || 0))} ms` },
    { metric: "Provider", value: String(analysisPerf.provider || analysis?.generated_by || "heuristic") },
    { metric: "Cache hit", value: analysisPerf.cache_hit ? "Yes" : "No" },
    { metric: "Fallback reason", value: String(analysis?.fallback_reason || "None") },
    { metric: "Analyzed at", value: String(analysis?.analyzed_at || "Unknown") },
  ];

  performanceTables.innerHTML = [
    renderMetricsTable("Snapshot fetch performance", fetchRows),
    renderMetricsTable("Analysis performance", analyzeRows),
  ].join("");
}

function renderHistoryDetails(item) {
  const analysis = item?.analysis || {};
  const snapshot = item?.snapshot || {};
  const breakdown = analysis?.breakdown || {};
  const weights = analysis?.scoring_weights || {};
  const criteriaRows = ["documentation", "engineering", "activity", "maintainability"].map((key) => {
    const raw = Number(breakdown?.[key] || 0);
    const weightPct = Math.round((Number(weights?.[key] || 0)) * 100);
    const contribution = Math.round(raw * Number(weights?.[key] || 0));
    return { metric: key.charAt(0).toUpperCase() + key.slice(1), value: `Raw ${raw}/100 · Weight ${weightPct}% · ${contribution} pts` };
  });

  return `
    <div class="history-detail-grid">
      ${renderMetricsTable("Score breakdown", criteriaRows)}
      ${renderMetricsTable("Snapshot metrics", [
        { metric: "Commits (90d)", value: String(snapshot?.activity?.commit_count_90d ?? 0) },
        { metric: "Contributors", value: String(snapshot?.activity?.contributor_count ?? 0) },
        { metric: "PR merge rate", value: `${Math.round((snapshot?.activity?.pr_merge_rate ?? 0) * 100)}%` },
        { metric: "Stale PR ratio", value: `${Math.round((snapshot?.activity?.stale_open_pr_ratio ?? 0) * 100)}%` },
        { metric: "Issue resolution", value: `${Math.round((snapshot?.repo?.issue_resolution_rate ?? 0) * 100)}%` },
        { metric: "Open issues", value: String(snapshot?.repo?.open_issues ?? 0) },
      ])}
      ${renderMetricsTable("Run performance", [
        { metric: "Fetch duration", value: `${Math.round(Number(snapshot?.metadata?.performance?.inspect_duration_ms || 0))} ms` },
        { metric: "Analyze duration", value: `${Math.round(Number(analysis?.performance?.analysis_duration_ms || 0))} ms` },
        { metric: "Provider", value: String(analysis?.generated_by || "heuristic") },
        { metric: "Cache hit", value: analysis?.cache_hit ? "Yes" : "No" },
      ])}
      <div class="table-card history-list-card">
        <strong>Review details</strong>
        ${renderBullets("Strengths", analysis?.strengths || [])}
        ${renderBullets("Risks", analysis?.risks || [])}
        ${renderBullets("Recommendations", analysis?.recommendations || [])}
      </div>
    </div>
  `;
}

function renderHistory(items) {
  if (!items.length) {
    history.innerHTML = `<div class="history-item"><span>No saved reports yet.</span></div>`;
    return;
  }
  history.innerHTML = items.map((item) => `
    <div class="history-item">
      <div class="history-head">
        <div>
          <strong>#${item.id} · ${item.repo_url}</strong>
          <span>Score ${item.analysis?.overall_score ?? 0} · ${item.analysis?.generated_by ?? "heuristic"} · ${item.analysis?.rubric_version ?? "v2"} · ${item.created_at}</span>
        </div>
        <button class="history-toggle" data-report-id="${item.id}" type="button">Xem chi tiết</button>
      </div>
      ${item.analysis?.cache_hit ? `<span>Cache hit: yes</span>` : ""}
      ${item.analysis?.fallback_reason ? `<span>Fallback reason: ${item.analysis.fallback_reason}</span>` : ""}
      <div class="history-detail hidden" id="history-detail-${item.id}">
        ${renderHistoryDetails(item)}
      </div>
    </div>
  `).join("");
}

async function fetchJson(path, options = {}) {
  const response = await fetch(`${gatewayBaseUrl}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let detail = "";
    try {
      const payload = await response.json();
      detail = typeof payload?.detail === "string" ? payload.detail : JSON.stringify(payload);
    } catch {
      detail = await response.text();
    }

    const status = response.status;
    throw new Error(formatFriendlyError(status, detail));
  }
  return response.json();
}

function formatFriendlyError(status, detail = "") {
  const text = String(detail || "").toLowerCase();
  if (status === 400) return "Repository link is invalid. Please use format: https://github.com/owner/repo";
  if (status === 401) return "GitHub authentication failed on server. Please check GITHUB_TOKEN.";
  if (status === 403 || text.includes("private")) return "Cannot access this repository. It may be private or not visible to the current token.";
  if (status === 404) return "Repository not found or is private. Please verify owner/repo and access.";
  if (status === 429 || text.includes("rate limit")) return "GitHub API rate limit exceeded. Try again later or configure GITHUB_TOKEN.";
  if (status === 504 || text.includes("timeout")) return "Request timed out while contacting GitHub. Please try again.";
  if (status >= 500) return "Service is temporarily unavailable. Please retry in a moment.";
  return detail || `Request failed with ${status}`;
}

async function loadHistory() {
  const data = await fetchJson("/api/reports?limit=20");
  renderHistory(data.items || []);
}

async function runAnalysis() {
  const repoUrl = repoUrlInput.value.trim();
  if (!repoUrl) {
    alert("Enter a public GitHub repository URL first.");
    return;
  }
  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Analyzing...";
  scoreBand.textContent = "working";
  renderBreakdownLoading();
  try {
    const result = await fetchJson("/api/analyze", {
      method: "POST",
      body: JSON.stringify({ repo_url: repoUrl }),
    });
    const snapshot = result?.snapshot || result?.report?.snapshot || {};
    const analysis = result?.analysis || result?.report?.analysis || null;
    if (!analysis) {
      throw new Error("Analyzer response is missing detail breakdown data.");
    }
    setRing(analysis.overall_score ?? 0);
    const providerText = analysis.generated_by || "heuristic";
    scoreBand.textContent = analysis.cache_hit ? `${providerText} · cache` : providerText;
    const fallbackText = analysis.fallback_reason ? ` (fallback: ${analysis.fallback_reason})` : "";
    const rubricText = analysis.rubric_version ? ` [rubric ${analysis.rubric_version}]` : "";
    const extraText = analysis.cache_hit ? " [cache hit]" : "";
    scoreSummary.textContent = `${analysis.summary || "Analysis complete."}${rubricText}${fallbackText}${extraText}`;
    renderComponentBreakdown(analysis, snapshot);
    signals.innerHTML = [
      renderMetricsTable("Repository metrics", [
        { metric: "Repository", value: String(snapshot.repo.full_name || "Unknown") },
        { metric: "Primary language", value: String(snapshot.repo.primary_language || "Unknown") },
        { metric: "Stars / forks", value: `${snapshot.repo.stars ?? 0} / ${snapshot.repo.forks ?? 0}` },
        { metric: "Watchers", value: String(snapshot.repo.watchers ?? 0) },
        { metric: "Open issues", value: String(snapshot.repo.open_issues ?? 0) },
        { metric: "Issue resolution", value: `${Math.round((snapshot.repo.issue_resolution_rate ?? 0) * 100)}%` },
        { metric: "Releases", value: String(snapshot.repo.release_count ?? 0) },
        { metric: "Fork status", value: snapshot.repo.is_fork ? "Fork" : "Original repository" },
      ]),
      renderMetricsTable("Process quality metrics", [
        { metric: "PR merge rate", value: `${Math.round((snapshot.activity.pr_merge_rate ?? 0) * 100)}%` },
        { metric: "Stale open PR ratio", value: `${Math.round((snapshot.activity.stale_open_pr_ratio ?? 0) * 100)}%` },
        { metric: "Avg PR merge time", value: `${asNumber(snapshot.activity.avg_pr_merge_hours)} hours` },
        { metric: "Commit consistency", value: `${Math.round((snapshot.activity.commit_consistency ?? 0) * 100)}%` },
        { metric: "Contributor retention", value: `${Math.round((snapshot.activity.contributor_retention ?? 0) * 100)}%` },
        { metric: "Stale open issue ratio", value: `${Math.round((snapshot.repo.stale_open_issue_ratio ?? 0) * 100)}%` },
        { metric: "Bug label ratio", value: `${Math.round((snapshot.repo.bug_label_ratio ?? 0) * 100)}%` },
        { metric: "README sections score", value: String(snapshot.documentation.readme_sections_score ?? 0) },
      ]),
    ].join("");
    insights.innerHTML = `
      <div class="signal-item">
        <strong>Heuristic baseline</strong>
        <span>${analysis.score_band || scoreBandLabel(analysis.overall_score ?? 0)} · ${providerText}</span>
        <div class="component-comment">AI enriches the deterministic score with repo-specific context instead of re-scoring it.</div>
      </div>
      ${renderBullets("Strengths", analysis.strengths || [])}
      ${renderBullets("Risks", analysis.risks || [])}
      ${renderBullets("Recommendations", analysis.recommendations || [])}
      ${analysis.ai_notes?.length ? renderBullets("AI notes", analysis.ai_notes) : ""}
    `;
    activity.innerHTML = renderKvList([
      { title: "Commit count (90d)", value: String(snapshot.activity.commit_count_90d ?? 0) },
      { title: "Contributor count", value: String(snapshot.activity.contributor_count ?? 0) },
      { title: "Open pull requests", value: String(snapshot.activity.open_pull_requests ?? 0) },
      { title: "Recent commit authors", value: String((snapshot.activity.recent_commit_authors || []).length) },
      { title: "Latest commit", value: snapshot.activity.latest_commit_date || "Unknown" },
      { title: "Tests detected", value: snapshot.structure.has_tests ? "Yes" : "No" },
      { title: "Dockerfile detected", value: snapshot.structure.has_dockerfile ? "Yes" : "No" },
      { title: "CI workflow detected", value: snapshot.structure.has_ci ? "Yes" : "No" },
      { title: "Tree warning", value: snapshot.metadata?.tree_warning || "None" },
    ]);
    renderPerformance(snapshot, analysis);
    await loadHistory();
  } catch (error) {
    alert(`Analysis failed: ${error.message}`);
    scoreBand.textContent = "error";
    scoreSummary.textContent = error.message;
    renderBreakdownError(error.message);
    performanceTables.innerHTML = `<p class="summary">Cannot load performance metrics for this run.</p>`;
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze";
  }
}

analyzeBtn.addEventListener("click", runAnalysis);
history.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLElement)) return;
  if (!target.classList.contains("history-toggle")) return;

  const reportId = target.getAttribute("data-report-id");
  if (!reportId) return;
  const detail = document.getElementById(`history-detail-${reportId}`);
  if (!detail) return;

  const isHidden = detail.classList.contains("hidden");
  detail.classList.toggle("hidden", !isHidden);
  target.textContent = isHidden ? "Ẩn chi tiết" : "Xem chi tiết";
});
loadHistory().catch(() => undefined);
setRing(0);
renderComponentBreakdown(null, null);
performanceTables.innerHTML = `<p class="summary">Run analysis to view fetch and analyze timing metrics.</p>`;
scoreBand.textContent = "idle";
