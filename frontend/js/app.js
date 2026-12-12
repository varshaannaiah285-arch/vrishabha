import { api } from "./api.js";
import { escapeHtml, renderHorizontalBarChart, renderNetworkMap, renderTelemetryBars } from "./charts.js";

const state = {
  overview: null,
  drains: [],
  latestReadings: [],
  reports: [],
  priorityQueue: [],
  tasks: [],
  alerts: [],
  simStatus: null,
  selectedDrainId: null,
};

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3200);
}

function formatModeLabel(mode) {
  return {
    sensor_based: "Sensor-Based",
    hybrid: "Hybrid (Sensor + Citizen)",
    sensorless: "Sensorless Inference",
    insufficient_evidence: "Unknown / Insufficient Evidence",
  }[mode] || mode;
}

function formatRiskLabel(status) {
  return status === "unknown" ? "UNKNOWN (NOT SAFE)" : status.toUpperCase();
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
}

async function loadAllData() {
  const modeFilter = document.getElementById("filter-mode").value;
  const riskFilter = document.getElementById("filter-risk").value;

  const [overview, drains, filteredDrains, latestReadings, reports, priorityQueue, tasks, alerts, simStatus] =
    await Promise.all([
      api.getOverview(),
      api.getDrains(),
      api.getDrains({ monitoring_mode: modeFilter, risk_status: riskFilter }),
      api.getLatestReadings(),
      api.getReports(),
      api.getPriorityQueue(),
      api.getTasks(),
      api.getAlerts(),
      api.getSimulationStatus(),
    ]);

  state.overview = overview;
  state.drains = drains;
  state.filteredDrains = filteredDrains;
  state.latestReadings = latestReadings;
  state.reports = reports;
  state.priorityQueue = priorityQueue;
  state.tasks = tasks;
  state.alerts = alerts;
  state.simStatus = simStatus;

  if (!state.selectedDrainId && drains.length) {
    state.selectedDrainId = drains[0].id;
  }

  renderTopBar();
  renderOverview();
  renderDrainsTab();
  renderReportsTab();
  renderMaintenanceTab();
  renderAnalyticsTab();
  populateDrainSelects();

  if (state.selectedDrainId) {
    await inspectDrain(state.selectedDrainId);
  }
}

function renderTopBar() {
  const sim = state.simStatus;
  const weather = state.overview.weather;
  document.getElementById("topbar-rain").innerHTML =
    `Rainfall (Sim): <strong>${weather.rainfall_mm_hr} mm/hr</strong> (${escapeHtml(weather.forecast_intensity)})`;

  const sel = document.getElementById("scenario-select");
  if (!sel.options.length) {
    sim.available_scenarios.forEach((sc) => {
      const opt = document.createElement("option");
      opt.value = sc.id;
      opt.textContent = sc.name;
      sel.appendChild(opt);
    });
  }
  sel.value = sim.active_scenario;
  document.getElementById("overview-scenario-badge").textContent = `Scenario: ${sim.active_scenario}`;
  document.getElementById("sim-tick-badge").textContent = `Tick #${sim.tick_count}`;
}

function renderOverview() {
  const s = state.overview.summary;
  const kpis = [
    { label: "Total Demo Drains", value: s.total_drains, sub: "Urban catchment nodes" },
    { label: "Critical / High Risk", value: s.critical_count + s.high_count, sub: `${s.critical_count} critical, ${s.high_count} high` },
    { label: "Sensor-Based + Hybrid", value: s.sensor_based_count + s.hybrid_count, sub: `${s.hybrid_count} corroborated by citizens` },
    { label: "Sensorless Mode", value: s.sensorless_count, sub: "Inferred without active sensor" },
    { label: "Unknown (Blind Spots)", value: s.unknown_evidence_count, sub: "Never assumed safe", warn: s.unknown_evidence_count > 0 },
    { label: "Active Alerts", value: s.active_alerts_count, sub: `${s.pending_tasks_count} maintenance tasks open` },
  ];

  document.getElementById("kpi-grid").innerHTML = kpis
    .map(
      (k) => `
      <div class="kpi-card">
        <div class="kpi-label">${escapeHtml(k.label)}</div>
        <div class="kpi-value" style="${k.warn ? "color:#fde047" : ""}">${k.value}</div>
        <div class="kpi-sub">${escapeHtml(k.sub)}</div>
      </div>
    `
    )
    .join("");

  renderNetworkMap(document.getElementById("network-map"), state.drains, async (drainId) => {
    state.selectedDrainId = drainId;
    switchTab("drains");
    await inspectDrain(drainId);
  });

  const activeAlerts = state.alerts.filter((a) => a.status !== "resolved");
  document.getElementById("alerts-count-badge").textContent = `${activeAlerts.length} Active`;
  const alertsEl = document.getElementById("overview-alerts");
  if (!activeAlerts.length) {
    alertsEl.innerHTML = `<div class="empty-state">No active early-warning alerts in current scenario.</div>`;
  } else {
    alertsEl.innerHTML = activeAlerts
      .slice(0, 5)
      .map(
        (a) => `
        <div class="list-item">
          <div class="list-item-head">
            <div>
              <strong>${escapeHtml(a.title)}</strong>
              <div class="muted">${escapeHtml(a.zone || "")} &bull; ${escapeHtml(formatModeLabel(a.monitoring_mode))}</div>
            </div>
            <span class="badge risk-${escapeHtml(a.severity === "warning" ? "moderate" : a.severity)}">${escapeHtml(a.severity)}</span>
          </div>
          <p class="muted" style="margin-bottom:8px;">${escapeHtml(a.message)}</p>
          <div style="display:flex; gap:8px;">
            ${a.status === "active" ? `<button class="btn btn-ghost btn-sm" data-ack-alert="${a.id}">Acknowledge</button>` : `<span class="badge badge-info">Acknowledged</span>`}
            <button class="btn btn-secondary btn-sm" data-resolve-alert="${a.id}">Resolve</button>
          </div>
        </div>
      `
      )
      .join("");
  }

  const topP = state.overview.top_priorities || [];
  document.getElementById("overview-priorities").innerHTML = topP
    .map(
      (p) => `
      <div class="list-item">
        <div class="list-item-head">
          <div>
            <strong>${escapeHtml(p.drain_id)} &mdash; ${escapeHtml(p.drain_name)}</strong>
            <div class="muted">${escapeHtml(p.zone)} &bull; ${escapeHtml(formatModeLabel(p.monitoring_mode))}</div>
          </div>
          <span class="badge risk-${escapeHtml(p.risk_status)}">${p.cleaning_priority_score}/100</span>
        </div>
        <div class="muted">${escapeHtml(p.recommended_action)}</div>
      </div>
    `
    )
    .join("");

  renderTelemetryBars(document.getElementById("overview-telemetry-chart"), state.latestReadings);
}

function renderDrainsTab() {
  const list = state.filteredDrains || state.drains;
  const container = document.getElementById("drains-list");
  if (!list.length) {
    container.innerHTML = `<div class="empty-state">No drains match the selected filters.</div>`;
    return;
  }

  container.innerHTML = list
    .map((d) => {
      const a = d.risk_assessment || {
        risk_status: "unknown",
        monitoring_mode: "insufficient_evidence",
        risk_score: null,
        cleaning_priority_score: 45,
        confidence: 0.15,
      };
      const reading = d.latest_reading;
      const selected = d.id === state.selectedDrainId ? "selected" : "";
      return `
        <article class="drain-card ${selected}" data-select-drain="${escapeHtml(d.id)}">
          <div class="list-item-head">
            <div>
              <strong>${escapeHtml(d.id)}</strong>
              <div style="font-weight:600; font-size:0.93rem;">${escapeHtml(d.name)}</div>
              <div class="muted">${escapeHtml(d.zone)} &bull; ${d.has_sensor ? (d.sensor_online ? "Sensor Online (Sim)" : "Sensor Offline") : "No IoT Sensor"}</div>
            </div>
            <span class="badge risk-${escapeHtml(a.risk_status)}">${escapeHtml(formatRiskLabel(a.risk_status))}</span>
          </div>
          <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:6px;">
            <span class="badge mode-${escapeHtml(a.monitoring_mode)}">${escapeHtml(formatModeLabel(a.monitoring_mode))}</span>
            ${reading ? `<span class="badge badge-sim">${escapeHtml(reading.simulated_badge)}</span>` : ""}
          </div>
          <div class="drain-metrics">
            <div><span class="muted">Risk Score</span><span class="metric-val">${a.risk_score !== null ? `${a.risk_score}/100` : "Unknown"}</span></div>
            <div><span class="muted">Priority</span><span class="metric-val">${a.cleaning_priority_score}/100</span></div>
            <div><span class="muted">Confidence</span><span class="metric-val">${Math.round(a.confidence * 100)}%</span></div>
          </div>
        </article>
      `;
    })
    .join("");

  container.querySelectorAll("[data-select-drain]").forEach((card) => {
    card.addEventListener("click", () => inspectDrain(card.getAttribute("data-select-drain")));
  });
}

async function inspectDrain(drainId) {
  state.selectedDrainId = drainId;
  document.querySelectorAll(".drain-card").forEach((c) => {
    c.classList.toggle("selected", c.getAttribute("data-select-drain") === drainId);
  });

  const detail = await api.getDrainDetail(drainId);
  const a = detail.risk_assessment;
  const sr = a.sensor_risk || {};
  const slr = a.sensorless_risk || {};
  const cr = a.combined_risk || {};
  const sc = a.suspected_cause || {};
  const rexp = a.risk_explanation || {};
  const missing = a.missing_evidence || [];
  const factorsHtml = (a.explanation_factors || [])
    .map(
      (f) => `
      <div class="factor-row">
        <strong>${escapeHtml(f.factor)}</strong>
        <div class="muted">${escapeHtml(f.observation)}</div>
        <div style="margin-top:2px;">${escapeHtml(f.impact)}</div>
      </div>
    `
    )
    .join("");

  const readingsHtml = detail.recent_readings.length
    ? detail.recent_readings
        .slice(0, 4)
        .map(
          (r) =>
            `<div class="muted">&bull; ${r.water_level_cm} cm | ${r.flow_rate_lps} L/s | ${r.turbidity_ntu} NTU (${escapeHtml(r.simulated_badge)})</div>`
        )
        .join("")
    : `<div class="muted">No active sensor readings for this drain.</div>`;

  document.getElementById("drain-inspector").innerHTML = `
    <div class="card-header">
      <div>
        <h3>${escapeHtml(detail.id)} &mdash; ${escapeHtml(detail.name)}</h3>
        <p class="muted">${escapeHtml(detail.zone)} &bull; ${escapeHtml(detail.drain_type)} &bull; Depth ${detail.depth_cm} cm &bull; Demo Location</p>
      </div>
      <span class="badge risk-${escapeHtml(a.risk_status)}">${escapeHtml(formatRiskLabel(a.risk_status))}</span>
    </div>
    <p style="font-size:0.88rem; margin-top:4px;">${escapeHtml(rexp.what_was_detected || a.explanation_summary)}</p>

    <div class="drain-metrics" style="margin-bottom:10px;">
      <div>
        <span class="muted">Sensor Risk</span>
        <span class="metric-val">${sr.available ? `${sr.score}/100 (${escapeHtml(sr.status)})` : "Unavailable"}</span>
      </div>
      <div>
        <span class="muted">Sensorless Risk</span>
        <span class="metric-val">${slr.available ? `${slr.score}/100 (${escapeHtml(slr.status)})` : "Unavailable"}</span>
      </div>
      <div>
        <span class="muted">Combined Risk</span>
        <span class="metric-val">${cr.score !== null && cr.score !== undefined ? `${cr.score}/100` : "Unknown"}</span>
      </div>
    </div>

    <div class="factor-row" style="border-left-color:#a855f7;">
      <strong>Suspected Cause: ${escapeHtml(sc.label || "Unknown or insufficient evidence")}</strong>
      <div class="muted">${escapeHtml(sc.explanation || "")}</div>
      ${(sc.user_selected_categories || []).length ? `<div class="muted">User-selected category: ${escapeHtml(sc.user_selected_categories.join(", "))}</div>` : ""}
      ${(sc.image_analysis_cues || []).length ? `<div class="muted">${escapeHtml(sc.image_analysis_cues[0])}</div>` : ""}
    </div>

    ${
      missing.length
        ? `<div class="factor-row" style="border-left-color:#eab308;"><strong>Missing Evidence (${missing.length})</strong><div class="muted">${missing.map(escapeHtml).join(" &bull; ")}</div></div>`
        : ""
    }

    <div style="margin:12px 0;">
      <strong style="font-size:0.86rem;">Provisional Cleaning Priority Factors &amp; Evidence</strong>
      <div style="margin-top:8px;">${factorsHtml}</div>
    </div>
    <div style="margin:12px 0;">
      <strong style="font-size:0.86rem;">Next Step &amp; Uncertainty</strong>
      <div class="muted">${escapeHtml(rexp.uncertainty_or_confidence || "")}</div>
      <div style="font-size:0.84rem; margin-top:4px;">${escapeHtml(rexp.next_step || a.recommended_action || "")}</div>
    </div>
    <div style="margin:12px 0;">
      <strong style="font-size:0.86rem;">Recent Telemetry</strong>
      <div style="margin-top:4px;">${readingsHtml}</div>
    </div>
    <div>
      <strong style="font-size:0.86rem;">Linked Citizen Reports (${detail.reports.length})</strong>
      <div style="margin-top:4px;">
        ${
          detail.reports.length
            ? detail.reports
                .slice(0, 3)
                .map((rep) => `<div class="muted">&bull; [${escapeHtml(rep.severity_reported)}] ${escapeHtml(rep.description)}</div>`)
                .join("")
            : `<div class="muted">No citizen reports filed for this location.</div>`
        }
      </div>
    </div>
  `;
}

function renderReportsTab() {
  document.getElementById("reports-count-badge").textContent = `${state.reports.length} Reports`;
  const feed = document.getElementById("reports-feed");
  if (!state.reports.length) {
    feed.innerHTML = `<div class="empty-state">No citizen reports submitted yet.</div>`;
    return;
  }

  feed.innerHTML = state.reports
    .map(
      (r) => `
      <div class="list-item">
        <div class="list-item-head">
          <div>
            <strong>${escapeHtml(r.location_text)}</strong>
            <div class="muted">By ${escapeHtml(r.reporter_name)} &bull; Drain: ${escapeHtml(r.drain_id || "Unmatched")} &bull; ${escapeHtml(r.issue_type.replaceAll("_", " "))}</div>
          </div>
          <span class="badge risk-${escapeHtml(r.severity_reported)}">${escapeHtml(r.severity_reported)}</span>
        </div>
        <p style="font-size:0.85rem; margin:6px 0;">${escapeHtml(r.description)}</p>
        ${r.photo_url ? `<img class="evidence-thumb" src="${escapeHtml(r.photo_url)}" alt="Citizen report photo" />` : ""}
      </div>
    `
    )
    .join("");
}

function renderMaintenanceTab() {
  const qEl = document.getElementById("priority-queue");
  qEl.innerHTML = state.priorityQueue
    .map((p) => {
      const barColor =
        p.risk_status === "critical"
          ? "#ef4444"
          : p.risk_status === "high"
          ? "#f97316"
          : p.risk_status === "unknown"
          ? "#fde047"
          : "#38bdf8";
      return `
        <div class="list-item">
          <div class="list-item-head">
            <div>
              <strong>${escapeHtml(p.drain_id)} &mdash; ${escapeHtml(p.drain_name)}</strong>
              <div class="muted">${escapeHtml(p.zone)} &bull; ${escapeHtml(formatModeLabel(p.monitoring_mode))} &bull; Tier: ${escapeHtml(p.priority_tier.replaceAll("_", " "))}</div>
            </div>
            <span class="badge risk-${escapeHtml(p.risk_status)}">${p.cleaning_priority_score}/100</span>
          </div>
          <div class="priority-bar-bg">
            <div class="priority-bar-fill" style="width:${p.cleaning_priority_score}%; background:${barColor};"></div>
          </div>
          <div class="muted" style="margin-bottom:6px;">${escapeHtml(p.recommended_action)}</div>
          <button class="btn btn-secondary btn-sm" data-quick-task="${escapeHtml(p.drain_id)}" data-quick-name="${escapeHtml(p.drain_name)}">Create Crew Task</button>
        </div>
      `;
    })
    .join("");

  const tEl = document.getElementById("tasks-list");
  if (!state.tasks.length) {
    tEl.innerHTML = `<div class="empty-state">No maintenance tasks logged yet.</div>`;
    return;
  }

  tEl.innerHTML = state.tasks
    .map(
      (t) => `
      <div class="list-item">
        <div class="list-item-head">
          <div>
            <strong>#${t.id} ${escapeHtml(t.title)}</strong>
            <div class="muted">${escapeHtml(t.drain_id)} &bull; ${escapeHtml(t.assigned_team)} &bull; Priority at creation: ${t.priority_score_at_creation}/100</div>
          </div>
          <span class="badge badge-info">${escapeHtml(t.status)}</span>
        </div>
        <p style="font-size:0.84rem; margin:6px 0;">${escapeHtml(t.description)}</p>
        <div class="evidence-grid">
          <div class="evidence-box">
            <strong>Before Evidence</strong>
            <div class="muted">${escapeHtml(t.before_notes || "Not recorded yet")}</div>
            ${t.before_water_level_cm !== null ? `<div class="muted">Level: ${t.before_water_level_cm} cm</div>` : ""}
            ${t.before_photo_url ? `<img class="evidence-thumb" src="${escapeHtml(t.before_photo_url)}" alt="Before maintenance" />` : ""}
          </div>
          <div class="evidence-box">
            <strong>After Evidence</strong>
            <div class="muted">${escapeHtml(t.after_notes || "Pending completion")}</div>
            ${t.after_water_level_cm !== null ? `<div class="muted">Level: ${t.after_water_level_cm} cm</div>` : ""}
            ${t.after_photo_url ? `<img class="evidence-thumb" src="${escapeHtml(t.after_photo_url)}" alt="After maintenance" />` : ""}
          </div>
        </div>
        ${
          t.evidence_comparison
            ? `<div class="factor-row" style="margin-top:8px; border-left-color:#38bdf8;">
                <strong>OpenCV Photo Check: ${escapeHtml(t.evidence_comparison.verdict)}</strong>
                <div class="muted">${escapeHtml(t.evidence_comparison.reason)}</div>
                <div class="muted"><em>Human verification required: lighting, angle, and water reflection can affect pixel metrics.</em></div>
              </div>`
            : ""
        }
        <div style="display:flex; flex-wrap:wrap; gap:8px; margin-top:10px;">
          <button class="btn btn-ghost btn-sm" data-open-evidence="${t.id}" data-stage="before">Add Before Evidence</button>
          <button class="btn btn-primary btn-sm" data-open-evidence="${t.id}" data-stage="after">Add After Evidence &amp; Complete</button>
          ${t.status === "completed" ? `<button class="btn btn-secondary btn-sm" data-verify-task="${t.id}">Mark Verified</button>` : ""}
        </div>
      </div>
    `
    )
    .join("");
}

function renderAnalyticsTab() {
  const analytics = state.overview.historical_analytics;
  const rd = analytics.risk_distribution;
  renderHorizontalBarChart(document.getElementById("chart-risk-dist"), [
    { label: "Critical", value: rd.critical || 0, color: "#ef4444" },
    { label: "High", value: rd.high || 0, color: "#f97316" },
    { label: "Moderate", value: rd.moderate || 0, color: "#eab308" },
    { label: "Low", value: rd.low || 0, color: "#22c55e" },
    { label: "Unknown (Insufficient Evidence)", value: rd.unknown || 0, color: "#94a3b8" },
  ]);

  const md = analytics.mode_distribution;
  renderHorizontalBarChart(document.getElementById("chart-mode-dist"), [
    { label: "Sensor-Based", value: md.sensor_based || 0, color: "#38bdf8" },
    { label: "Hybrid (Sensor + Citizen)", value: md.hybrid || 0, color: "#a855f7" },
    { label: "Sensorless", value: md.sensorless || 0, color: "#f59e0b" },
    { label: "Insufficient Evidence", value: md.insufficient_evidence || 0, color: "#94a3b8" },
  ]);

  renderHorizontalBarChart(
    document.getElementById("chart-zone-incidents"),
    (analytics.incidents_by_zone || []).map((z) => ({
      label: `${z.zone} (${z.drains} drains)`,
      value: z.historical_incidents,
      color: "#38bdf8",
    }))
  );

  const activeSc = state.simStatus.active_scenario;
  document.getElementById("scenario-cards").innerHTML = state.simStatus.available_scenarios
    .map(
      (sc) => `
      <div class="scenario-card ${sc.id === activeSc ? "active" : ""}">
        <div>
          <strong>${escapeHtml(sc.name)}</strong>
          <p class="muted" style="margin-top:4px;">${escapeHtml(sc.description)}</p>
        </div>
        <button class="btn ${sc.id === activeSc ? "btn-primary" : "btn-secondary"} btn-sm" data-trigger-scenario="${escapeHtml(sc.id)}">
          ${sc.id === activeSc ? "Active — Step Tick" : "Run Scenario"}
        </button>
      </div>
    `
    )
    .join("");
}

function populateDrainSelects() {
  const selects = [
    { el: document.getElementById("reading-drain-select"), allowEmpty: false },
    { el: document.getElementById("report-drain-select"), allowEmpty: true },
    { el: document.getElementById("task-drain-select"), allowEmpty: false },
  ];
  selects.forEach(({ el, allowEmpty }) => {
    const prev = el.value;
    el.innerHTML = allowEmpty ? `<option value="">Auto-match by coordinates</option>` : "";
    state.drains.forEach((d) => {
      const opt = document.createElement("option");
      opt.value = d.id;
      opt.textContent = `${d.id} — ${d.name}`;
      el.appendChild(opt);
    });
    if (prev) el.value = prev;
  });
}

function wireEvents() {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.querySelectorAll("[data-goto]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.goto));
  });

  document.getElementById("run-scenario-btn").addEventListener("click", async () => {
    const scenario = document.getElementById("scenario-select").value;
    await api.applyScenario(scenario);
    await loadAllData();
    showToast(`Applied simulated scenario: ${scenario}`);
  });

  document.getElementById("filter-mode").addEventListener("change", loadAllData);
  document.getElementById("filter-risk").addEventListener("change", loadAllData);

  document.getElementById("toggle-add-drain-btn").addEventListener("click", () => {
    document.getElementById("add-drain-panel").classList.toggle("hidden");
  });
  document.getElementById("toggle-add-reading-btn").addEventListener("click", () => {
    document.getElementById("add-reading-panel").classList.toggle("hidden");
  });
  document.getElementById("toggle-new-task-btn").addEventListener("click", () => {
    document.getElementById("new-task-drawer").classList.toggle("hidden");
  });

  document.getElementById("add-drain-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {
      name: fd.get("name"),
      zone: fd.get("zone"),
      latitude: Number(fd.get("latitude")),
      longitude: Number(fd.get("longitude")),
      drain_type: fd.get("drain_type"),
      depth_cm: Number(fd.get("depth_cm")),
      warning_level_cm: Number(fd.get("warning_level_cm")),
      critical_level_cm: Number(fd.get("critical_level_cm")),
      has_sensor: fd.get("has_sensor") === "on",
      sensor_online: false,
      is_demo_location: true,
    };
    const created = await api.createDrain(payload);
    e.target.reset();
    document.getElementById("add-drain-panel").classList.add("hidden");
    state.selectedDrainId = created.id;
    await loadAllData();
    showToast(`Drain ${created.id} registered (${created.risk_assessment.risk_status.toUpperCase()}).`);
  });

  document.getElementById("add-reading-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {
      drain_id: fd.get("drain_id"),
      water_level_cm: Number(fd.get("water_level_cm")),
      flow_rate_lps: Number(fd.get("flow_rate_lps")),
      turbidity_ntu: Number(fd.get("turbidity_ntu")),
      rainfall_mm_hr: Number(fd.get("rainfall_mm_hr")),
      battery_pct: Number(fd.get("battery_pct")),
      is_simulated: true,
      data_source: "simulated_iot",
    };
    await api.createReading(payload);
    document.getElementById("add-reading-panel").classList.add("hidden");
    state.selectedDrainId = payload.drain_id;
    await loadAllData();
    showToast(`Simulated reading ingested for ${payload.drain_id}.`);
  });

  document.getElementById("citizen-report-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    if (!fd.get("drain_id")) fd.delete("drain_id");
    if (!fd.get("latitude")) fd.delete("latitude");
    if (!fd.get("longitude")) fd.delete("longitude");
    const photoInput = e.target.querySelector('input[type="file"]');
    if (!photoInput.files.length) fd.delete("photo");

    const res = await api.submitReport(fd);
    e.target.reset();
    const fb = document.getElementById("report-submit-feedback");
    fb.textContent = `${res.matching_note} Risk reassessed.`;
    fb.classList.remove("hidden");
    await loadAllData();
    showToast("Citizen report submitted and risk reassessed.");
  });

  document.getElementById("new-task-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {
      drain_id: fd.get("drain_id"),
      title: fd.get("title"),
      description: fd.get("description"),
      assigned_team: fd.get("assigned_team"),
      before_notes: fd.get("before_notes") || null,
      before_water_level_cm: fd.get("before_water_level_cm") ? Number(fd.get("before_water_level_cm")) : null,
    };
    await api.createTask(payload);
    e.target.reset();
    document.getElementById("new-task-drawer").classList.add("hidden");
    await loadAllData();
    showToast("Maintenance task created.");
  });

  document.getElementById("evidence-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const taskId = fd.get("task_id");
    fd.delete("task_id");
    if (!fd.get("water_level_cm")) fd.delete("water_level_cm");
    const photoInput = e.target.querySelector('input[type="file"]');
    if (!photoInput.files.length) fd.delete("photo");

    await api.uploadTaskEvidence(taskId, fd);
    document.getElementById("evidence-modal").classList.add("hidden");
    e.target.reset();
    await loadAllData();
    showToast("Maintenance evidence saved.");
  });

  const closeModal = () => document.getElementById("evidence-modal").classList.add("hidden");
  document.getElementById("close-modal-btn").addEventListener("click", closeModal);
  document.getElementById("close-modal-backdrop").addEventListener("click", closeModal);

  document.body.addEventListener("click", async (e) => {
    const ackId = e.target.getAttribute("data-ack-alert");
    if (ackId) {
      await api.updateAlert(ackId, "acknowledged");
      await loadAllData();
      showToast("Alert acknowledged.");
      return;
    }

    const resId = e.target.getAttribute("data-resolve-alert");
    if (resId) {
      await api.updateAlert(resId, "resolved");
      await loadAllData();
      showToast("Alert resolved.");
      return;
    }

    const quickDrain = e.target.getAttribute("data-quick-task");
    if (quickDrain) {
      await api.createTask({
        drain_id: quickDrain,
        title: `Inspect & Clear ${quickDrain}`,
        description: `Dispatched from FLOODLINE Cleaning Priority Queue for ${e.target.getAttribute("data-quick-name")}.`,
        assigned_team: "Crew Alpha",
      });
      await loadAllData();
      showToast(`Maintenance task created for ${quickDrain}.`);
      return;
    }

    const evTaskId = e.target.getAttribute("data-open-evidence");
    if (evTaskId) {
      document.getElementById("evidence-task-id").value = evTaskId;
      document.getElementById("evidence-stage").value = e.target.getAttribute("data-stage") || "before";
      document.getElementById("evidence-modal").classList.remove("hidden");
      return;
    }

    const verifyId = e.target.getAttribute("data-verify-task");
    if (verifyId) {
      await api.updateTask(verifyId, { status: "verified" });
      await loadAllData();
      showToast(`Task #${verifyId} verified.`);
      return;
    }

    const scId = e.target.getAttribute("data-trigger-scenario");
    if (scId) {
      await api.applyScenario(scId);
      await loadAllData();
      showToast(`Simulation scenario '${scId}' applied.`);
    }
  });
}

(async function init() {
  wireEvents();
  try {
    await loadAllData();
  } catch (err) {
    showToast(`Failed to load FLOODLINE data: ${err.message}`);
  }
})();
