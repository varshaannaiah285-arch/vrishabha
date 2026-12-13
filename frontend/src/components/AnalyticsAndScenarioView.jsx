import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Bot, Play, SlidersHorizontal } from "lucide-react";
import { dashboardApi } from "../services/api";

export default function AnalyticsAndScenarioView({
  viewMode = "both",
  onScenarioApplied = null,
}) {
  const { t, i18n } = useTranslation();

  const [rainMmHr, setRainMmHr] = useState(45);
  const [durationHrs, setDurationHrs] = useState(3);
  const [levelIncreaseCm, setLevelIncreaseCm] = useState(28);
  const [flowReductionPct, setFlowReductionPct] = useState(45);
  const [blockageSev, setBlockageSev] = useState("high");
  const [targetZone, setTargetZone] = useState("ALL");
  const [simResult, setSimResult] = useState(null);
  const [simLoading, setSimLoading] = useState(false);

  const [zoneFilter, setZoneFilter] = useState("");
  const [drainFilter, setDrainFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [analytics, setAnalytics] = useState(null);
  const [clickedEvent, setClickedEvent] = useState(null);

  async function loadAnalytics() {
    try {
      const data = await dashboardApi.getAnalyticsSeries({
        zone: zoneFilter || undefined,
        drain_id: drainFilter || undefined,
        risk_level: riskFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setAnalytics(data);
      if (data.points?.length) {
        setClickedEvent((prev) => {
          if (prev && data.points.some((p) => p.id === prev.id)) return prev;
          return data.points[data.points.length - 1];
        });
      } else {
        setClickedEvent(null);
      }
    } catch {
      // ignore transient error
    }
  }

  async function handleRunScenario(e) {
    if (e) e.preventDefault();
    setSimLoading(true);
    try {
      const res = await dashboardApi.runCustomScenario({
        rainfall_mm_hr: Number(rainMmHr),
        duration_hrs: Number(durationHrs),
        water_level_increase_cm: Number(levelIncreaseCm),
        flow_rate_reduction_pct: Number(flowReductionPct),
        blockage_severity: blockageSev,
        target_zone: targetZone,
        language: i18n.language || "en",
      });
      setSimResult(res);
      if (onScenarioApplied) onScenarioApplied(res);
    } finally {
      setSimLoading(false);
    }
  }

  useEffect(() => {
    loadAnalytics();
    handleRunScenario();
  }, []);

  useEffect(() => {
    handleRunScenario();
  }, [i18n.language]);

  useEffect(() => {
    loadAnalytics();
  }, [zoneFilter, drainFilter, riskFilter, dateFrom, dateTo]);

  function handleChartClick(state) {
    if (state?.activePayload?.length && state.activePayload[0]?.payload) {
      setClickedEvent(state.activePayload[0].payload);
      return;
    }
    if (state?.activeTooltipIndex != null && points[state.activeTooltipIndex]) {
      setClickedEvent(points[state.activeTooltipIndex]);
    }
  }

  function handleComparisonBarClick(barData) {
    const payload = barData?.payload || barData;
    if (!payload?.drain_id) return;
    const matchPt = [...points].reverse().find((p) => p.drain_id === payload.drain_id);
    if (matchPt) {
      setClickedEvent(matchPt);
    } else {
      setClickedEvent({
        date: new Date().toISOString().slice(0, 10),
        time: "Latest",
        drain_id: payload.drain_id,
        zone: payload.zone,
        rainfall_mm_hr: 0,
        water_level_cm: payload.water_level_cm || 0,
        risk_pct: payload.risk_pct || 0,
        risk_status: payload.risk_status || "unknown",
        incident_occurred: (payload.historical_incidents || 0) > 0,
        related_report_id: null,
      });
    }
  }

  const zones = analytics?.available_zones || [];
  const drainsList = analytics?.available_drains || [];
  const points = analytics?.points || [];
  const comparison = analytics?.drain_comparison || [];
  const riskDist = analytics?.risk_distribution || {};
  const riskDistArray = [
    { name: t("common.risk.low"), count: riskDist.low || 0 },
    { name: t("common.risk.moderate"), count: riskDist.moderate || 0 },
    { name: t("common.risk.high"), count: riskDist.high || 0 },
    { name: t("common.risk.critical"), count: riskDist.critical || 0 },
    { name: t("common.risk.unknown"), count: riskDist.unknown || 0 },
  ];

  const showScenario = viewMode === "scenario" || viewMode === "both";
  const showAnalytics = viewMode === "analytics" || viewMode === "both";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {showScenario && (
        <div className="glass-card" style={{ padding: 18 }}>
          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 14 }}>
            <div>
              <h2 style={{ fontSize: "1.15rem", display: "flex", alignItems: "center", gap: 8 }}>
                <SlidersHorizontal size={18} color="#A98BFF" /> {t("scenario.title")}
              </h2>
              <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "4px 0 0" }}>{t("scenario.subtitle")}</p>
            </div>
            <span className="pill pill-sim">{t("scenario.badge")}</span>
          </div>

          <form onSubmit={handleRunScenario} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 10, marginBottom: 14 }}>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("scenario.rainfallIntensity")} ({rainMmHr} mm/hr)</label>
              <input type="range" min="0" max="120" value={rainMmHr} onChange={(e) => setRainMmHr(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("scenario.duration")} ({durationHrs} h)</label>
              <input type="range" min="0.5" max="12" step="0.5" value={durationHrs} onChange={(e) => setDurationHrs(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("scenario.waterRise")} (+{levelIncreaseCm} cm)</label>
              <input type="range" min="0" max="80" value={levelIncreaseCm} onChange={(e) => setLevelIncreaseCm(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("scenario.flowReduction")} ({flowReductionPct}%)</label>
              <input type="range" min="0" max="90" value={flowReductionPct} onChange={(e) => setFlowReductionPct(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("scenario.blockageSeverity")}</label>
              <select className="input-control" value={blockageSev} onChange={(e) => setBlockageSev(e.target.value)}>
                <option value="none">{t("scenario.sevNone")}</option>
                <option value="low">{t("scenario.sevLow")}</option>
                <option value="moderate">{t("scenario.sevModerate")}</option>
                <option value="high">{t("scenario.sevHigh")}</option>
                <option value="critical">{t("scenario.sevCritical")}</option>
              </select>
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("scenario.targetZone")}</label>
              <select className="input-control" value={targetZone} onChange={(e) => setTargetZone(e.target.value)}>
                <option value="ALL">{t("scenario.allZones")}</option>
                {zones.map((z) => <option key={z} value={z}>{z}</option>)}
              </select>
            </div>
            <div style={{ display: "flex", alignItems: "flex-end" }}>
              <button type="submit" className="btn btn-aqua btn-sm" style={{ width: "100%" }} disabled={simLoading}>
                <Play size={14} /> {simLoading ? t("scenario.calculating") : t("scenario.applyScenario")}
              </button>
            </div>
          </form>

          {simResult && (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div className="risk-tiles" style={{ marginTop: 0 }}>
                <div className="risk-tile">
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{t("scenario.baselineRisk")}</div>
                  <strong style={{ fontSize: "1.4rem" }}>{simResult.baseline_risk_pct}%</strong>
                </div>
                <div className="risk-tile">
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{t("scenario.simulatedRisk")}</div>
                  <strong style={{ fontSize: "1.4rem", color: "#FB923C" }}>{simResult.simulated_risk_pct}%</strong>
                </div>
                <div className="risk-tile">
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{t("scenario.riskChange")}</div>
                  <strong style={{ fontSize: "1.3rem", color: "#F87171" }}>+{simResult.percentage_point_change} pp</strong>
                  <div style={{ fontSize: "0.7rem", color: "var(--muted)" }}>({simResult.relative_change_pct}% {t("scenario.relativeIncrease")})</div>
                </div>
                <div className="risk-tile">
                  <div style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{t("scenario.predictedCategory")}</div>
                  <strong style={{ fontSize: "1.3rem", color: "#D9BFFF" }}>{t(`common.risk.${simResult.risk_category}`)}</strong>
                </div>
              </div>

              <div className="dash-grid-2">
                <div className="activity-item" style={{ height: 250 }}>
                  <div style={{ fontWeight: 700, fontSize: "0.85rem", marginBottom: 6 }}>{t("scenario.comparisonTitle")}</div>
                  <ResponsiveContainer width="100%" height={200}>
                    <BarChart data={simResult.per_location_comparison}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,139,255,0.18)" />
                      <XAxis dataKey="drain_id" stroke="#EAE0FF" fontSize={11} />
                      <YAxis stroke="#EAE0FF" fontSize={11} domain={[0, 100]} />
                      <Tooltip contentStyle={{ background: "#1B1038", border: "1px solid #A98BFF", borderRadius: 10, color: "#FFFFFF" }} />
                      <Legend />
                      <Bar dataKey="baseline_risk_pct" name={t("scenario.baselineRisk")} fill="#60A5FA" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="simulated_risk_pct" name={t("scenario.simulatedRisk")} fill="#B65CFF" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="activity-item">
                  <div style={{ fontWeight: 700, fontSize: "0.85rem", marginBottom: 6 }}>
                    {t("scenario.escalatingTitle")} ({simResult.increased_locations.length})
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 5, maxHeight: 110, overflowY: "auto", marginBottom: 8 }}>
                    {simResult.increased_locations.map((loc) => (
                      <div key={loc.drain_id} style={{ fontSize: "0.78rem", display: "flex", justifyContent: "space-between" }}>
                        <span>{loc.drain_id} ({loc.zone})</span>
                        <strong style={{ color: "#FB923C" }}>{loc.baseline_risk_pct}% &rarr; {loc.simulated_risk_pct}% (+{loc.percentage_point_change} pp)</strong>
                      </div>
                    ))}
                  </div>
                  <div style={{ borderTop: "1px solid var(--glass-border)", paddingTop: 8, fontSize: "0.78rem", color: "#EAE0FF" }}>
                    {simResult.recommended_actions.map((act) => <div key={act}>&bull; {act}</div>)}
                  </div>
                  <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 6 }}>{simResult.prediction_disclaimer}</div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {showAnalytics && (
        <div className="glass-card" style={{ padding: 18 }}>
          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 12 }}>
            <div>
              <h2 style={{ fontSize: "1.15rem" }}>{t("analytics.title")}</h2>
              <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "4px 0 0" }}>{t("analytics.subtitle")}</p>
            </div>
            <span className="pill pill-sim">{t("analytics.badge")}</span>
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 14 }}>
            <select className="input-control" style={{ width: "auto", padding: "6px 9px" }} value={zoneFilter} onChange={(e) => setZoneFilter(e.target.value)}>
              <option value="">{t("analytics.allZones")}</option>
              {zones.map((z) => <option key={z} value={z}>{z}</option>)}
            </select>
            <select className="input-control" style={{ width: "auto", padding: "6px 9px" }} value={drainFilter} onChange={(e) => setDrainFilter(e.target.value)}>
              <option value="">{t("analytics.allDrains")}</option>
              {drainsList.map((d) => <option key={d.id} value={d.id}>{d.id} &mdash; {d.name}</option>)}
            </select>
            <select className="input-control" style={{ width: "auto", padding: "6px 9px" }} value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
              <option value="">{t("analytics.allRisks")}</option>
              <option value="critical">{t("common.risk.critical")}</option>
              <option value="high">{t("common.risk.high")}</option>
              <option value="moderate">{t("common.risk.moderate")}</option>
              <option value="low">{t("common.risk.low")}</option>
            </select>
            <input type="date" className="input-control" style={{ width: "auto", padding: "6px 9px" }} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
            <input type="date" className="input-control" style={{ width: "auto", padding: "6px 9px" }} value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>

          {clickedEvent && (
            <div className="activity-item" style={{ marginBottom: 14, borderColor: "var(--aqua)" }}>
              <div style={{ fontWeight: 700, color: "var(--aqua)", fontSize: "0.84rem", marginBottom: 6 }}>{t("analytics.eventTitle")}</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 8, fontSize: "0.8rem" }}>
                <div><strong>{t("analytics.dateTime")}:</strong> {clickedEvent.date} {clickedEvent.time}</div>
                <div><strong>{t("analytics.location")}:</strong> {clickedEvent.drain_id} ({clickedEvent.zone})</div>
                <div><strong>{t("analytics.rainfall")}:</strong> {clickedEvent.rainfall_mm_hr} mm/hr</div>
                <div><strong>{t("analytics.waterLevel")}:</strong> {clickedEvent.water_level_cm} cm</div>
                <div><strong>{t("analytics.riskPct")}:</strong> {clickedEvent.risk_pct}% ({t(`common.risk.${clickedEvent.risk_status}`, clickedEvent.risk_status)})</div>
                <div><strong>{t("analytics.incidentFlag")}:</strong> {clickedEvent.incident_occurred ? t("analytics.incidentYes") : t("analytics.incidentNo")}</div>
                <div><strong>{t("analytics.linkedReport")}:</strong> {clickedEvent.related_report_id || t("common.none")}</div>
              </div>
            </div>
          )}

          <div className="dash-grid-2">
            <div className="activity-item" style={{ height: 255 }}>
              <div style={{ fontWeight: 700, fontSize: "0.85rem", marginBottom: 6 }}>{t("analytics.rainChart")}</div>
              <ResponsiveContainer width="100%" height={205}>
                <AreaChart data={points} onClick={handleChartClick}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,139,255,0.18)" />
                  <XAxis dataKey="time" stroke="#EAE0FF" fontSize={10} />
                  <YAxis stroke="#EAE0FF" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#1B1038", border: "1px solid #A98BFF", borderRadius: 10, color: "#FFFFFF" }} />
                  <Area type="monotone" dataKey="rainfall_mm_hr" name={t("analytics.rainfall")} stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.24} activeDot={{ r: 6, onClick: (_e, d) => d?.payload && setClickedEvent(d.payload) }} />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="activity-item" style={{ height: 255 }}>
              <div style={{ fontWeight: 700, fontSize: "0.85rem", marginBottom: 6 }}>{t("analytics.waterFlowChart")}</div>
              <ResponsiveContainer width="100%" height={205}>
                <LineChart data={points} onClick={handleChartClick}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,139,255,0.18)" />
                  <XAxis dataKey="time" stroke="#EAE0FF" fontSize={10} />
                  <YAxis stroke="#EAE0FF" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#1B1038", border: "1px solid #A98BFF", borderRadius: 10, color: "#FFFFFF" }} />
                  <Legend />
                  <Line type="monotone" dataKey="water_level_cm" name={t("analytics.waterLevel")} stroke="#B65CFF" strokeWidth={2.2} dot={{ r: 3 }} activeDot={{ r: 6, onClick: (_e, d) => d?.payload && setClickedEvent(d.payload) }} />
                  <Line type="monotone" dataKey="flow_rate_lps" name={t("live.flowRate")} stroke="#38BDF8" strokeWidth={2.2} dot={{ r: 3 }} activeDot={{ r: 6, onClick: (_e, d) => d?.payload && setClickedEvent(d.payload) }} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="activity-item" style={{ height: 255 }}>
              <div style={{ fontWeight: 700, fontSize: "0.85rem", marginBottom: 6 }}>{t("analytics.comparisonChart")}</div>
              <ResponsiveContainer width="100%" height={205}>
                <BarChart data={comparison}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,139,255,0.18)" />
                  <XAxis dataKey="drain_id" stroke="#EAE0FF" fontSize={11} />
                  <YAxis stroke="#EAE0FF" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#1B1038", border: "1px solid #A98BFF", borderRadius: 10, color: "#FFFFFF" }} />
                  <Legend />
                  <Bar dataKey="risk_pct" name={t("analytics.riskPct")} fill="#FB923C" radius={[4, 4, 0, 0]} onClick={handleComparisonBarClick} style={{ cursor: "pointer" }} />
                  <Bar dataKey="historical_incidents" name={t("analytics.incidentFlag")} fill="#A98BFF" radius={[4, 4, 0, 0]} onClick={handleComparisonBarClick} style={{ cursor: "pointer" }} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="activity-item" style={{ height: 255 }}>
              <div style={{ fontWeight: 700, fontSize: "0.85rem", marginBottom: 6 }}>{t("analytics.distChart")}</div>
              <ResponsiveContainer width="100%" height={205}>
                <BarChart data={riskDistArray}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,139,255,0.18)" />
                  <XAxis dataKey="name" stroke="#EAE0FF" fontSize={11} />
                  <YAxis stroke="#EAE0FF" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={{ background: "#1B1038", border: "1px solid #A98BFF", borderRadius: 10, color: "#FFFFFF" }} />
                  <Bar dataKey="count" name={t("map.drainNodes")} fill="#60A5FA" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
