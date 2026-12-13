import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { RefreshCw, Wifi, WifiOff } from "lucide-react";
import { dashboardApi } from "../services/api";

const STATUS_COLOR = {
  low: "#38BDF8",
  moderate: "#FBBF24",
  high: "#FB923C",
  critical: "#F87171",
  unknown: "#94A3B8",
};

function deriveOperationalState(drain) {
  if (drain.has_sensor && !drain.sensor_online) return "Offline";
  const st = drain.risk_assessment?.risk_status || "unknown";
  if (st === "critical") return "Critical";
  if (st === "high" || st === "moderate") return "Warning";
  if (st === "low") return "Normal";
  return "Unknown";
}

export default function LiveMonitoringView({ drains = [], onDataChanged, onSelectDrain = null }) {
  const { t } = useTranslation();
  const [zoneFilter, setZoneFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");
  const [selectedId, setSelectedId] = useState(drains[0]?.id || "DRN-001");
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [simMessage, setSimMessage] = useState("");

  const zones = Array.from(new Set(drains.map((d) => d.zone))).sort();
  const filtered = drains.filter((d) => {
    if (zoneFilter !== "all" && d.zone !== zoneFilter) return false;
    const st = d.risk_assessment?.risk_status || "unknown";
    if (riskFilter !== "all" && st !== riskFilter) return false;
    return true;
  });

  useEffect(() => {
    let active = true;
    async function loadDetail() {
      if (!selectedId) return;
      setLoadingDetail(true);
      try {
        const res = await dashboardApi.getDrainDetail(selectedId);
        if (active) setDetail(res);
      } catch {
        // ignore transient errors
      } finally {
        if (active) setLoadingDetail(false);
      }
    }
    loadDetail();
    return () => {
      active = false;
    };
  }, [selectedId, drains]);

  async function handleSimulateTick() {
    setSimulating(true);
    setSimMessage("");
    try {
      const res = await dashboardApi.simulateTick();
      setSimMessage(`#${res.tick_count} (${res.rainfall_mm_hr} mm/hr ${t("common.simulated")})`);
      if (onDataChanged) await onDataChanged();
    } catch (err) {
      setSimMessage(err.message);
    } finally {
      setSimulating(false);
    }
  }

  const patterns = detail?.risk_assessment?.sensor_risk?.detected_patterns || [];
  const waterTrend = detail?.risk_assessment?.sensor_risk?.water_level_trend || {};
  const flowTrend = detail?.risk_assessment?.sensor_risk?.flow_trend || {};

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="glass-card" style={{ padding: 16, display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
        <div>
          <h2 style={{ fontSize: "1.15rem" }}>{t("live.title")}</h2>
          <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "4px 0 0" }}>{t("live.subtitle")}</p>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <select className="input-control" style={{ width: "auto", padding: "6px 10px" }} value={zoneFilter} onChange={(e) => setZoneFilter(e.target.value)}>
            <option value="all">{t("live.allZones")}</option>
            {zones.map((z) => <option key={z} value={z}>{z}</option>)}
          </select>

          <select className="input-control" style={{ width: "auto", padding: "6px 10px" }} value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
            <option value="all">{t("live.allRisks")}</option>
            <option value="critical">{t("common.risk.critical")}</option>
            <option value="high">{t("common.risk.high")}</option>
            <option value="moderate">{t("common.risk.moderate")}</option>
            <option value="low">{t("common.risk.low")}</option>
            <option value="unknown">{t("common.risk.unknown")}</option>
          </select>

          <button className="btn btn-aqua btn-sm" onClick={handleSimulateTick} disabled={simulating}>
            <RefreshCw size={14} /> {simulating ? t("live.simulating") : t("live.simulateTick")}
          </button>
        </div>
      </div>

      {simMessage && <div className="form-success" style={{ marginBottom: 0 }}>{simMessage}</div>}

      <div className="glass-card" style={{ padding: 16 }}>
        <div className="data-table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("live.nodeId")}</th>
                <th>{t("live.locationZone")}</th>
                <th>{t("live.waterLevel")}</th>
                <th>{t("live.flowRate")}</th>
                <th>{t("live.rainfall")}</th>
                <th>{t("live.riskPct")}</th>
                <th>{t("live.status")}</th>
                <th>{t("live.connectivity")}</th>
                <th>{t("live.blockageDetection")}</th>
                <th>{t("live.lastUpdated")}</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((d) => {
                const r = d.latest_reading;
                const a = d.risk_assessment || {};
                const opState = deriveOperationalState(d);
                const st = a.risk_status || "unknown";
                const blockageDetected = (a.sensor_risk?.detected_patterns || []).includes("possible_blockage_pattern") || (a.monitoring_mode === "sensorless" && ["high", "critical"].includes(st));
                return (
                  <tr
                    key={d.id}
                    onClick={() => {
                      setSelectedId(d.id);
                      if (onSelectDrain) onSelectDrain(d.id);
                    }}
                    style={{ background: d.id === selectedId ? "rgba(169, 139, 255, 0.14)" : undefined }}
                  >
                    <td><strong>{d.id}</strong></td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{d.name}</div>
                      <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{d.zone}</div>
                    </td>
                    <td>{r ? `${r.water_level_cm} cm` : "—"}</td>
                    <td>{r ? `${r.flow_rate_lps} L/s` : "—"}</td>
                    <td>{r ? `${r.rainfall_mm_hr} mm/hr` : "—"}</td>
                    <td><strong style={{ color: STATUS_COLOR[st] }}>{a.risk_score != null ? `${a.risk_score}%` : t("common.risk.unknown")}</strong></td>
                    <td><span className="pill" style={{ fontSize: "0.66rem", borderColor: STATUS_COLOR[st], color: STATUS_COLOR[st] }}>{t(`common.opState.${opState}`)}</span></td>
                    <td>
                      {d.has_sensor ? (
                        d.sensor_online ? (
                          <span style={{ color: "#38BDF8", display: "inline-flex", alignItems: "center", gap: 4, fontSize: "0.76rem" }}><Wifi size={12} /> {t("live.simOnline")}</span>
                        ) : (
                          <span style={{ color: "#F87171", display: "inline-flex", alignItems: "center", gap: 4, fontSize: "0.76rem" }}><WifiOff size={12} /> {t("live.offline")}</span>
                        )
                      ) : (
                        <span style={{ color: "#FBBF24", fontSize: "0.76rem" }}>{t("live.sensorless")}</span>
                      )}
                    </td>
                    <td>
                      {blockageDetected ? (
                        <span style={{ color: "#FB923C", fontWeight: 700, fontSize: "0.76rem" }}>{t("live.possibleBlockage")}</span>
                      ) : (
                        <span style={{ color: "var(--muted)", fontSize: "0.76rem" }}>{st === "unknown" ? t("live.insufficientData") : t("live.noBlockage")}</span>
                      )}
                    </td>
                    <td style={{ fontSize: "0.74rem", color: "var(--muted)" }}>
                      {r?.recorded_at ? new Date(r.recorded_at).toLocaleString() : (a.assessed_at ? new Date(a.assessed_at).toLocaleString() : "—")}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="glass-card" style={{ padding: 18 }}>
        {loadingDetail || !detail ? (
          <div style={{ color: "var(--muted)" }}>{t("common.loading")}</div>
        ) : (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 16 }}>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <h3 style={{ fontSize: "1.02rem" }}>{detail.id} &mdash; {t("live.diagnostics")}</h3>
                <span className="pill pill-sim">{detail.has_sensor ? t("common.simulatedIoT") : t("live.sensorless")}</span>
              </div>
              <p style={{ color: "var(--muted)", fontSize: "0.82rem" }}>{detail.risk_assessment?.explanation_summary}</p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, margin: "8px 0" }}>
                {patterns.map((p) => <span key={p} className="pill pill-aqua" style={{ fontSize: "0.66rem" }}>{p.replaceAll("_", " ")}</span>)}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 8 }}>
                <div className="activity-item">
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{t("live.waterTrend")}</div>
                  <strong>{waterTrend.direction || "--"}</strong>
                  <div style={{ fontSize: "0.76rem", color: "var(--aqua)" }}>
                    {waterTrend.rate_cm_per_hr != null ? `${waterTrend.rate_cm_per_hr} cm/hr` : "--"}
                  </div>
                </div>
                <div className="activity-item">
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{t("live.flowTrend")}</div>
                  <strong>{flowTrend.direction || "--"}</strong>
                  <div style={{ fontSize: "0.76rem", color: "var(--aqua)" }}>
                    {flowTrend.rate_lps_per_hr != null ? `${flowTrend.rate_lps_per_hr} L/s/hr` : "--"}
                  </div>
                </div>
              </div>
            </div>

            <div>
              <h3 style={{ fontSize: "1.02rem", marginBottom: 8 }}>{t("live.historicalReadings")} ({detail.recent_readings?.length || 0})</h3>
              {detail.recent_readings?.length ? (
                <div className="data-table-wrap" style={{ maxHeight: 220, overflowY: "auto" }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>{t("live.lastUpdated")}</th>
                        <th>{t("live.waterLevel")}</th>
                        <th>{t("live.flowRate")}</th>
                        <th>{t("live.rainfall")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.recent_readings.map((r) => (
                        <tr key={r.id}>
                          <td style={{ fontSize: "0.73rem" }}>{new Date(r.recorded_at).toLocaleString()}</td>
                          <td>{r.water_level_cm} cm</td>
                          <td>{r.flow_rate_lps} L/s</td>
                          <td>{r.rainfall_mm_hr} mm/hr</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="activity-item" style={{ color: "var(--muted)", fontSize: "0.82rem" }}>{t("live.noSensorMsg")}</div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
