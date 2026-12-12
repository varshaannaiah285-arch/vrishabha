const RISK_COLORS = {
  critical: "#ef4444",
  high: "#f97316",
  moderate: "#eab308",
  low: "#22c55e",
  unknown: "#94a3b8",
};

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function renderNetworkMap(container, drains, onSelectDrain) {
  if (!drains.length) {
    container.innerHTML = `<div class="empty-state">No drainage nodes registered yet.</div>`;
    return;
  }

  const lats = drains.map((d) => d.latitude);
  const lons = drains.map((d) => d.longitude);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);
  const latSpan = Math.max(0.01, maxLat - minLat);
  const lonSpan = Math.max(0.01, maxLon - minLon);

  const width = 640;
  const height = 310;
  const padX = 65;
  const padY = 46;

  const points = drains.map((d) => {
    const x = padX + ((d.longitude - minLon) / lonSpan) * (width - padX * 2);
    const y = height - padY - ((d.latitude - minLat) / latSpan) * (height - padY * 2);
    return { drain: d, x, y };
  });

  // Draw schematic channel connections between drains in same zone
  const links = [];
  for (let i = 0; i < points.length; i++) {
    for (let j = i + 1; j < points.length; j++) {
      if (points[i].drain.zone === points[j].drain.zone) {
        links.push(
          `<line x1="${points[i].x}" y1="${points[i].y}" x2="${points[j].x}" y2="${points[j].y}" stroke="#1e3a5f" stroke-width="2" stroke-dasharray="4 4" />`
        );
      }
    }
  }

  const nodes = points
    .map(({ drain, x, y }) => {
      const assess = drain.risk_assessment || { risk_status: "unknown", monitoring_mode: "insufficient_evidence" };
      const color = RISK_COLORS[assess.risk_status] || RISK_COLORS.unknown;
      const isUnknown = assess.risk_status === "unknown";
      const isSensorless = assess.monitoring_mode === "sensorless";
      const ringAttr = isUnknown
        ? `stroke="#fde047" stroke-width="2.5" stroke-dasharray="4 3"`
        : isSensorless
        ? `stroke="#f59e0b" stroke-width="3"`
        : `stroke="#38bdf8" stroke-width="2.5"`;

      const scoreText = assess.risk_score !== null && assess.risk_score !== undefined ? `${Math.round(assess.risk_score)}` : "?";
      return `
        <g class="map-node" data-drain-id="${escapeHtml(drain.id)}" style="cursor:pointer;">
          <circle cx="${x}" cy="${y}" r="18" fill="${color}" fill-opacity="0.24" ${ringAttr} />
          <circle cx="${x}" cy="${y}" r="9" fill="${color}" />
          <text x="${x}" y="${y + 3}" text-anchor="middle" fill="#08101d" font-size="9" font-weight="800">${scoreText}</text>
          <text x="${x}" y="${y + 30}" text-anchor="middle" fill="#cbd5e1" font-size="10" font-weight="600">${escapeHtml(drain.id)}</text>
          <text x="${x}" y="${y + 42}" text-anchor="middle" fill="#7c93b4" font-size="9">${escapeHtml(drain.zone)}</text>
        </g>
      `;
    })
    .join("");

  container.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="310" role="img" aria-label="Urban drainage network map">
      <defs>
        <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
          <path d="M 32 0 L 0 0 0 32" fill="none" stroke="#132138" stroke-width="1"/>
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#grid)" />
      ${links.join("")}
      ${nodes}
    </svg>
  `;

  container.querySelectorAll(".map-node").forEach((el) => {
    el.addEventListener("click", () => {
      onSelectDrain(el.getAttribute("data-drain-id"));
    });
  });
}

export function renderTelemetryBars(container, readingsList) {
  const active = readingsList.filter((item) => item.reading);
  if (!active.length) {
    container.innerHTML = `<div class="empty-state">No active simulated sensor telemetry available in this scenario.</div>`;
    return;
  }

  const rows = active
    .map((item) => {
      const r = item.reading;
      const lvlPct = Math.min(100, Math.round((r.water_level_cm / 160) * 100));
      const flowColor = r.flow_rate_lps <= 6 ? "#ef4444" : r.flow_rate_lps <= 12 ? "#eab308" : "#38bdf8";
      return `
        <div class="list-item">
          <div class="list-item-head">
            <strong>${escapeHtml(item.drain_id)} &mdash; ${escapeHtml(item.drain_name)}</strong>
            <span class="badge badge-sim">${escapeHtml(item.simulated_badge)}</span>
          </div>
          <div class="muted">Level: <strong>${r.water_level_cm} cm</strong> &bull; Flow: <strong style="color:${flowColor}">${r.flow_rate_lps} L/s</strong> &bull; Turbidity: <strong>${r.turbidity_ntu} NTU</strong></div>
          <div class="priority-bar-bg">
            <div class="priority-bar-fill" style="width:${lvlPct}%; background:${flowColor};"></div>
          </div>
        </div>
      `;
    })
    .join("");

  container.innerHTML = `<div class="stack-list">${rows}</div>`;
}

export function renderHorizontalBarChart(container, entries) {
  if (!entries.length) {
    container.innerHTML = `<div class="empty-state">No data available.</div>`;
    return;
  }
  const maxVal = Math.max(1, ...entries.map((e) => e.value));
  container.innerHTML = `
    <div class="stack-list">
      ${entries
        .map((e) => {
          const pct = Math.round((e.value / maxVal) * 100);
          return `
            <div>
              <div style="display:flex; justify-content:space-between; font-size:0.84rem;">
                <span>${escapeHtml(e.label)}</span>
                <strong>${e.value}</strong>
              </div>
              <div class="priority-bar-bg">
                <div class="priority-bar-fill" style="width:${pct}%; background:${e.color || "#38bdf8"};"></div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}
