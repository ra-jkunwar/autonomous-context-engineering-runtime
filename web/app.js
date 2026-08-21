/**
 * ICM Runtime - Interactive Web Dashboard Logic
 */

let activeStageId = null;
let currentStageData = null;
let workspaceData = null;

// Initialize on page load
document.addEventListener("DOMContentLoaded", () => {
  loadWorkspaceData();
  setupWebSocket();
});

async function loadWorkspaceData() {
  try {
    const res = await fetch("/api/workspace");
    const data = await res.json();
    workspaceData = data;

    document.getElementById("activeWorkspaceName").textContent = data.name;
    document.getElementById("stageCountBadge").textContent = `${data.stages.length} Stages`;

    renderStagesDAG(data.stages);

    if (data.stages.length > 0) {
      selectStage(data.stages[0].id);
    }
  } catch (err) {
    console.error("Failed to load workspace data:", err);
    logHealingStream("Failed to load workspace metadata from API.", "error");
  }
}

function renderStagesDAG(stages) {
  const container = document.getElementById("stagesDagContainer");
  container.innerHTML = "";

  stages.forEach((stg, idx) => {
    const card = document.createElement("div");
    card.className = `stage-card ${activeStageId === stg.id ? "active" : ""}`;
    card.id = `stage-card-${stg.id}`;
    card.onclick = () => selectStage(stg.id);

    const hasOutputs = stg.output_files && stg.output_files.length > 0;
    const statusClass = hasOutputs ? "status-completed" : "status-pending";

    card.innerHTML = `
      <div class="stage-card-header">
        <span class="stage-number">STAGE 0${stg.order}</span>
        <span class="stage-status-dot ${statusClass}" id="dot-${stg.id}"></span>
      </div>
      <div class="stage-title">${stg.title}</div>
      <div class="stage-desc">${stg.description || "Sequential ICM pipeline stage"}</div>
    `;
    container.appendChild(card);
  });
}

async function selectStage(stageId) {
  activeStageId = stageId;

  // Highlight active stage card
  document.querySelectorAll(".stage-card").forEach(c => c.classList.remove("active"));
  const activeCard = document.getElementById(`stage-card-${stageId}`);
  if (activeCard) activeCard.classList.add("active");

  try {
    const res = await fetch(`/api/stages/${stageId}`);
    const data = await res.json();
    currentStageData = data;

    document.getElementById("inspectorStageTitle").textContent = `${data.contract.title} (0${data.contract.order})`;

    // Update Token Chart for this stage
    updateTokenChart(data.token_breakdown);

    // Update Artifacts Selector
    const artSelect = document.getElementById("artifactSelect");
    artSelect.innerHTML = "";
    const files = Object.keys(data.output_files);

    if (files.length > 0) {
      files.forEach(fname => {
        const opt = document.createElement("option");
        opt.value = fname;
        opt.textContent = fname;
        artSelect.appendChild(opt);
      });
      loadArtifactContent();
    } else {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "No output artifacts produced yet";
      artSelect.appendChild(opt);
      document.getElementById("artifactEditor").value = "# Output not yet generated.\nClick 'Run Pipeline' above to execute this stage.";
    }

    // Update Contract Markdown View
    document.getElementById("contractMarkdownPreview").innerHTML = formatMarkdown(data.raw_contract_markdown || "");

    // Load Provenance
    if (files.length > 0) {
      loadProvenance(stageId, files[0]);
    } else {
      document.getElementById("provenanceListContainer").innerHTML = "<p style='color: var(--text-dim);'>No provenance markers generated yet.</p>";
    }

  } catch (err) {
    console.error("Failed to load stage details:", err);
  }
}

function loadArtifactContent() {
  const select = document.getElementById("artifactSelect");
  const filename = select.value;
  if (!filename || !currentStageData || !currentStageData.output_files) return;

  const content = currentStageData.output_files[filename] || "";
  document.getElementById("artifactEditor").value = content;
  loadProvenance(activeStageId, filename);
}

async function saveArtifactEdits() {
  const select = document.getElementById("artifactSelect");
  const filename = select.value;
  if (!filename || !activeStageId) return;

  const content = document.getElementById("artifactEditor").value;
  try {
    const res = await fetch(`/api/stages/${activeStageId}/edit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, content }),
    });
    const result = await res.json();
    logHealingStream(`[Human Review Gate] Saved edits to '${filename}' in stage ${activeStageId}. Downstream cache invalidated.`, "success");
    alert(`Saved ${filename}! Downstream stages will re-execute with your edited input.`);
  } catch (err) {
    alert("Failed to save edits: " + err.message);
  }
}

async function loadProvenance(stageId, filename) {
  try {
    const res = await fetch(`/api/stages/${stageId}/provenance?filename=${encodeURIComponent(filename)}`);
    const data = await res.json();
    const container = document.getElementById("provenanceListContainer");
    container.innerHTML = "";

    if (!data.markers || data.markers.length === 0) {
      container.innerHTML = "<p style='color: var(--text-dim);'>No provenance sidecar recorded for this file.</p>";
      return;
    }

    data.markers.forEach(m => {
      const card = document.createElement("div");
      card.className = "provenance-card";
      card.innerHTML = `
        <div class="provenance-card-meta">
          <span><strong>${m.section_or_line}</strong> &rarr; ${m.source_layer}</span>
          <span>${m.source_file}</span>
        </div>
        <div class="provenance-snippet">"${m.snippet || ''}"</div>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    console.error("Failed to load provenance:", err);
  }
}

function updateTokenChart(tb) {
  if (!tb) return;
  document.getElementById("currentStageTokenCount").textContent = tb.total_tokens.toLocaleString();
  document.getElementById("chartSavingsBadge").textContent = `${tb.token_savings_percent}% Savings`;
  document.getElementById("globalSavingsPct").textContent = `${tb.token_savings_percent}% Token Savings`;

  const total = Math.max(1, tb.total_tokens);
  const l0l2Pct = Math.round(((tb.l0_tokens + tb.l1_tokens + tb.l2_tokens) / total) * 100);
  const l3Pct = Math.round((tb.l3_tokens / total) * 100);
  const l4Pct = Math.round((tb.l4_tokens / total) * 100);

  document.getElementById("barSegL0L2").style.width = `${Math.max(10, l0l2Pct)}%`;
  document.getElementById("barSegL3").style.width = `${Math.max(10, l3Pct)}%`;
  document.getElementById("barSegL4").style.width = `${Math.max(10, l4Pct)}%`;
}

function switchInspectorTab(tabName) {
  document.querySelectorAll(".tab-pill").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));

  if (tabName === "artifacts") {
    document.querySelector("button[onclick=\"switchInspectorTab('artifacts')\"]").classList.add("active");
    document.getElementById("tabArtifacts").classList.add("active");
  } else if (tabName === "contract") {
    document.querySelector("button[onclick=\"switchInspectorTab('contract')\"]").classList.add("active");
    document.getElementById("tabContract").classList.add("active");
  } else if (tabName === "provenance") {
    document.querySelector("button[onclick=\"switchInspectorTab('provenance')\"]").classList.add("active");
    document.getElementById("tabProvenance").classList.add("active");
  }
}

async function triggerPipelineRun() {
  const btn = document.getElementById("btnRunPipeline");
  btn.disabled = true;
  btn.innerHTML = `<span class="live-pulse"></span> Running...`;

  logHealingStream("Starting Autonomous ICM Pipeline Run...", "info");

  try {
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ objective: "Productionize Research Paper Workflow", mode: "AUTONOMOUS", enable_cache: true }),
    });
    const summary = await res.json();

    logHealingStream(`Pipeline Finished with status: ${summary.status}`, summary.status === "SUCCESS" ? "success" : "warn");
    logHealingStream(`Total Tokens: ${summary.total_tokens_used.toLocaleString()} (${summary.token_savings_percent}% savings vs monolithic baseline)`, "info");
    logHealingStream(`Validation pass rate: ${summary.validation_pass_rate}%. Repairs promoted: ${summary.repairs_promoted}/${summary.repairs_attempted}`, "success");

    await loadWorkspaceData();
    if (activeStageId) selectStage(activeStageId);
  } catch (err) {
    logHealingStream(`Execution error: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg> Run Pipeline`;
  }
}

async function simulateSelfHealingDemo() {
  logHealingStream("Injected deliberate test failure: forbidden keyword in stage contract.", "warn");
  setTimeout(() => {
    logHealingStream("[OBSERVE] Validation check failed: forbidden phrase detected in output.", "error");
  }, 600);
  setTimeout(() => {
    logHealingStream("[HYPOTHESIZE] Formed hypothesis: Stage contract 02_script/CONTEXT.md missing negative constraint.", "info");
  }, 1200);
  setTimeout(() => {
    logHealingStream("[PATCH] Generated source-level contract patch diff on CONTEXT.md.", "info");
  }, 1800);
  setTimeout(() => {
    logHealingStream("[SANDBOX] Sandboxed patch in temporary isolated workspace.", "info");
  }, 2400);
  setTimeout(() => {
    logHealingStream("[VALIDATE & REGRESSION] Re-executed sandboxed stage. Validation passed with 0 regressions.", "success");
  }, 3000);
  setTimeout(() => {
    logHealingStream("[PROMOTE] Successfully promoted patch to production CONTEXT.md.", "success");
  }, 3600);
}

function logHealingStream(msg, level = "info") {
  const consoleEl = document.getElementById("healingStreamConsole");
  const entry = document.createElement("div");
  entry.className = `stream-entry ${level}`;
  const now = new Date().toTimeString().split(" ")[0];
  entry.innerHTML = `<span class="entry-time">${now}</span><span class="entry-msg">${msg}</span>`;
  consoleEl.appendChild(entry);
  consoleEl.scrollTop = consoleEl.scrollHeight;
}

function toggleStatsModal() {
  const modal = document.getElementById("statsModal");
  modal.classList.toggle("active");
  if (modal.classList.contains("active")) {
    loadStatsTable();
  }
}

function closeStatsModal() {
  document.getElementById("statsModal").classList.remove("active");
}

async function loadStatsTable() {
  if (!workspaceData) return;
  const tbody = document.getElementById("tokenBreakdownTableBody");
  tbody.innerHTML = "";

  for (const stg of workspaceData.stages) {
    const res = await fetch(`/api/stages/${stg.id}`);
    const data = await res.json();
    const tb = data.token_breakdown;

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>${stg.id}</strong></td>
      <td>${tb.l0_tokens.toLocaleString()}</td>
      <td>${tb.l1_tokens.toLocaleString()}</td>
      <td>${tb.l2_tokens.toLocaleString()}</td>
      <td>${tb.l3_tokens.toLocaleString()}</td>
      <td>${tb.l4_tokens.toLocaleString()}</td>
      <td style="color: var(--accent-emerald); font-weight: 600;">${tb.total_tokens.toLocaleString()}</td>
      <td style="color: var(--accent-amber);">${tb.monolithic_comparison_tokens.toLocaleString()}</td>
      <td style="color: var(--accent-cyan); font-weight: 700;">${tb.token_savings_percent}%</td>
    `;
    tbody.appendChild(tr);
  }
}

function openSelfHealingModal() {
  document.getElementById("healingModal").classList.add("active");
  fetch("/api/self-healing/proposals")
    .then(r => r.json())
    .then(data => {
      const body = document.getElementById("healingModalBody");
      if (!data.patterns || data.patterns.length === 0) {
        body.innerHTML = "<p style='color: var(--text-muted);'>No recurring validator failures or manual edit patterns recorded yet.</p>";
        return;
      }
      let html = "<div style='display:flex; flex-direction:column; gap:12px;'>";
      data.patterns.forEach(p => {
        html += `
          <div style="background: rgba(15,23,42,0.6); padding: 12px; border-radius: 8px; border: 1px solid var(--border-glass);">
            <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
              <strong style="color:var(--accent-cyan);">${p.pattern_type} (${p.stage_id})</strong>
              <span style="font-size:0.75rem; color:var(--text-dim);">Count: ${p.occurrence_count}</span>
            </div>
            <p style="font-size:0.8rem; color:var(--text-main); margin-bottom:4px;">${p.description}</p>
            <p style="font-size:0.75rem; color:var(--accent-emerald);"><strong>Suggested Source Intervention:</strong> ${p.suggested_intervention}</p>
          </div>
        `;
      });
      html += "</div>";
      body.innerHTML = html;
    });
}

function closeSelfHealingModal() {
  document.getElementById("healingModal").classList.remove("active");
}

function formatMarkdown(md) {
  // Simple markdown renderer
  return md
    .replace(/^# (.*$)/gim, '<h1 style="font-family:var(--font-heading); margin-bottom:12px; font-size:1.4rem;">$1</h1>')
    .replace(/^## (.*$)/gim, '<h2 style="font-family:var(--font-heading); margin:14px 0 8px; font-size:1.15rem; color:var(--accent-cyan);">$1</h2>')
    .replace(/^### (.*$)/gim, '<h3 style="font-family:var(--font-heading); margin:10px 0 6px; font-size:0.95rem;">$1</h3>')
    .replace(/^\- (.*$)/gim, '<li style="margin-left:20px; font-size:0.85rem;">$1</li>')
    .replace(/\*\*(.*)\*\*/gim, '<strong>$1</strong>')
    .replace(/`(.*?)`/gim, '<code style="background:#0f172a; padding:2px 6px; border-radius:4px; font-family:var(--font-mono); font-size:0.8rem; color:var(--accent-purple);">$1</code>')
    .replace(/\n/gim, '<br>');
}

function setupWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws`;
  try {
    const ws = new WebSocket(wsUrl);
    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.event === "stage_complete") {
        logHealingStream(`Stage '${msg.data.stage_id}' completed.`, "success");
      }
    };
  } catch (e) {
    console.log("WebSocket not active, running standard polling mode.");
  }
}
