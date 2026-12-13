import React, { useState } from "react";
import { Compass } from "lucide-react";

const RISK_COLORS = {
  low: "#38BDF8",
  moderate: "#FBBF24",
  high: "#FB923C",
  critical: "#F87171",
  unknown: "#94A3B8",
};

export function LineTrendChart({ title, subtitle, series, valueKey, unit, stroke = "#A98BFF" }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const items = (series || []).slice(-12);

  if (!items.length) {
    return (
      <div className="glass-card" style={{ padding: 20 }}>
        <h3 style={{ fontSize: "1rem" }}>{title}</h3>
        <p style={{ color: "var(--muted)", fontSize: "0.84rem" }}>No telemetry points available.</p>
      </div>
    );
  }

  const width = 460;
  const height = 170;
  const pad = 26;
  const values = items.map((d) => Number(d[valueKey] || 0));
  const maxVal = Math.max(10, ...values) * 1.15;
  const minVal = 0;

  const coords = items.map((d, i) => {
    const x = pad + (i / Math.max(1, items.length - 1)) * (width - pad * 2);
    const y = height - pad - ((Number(d[valueKey] || 0) - minVal) / (maxVal - minVal)) * (height - pad * 2);
    return { x, y, val: Number(d[valueKey] || 0), drain: d.drain_id };
  });

  const polyline = coords.map((c) => `${c.x},${c.y}`).join(" ");
  const area = `${pad},${height - pad} ${polyline} ${width - pad},${height - pad}`;
  const active = hoverIdx !== null ? coords[hoverIdx] : coords[coords.length - 1];

  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8, marginBottom: 8 }}>
        <div>
          <h3 style={{ fontSize: "1rem" }}>{title}</h3>
          <p style={{ color: "var(--muted)", fontSize: "0.8rem", margin: "2px 0 0" }}>{subtitle}</p>
        </div>
        <span className="pill pill-sim" style={{ fontSize: "0.66rem" }}>Simulated</span>
      </div>

      <div style={{ fontSize: "0.84rem", color: "var(--aqua)", marginBottom: 6 }}>
        {active.drain}: <strong>{active.val.toFixed(1)} {unit}</strong>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: 165 }}>
        <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="rgba(101,214,192,0.2)" />
        <polygon points={area} fill={stroke} fillOpacity="0.14" />
        <polyline fill="none" stroke={stroke} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" points={polyline} />
        {coords.map((c, idx) => (
          <circle
            key={`${c.drain}-${idx}`}
            cx={c.x}
            cy={c.y}
            r={hoverIdx === idx ? 6 : 4}
            fill={stroke}
            style={{ cursor: "pointer" }}
            onMouseEnter={() => setHoverIdx(idx)}
          />
        ))}
      </svg>
    </div>
  );
}

export function RiskDistributionChart({ riskOverview }) {
  const buckets = [
    { key: "low", label: "Low", value: riskOverview?.low || 0, color: RISK_COLORS.low },
    { key: "moderate", label: "Moderate", value: riskOverview?.moderate || 0, color: RISK_COLORS.moderate },
    { key: "high", label: "High", value: riskOverview?.high || 0, color: RISK_COLORS.high },
    { key: "critical", label: "Critical", value: riskOverview?.critical || 0, color: RISK_COLORS.critical },
    { key: "unknown", label: "Unknown (No Evidence)", value: riskOverview?.unknown || 0, color: RISK_COLORS.unknown },
  ];
  const total = Math.max(1, buckets.reduce((acc, b) => acc + b.value, 0));

  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <h3 style={{ fontSize: "1rem" }}>Drainage Risk Distribution</h3>
      <p style={{ color: "var(--muted)", fontSize: "0.8rem", margin: "2px 0 14px" }}>
        Breakdown across monitored and blind-spot locations
      </p>

      <div style={{ display: "flex", height: 14, borderRadius: 999, overflow: "hidden", background: "#091B22", marginBottom: 16 }}>
        {buckets.map((b) =>
          b.value > 0 ? (
            <div
              key={b.key}
              title={`${b.label}: ${b.value}`}
              style={{ width: `${(b.value / total) * 100}%`, background: b.color }}
            />
          ) : null
        )}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
        {buckets.map((b) => (
          <div key={b.key} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.85rem" }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8, color: "var(--soft-white)" }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: b.color }} />
              {b.label}
            </span>
            <strong>{b.value}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ZoneIncidentsChart({ zones }) {
  const list = zones || [];
  const maxVal = Math.max(1, ...list.map((z) => z.incidents || 0));

  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <h3 style={{ fontSize: "1rem" }}>Historical Waterlogging Incidents</h3>
      <p style={{ color: "var(--muted)", fontSize: "0.8rem", margin: "2px 0 14px" }}>
        Recorded historical incidents by demonstration catchment zone
      </p>

      <div style={{ display: "flex", flexDirection: "column", gap: 11 }}>
        {list.map((z) => (
          <div key={z.zone}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem", marginBottom: 4 }}>
              <span>{z.zone} ({z.drains} drains)</span>
              <strong style={{ color: "var(--aqua)" }}>{z.incidents}</strong>
            </div>
            <div style={{ height: 8, borderRadius: 999, background: "#091B22", overflow: "hidden" }}>
              <div
                style={{
                  width: `${Math.round(((z.incidents || 0) / maxVal) * 100)}%`,
                  height: "100%",
                  background: "linear-gradient(90deg, #3AB7A3, #65D6C0)",
                }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function MapPreviewCard({ drains, onExploreMap }) {
  const list = drains || [];
  const lats = list.map((d) => d.latitude);
  const lons = list.map((d) => d.longitude);
  const minLat = lats.length ? Math.min(...lats) : 12.96;
  const maxLat = lats.length ? Math.max(...lats) : 12.99;
  const minLon = lons.length ? Math.min(...lons) : 77.58;
  const maxLon = lons.length ? Math.max(...lons) : 77.62;
  const latSpan = Math.max(0.01, maxLat - minLat);
  const lonSpan = Math.max(0.01, maxLon - minLon);

  const width = 540;
  const height = 240;
  const padX = 54;
  const padY = 38;

  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, marginBottom: 12 }}>
        <div>
          <h3 style={{ fontSize: "1.05rem" }}>Drainage Catchment Preview</h3>
          <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "3px 0 0" }}>
            Schematic node preview from live coordinates (Full GIS map scheduled for Phase 2)
          </p>
        </div>
        <button className="btn btn-outline btn-sm" onClick={onExploreMap}>
          <Compass size={15} /> Explore Full Map
        </button>
      </div>

      <div style={{ borderRadius: 12, overflow: "hidden", border: "1px solid rgba(101, 214, 192, 0.16)", background: "#091B22" }}>
        <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: 230 }}>
          <defs>
            <pattern id="vrs-grid" width="28" height="28" patternUnits="userSpaceOnUse">
              <path d="M 28 0 L 0 0 0 28" fill="none" stroke="#12313C" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#vrs-grid)" />
          {list.map((d) => {
            const x = padX + ((d.longitude - minLon) / lonSpan) * (width - padX * 2);
            const y = height - padY - ((d.latitude - minLat) / latSpan) * (height - padY * 2);
            const st = d.risk_assessment?.risk_status || "unknown";
            const color = RISK_COLORS[st] || RISK_COLORS.unknown;
            return (
              <g key={d.id}>
                <circle cx={x} cy={y} r="14" fill={color} fillOpacity="0.22" stroke={color} strokeWidth="1.8" strokeDasharray={st === "unknown" ? "3 2" : undefined} />
                <circle cx={x} cy={y} r="6" fill={color} />
                <text x={x} y={y + 24} textAnchor="middle" fill="#D2E1E4" fontSize="10" fontWeight="600">
                  {d.id}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
