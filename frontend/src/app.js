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
const history = document.getElementById("history");
const leftReport = document.getElementById("leftReport");
const rightReport = document.getElementById("rightReport");
const compareBtn = document.getElementById("compareBtn");
const compareOutput = document.getElementById("compareOutput");

function setRing(value) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0));
  scoreRing.style.background = `conic-gradient(#5fe3c2 ${clamped * 3.6}deg, rgba(255,255,255,0.08) 0deg)`;
  scoreRing.textContent = `${clamped}`;
}

function renderList(items, emptyText = "No data available.") {
  if (!items || !items.length) return `<div class="signal-item"><span>${emptyText}</span></div>`;
  return items.map((item) => `<div class="signal-item"><strong>${item.title}</strong><span>${item.value}</span></div>`).join("");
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
    return `${issues} open issues reported. Maintainability outlook is ${scoreBandLabel(rawScore)}.`;
  }
  return `Criterion quality is ${scoreBandLabel(rawScore)}.`;
}

function computeComponentPoints(analysis) {
  const breakdown = analysis?.breakdown || {};
  const weights = analysis?.scoring_weights || {};
  const criteriaOrder = ["documentation", "engineering", "activity", "maintainability"];
  const total = Math.max(0, Math.min(100, Number(analysis?.overall_score) || 0));

  const rows = criteriaOrder.map((key) => {
    const raw = Math.max(0, Math.min(100, Number(breakdown[key]) || 0));
    const weight = Number(weights[key]) || 0;
    const weighted = raw * weight;
    const base = Math.floor(weighted);
    const fraction = weighted - base;
    return { key, raw, weight, weighted, base, fraction, points: base };
  });

  let delta = total - rows.reduce((sum, row) => sum + row.points, 0);
  if (delta > 0) {
    const byFractionDesc = [...rows].sort((a, b) => b.fraction - a.fraction);
    let index = 0;
    while (delta > 0 && byFractionDesc.length) {
      byFractionDesc[index % byFractionDesc.length].points += 1;
      delta -= 1;
      index += 1;
    }
  } else if (delta < 0) {
    const byPointsDesc = [...rows].sort((a, b) => b.points - a.points);
    let index = 0;
    while (delta < 0 && byPointsDesc.length) {
      const row = byPointsDesc[index % byPointsDesc.length];
      if (row.points > 0) {
        row.points -= 1;
        delta += 1;
      }
      index += 1;
      if (index > 1000) break;
    }
  }

  return rows;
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
  const total = Number(analysis.overall_score) || 0;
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

function updateReportSelectors(items) {
  const options = items.map((item) => `<option value="${item.id}">#${item.id} ${item.repo_url}</option>`).join("");
  leftReport.innerHTML = options;
  rightReport.innerHTML = options;
}

function renderHistory(items) {
  if (!items.length) {
    history.innerHTML = `<div class="history-item"><span>No saved reports yet.</span></div>`;
    return;
  }
  history.innerHTML = items.map((item) => `
    <div class="history-item">
      <strong>#${item.id} · ${item.repo_url}</strong>
      <span>Score ${item.analysis?.overall_score ?? 0} · ${item.analysis?.generated_by ?? "heuristic"} · ${item.analysis?.rubric_version ?? "v2"} · ${item.created_at}</span>
      ${item.analysis?.fallback_reason ? `<span>Fallback reason: ${item.analysis.fallback_reason}</span>` : ""}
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
  updateReportSelectors(data.items || []);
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
    scoreBand.textContent = analysis.score_band || analysis.generated_by || "done";
    const fallbackText = analysis.fallback_reason ? ` (fallback: ${analysis.fallback_reason})` : "";
    const rubricText = analysis.rubric_version ? ` [rubric ${analysis.rubric_version}]` : "";
    scoreSummary.textContent = `${analysis.summary || "Analysis complete."}${rubricText}${fallbackText}`;
    renderComponentBreakdown(analysis, snapshot);
    signals.innerHTML = renderList([
      { title: "Repository", value: snapshot.repo.full_name },
      { title: "Primary language", value: snapshot.repo.primary_language || "Unknown" },
      { title: "Stars / forks", value: `${snapshot.repo.stars} / ${snapshot.repo.forks}` },
      { title: "Open issues", value: `${snapshot.repo.open_issues}` },
      { title: "Top-level folders", value: `${snapshot.structure.top_level_paths.join(", ") || "None detected"}` },
    ]);
    insights.innerHTML = `
      ${renderBullets("Strengths", analysis.strengths || [])}
      ${renderBullets("Risks", analysis.risks || [])}
      ${renderBullets("Recommendations", analysis.recommendations || [])}
    `;
    activity.innerHTML = renderList([
      { title: "Commit count (90d)", value: String(snapshot.activity.commit_count_90d ?? 0) },
      { title: "Contributor count", value: String(snapshot.activity.contributor_count ?? 0) },
      { title: "Open pull requests", value: String(snapshot.activity.open_pull_requests ?? 0) },
      { title: "Tests detected", value: snapshot.structure.has_tests ? "Yes" : "No" },
      { title: "Dockerfile detected", value: snapshot.structure.has_dockerfile ? "Yes" : "No" },
      { title: "CI workflow detected", value: snapshot.structure.has_ci ? "Yes" : "No" },
    ]);
    await loadHistory();
  } catch (error) {
    alert(`Analysis failed: ${error.message}`);
    scoreBand.textContent = "error";
    scoreSummary.textContent = error.message;
    renderBreakdownError(error.message);
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze";
  }
}

async function compareReports() {
  const left = leftReport.value;
  const right = rightReport.value;
  if (!left || !right) {
    return;
  }
  const data = await fetchJson(`/api/reports/compare?left=${left}&right=${right}`);
  const leftName = data.left?.snapshot?.repo?.full_name || data.left?.repo_url || `#${left}`;
  const rightName = data.right?.snapshot?.repo?.full_name || data.right?.repo_url || `#${right}`;
  const leftScore = Number(data.left?.analysis?.overall_score ?? 0);
  const rightScore = Number(data.right?.analysis?.overall_score ?? 0);
  const deltaScore = Number(data.delta?.overall_score ?? 0);
  const deltaCommits = Number(data.delta?.commit_count_90d ?? 0);
  const deltaContributors = Number(data.delta?.contributor_count ?? 0);

  const sign = (n) => (n > 0 ? `+${n}` : `${n}`);

  compareOutput.textContent = [
    `Left  (#${data.left?.id ?? left}): ${leftName} | Score ${leftScore}`,
    `Right (#${data.right?.id ?? right}): ${rightName} | Score ${rightScore}`,
    "",
    "Delta formula: right - left",
    `Score delta: ${sign(deltaScore)}`,
    `Commit(90d) delta: ${sign(deltaCommits)}`,
    `Contributor delta: ${sign(deltaContributors)}`,
  ].join("\n");
}

analyzeBtn.addEventListener("click", runAnalysis);
compareBtn.addEventListener("click", compareReports);
loadHistory().catch(() => undefined);
setRing(0);
renderComponentBreakdown(null, null);
