import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { LocateFixed, Search } from "lucide-react";
import L from "../utils/leafletSetup";
import "leaflet.markercluster";

const RISK_COLORS = {
  low: "#38BDF8",
  moderate: "#FBBF24",
  high: "#FB923C",
  critical: "#F87171",
  unknown: "#94A3B8",
};

function escapeHtml(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function buildDrainDivIcon(drain) {
  const status = drain.risk_assessment?.risk_status || "unknown";
  const color = RISK_COLORS[status] || RISK_COLORS.unknown;
  const isSensor = drain.has_sensor;
  const ringStyle = isSensor
    ? `border: 2.5px solid #FFFFFF; border-radius: 50%;`
    : `border: 2.5px dashed #F59E0B; border-radius: 7px;`;

  return L.divIcon({
    className: "vrs-custom-pin",
    html: `<div style="width:24px;height:24px;background:${color};${ringStyle}box-shadow:0 3px 10px rgba(15,23,42,0.28);display:flex;align-items:center;justify-content:center;font-size:10px;font-weight:800;color:#FFFFFF;">${isSensor ? "S" : "P"}</div>`,
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });
}

function buildReportDivIcon(rep) {
  const sev = (rep.linked_risk_level || rep.severity_reported || "moderate").toLowerCase();
  const color = RISK_COLORS[sev] || "#D97706";
  return L.divIcon({
    className: "vrs-report-pin",
    html: `<div style="width:16px;height:16px;background:#FFFFFF;border:2.5px solid ${color};border-radius:4px;transform:rotate(45deg);box-shadow:0 2px 8px rgba(15,23,42,0.35);"></div>`,
    iconSize: [16, 16],
    iconAnchor: [8, 8],
  });
}

export default function DrainageMap({
  drains = [],
  reports = [],
  height = 420,
  fullScreenMode = false,
  defaultLayer = "all",
  defaultShowDrains = true,
  defaultShowReports = true,
  defaultShowRiskMarkers = true,
  defaultView = "catchment",
  onSelectLocation = null,
}) {
  const { t } = useTranslation();
  const mapElRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const clusterGroupRef = useRef(null);
  const overlayGroupRef = useRef(null);
  const gpsMarkerRef = useRef(null);

  const [selectedDrain, setSelectedDrain] = useState(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [riskFilter, setRiskFilter] = useState("all");
  const [activeLayer, setActiveLayer] = useState(defaultLayer);
  const [showDrains, setShowDrains] = useState(defaultShowDrains);
  const [showReports, setShowReports] = useState(defaultShowReports);
  const [showHotspots, setShowHotspots] = useState(defaultShowRiskMarkers);
  const [showAlerts, setShowAlerts] = useState(true);
  const [showSensorOnly, setShowSensorOnly] = useState(false);
  const [gpsStatus, setGpsStatus] = useState("");

  const filteredDrains = useMemo(() => {
    return (drains || []).filter((d) => {
      const st = d.risk_assessment?.risk_status || "unknown";
      if (riskFilter !== "all" && st !== riskFilter) return false;
      if (showSensorOnly && !d.has_sensor) return false;
      if (activeLayer === "hotspots" && !["moderate", "high", "critical"].includes(st)) return false;
      if (activeLayer === "alerts" && !(d.active_alerts_count > 0)) return false;
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase();
        const hit =
          d.id.toLowerCase().includes(q) ||
          d.name.toLowerCase().includes(q) ||
          d.zone.toLowerCase().includes(q);
        if (!hit) return false;
      }
      return true;
    });
  }, [drains, riskFilter, showSensorOnly, activeLayer, searchTerm]);

  const filteredReports = useMemo(() => {
    return (reports || []).filter((r) => {
      if (r.latitude == null || r.longitude == null) return false;
      if (riskFilter !== "all" && (r.linked_risk_level || r.severity_reported) !== riskFilter) return false;
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase();
        if (!r.location_text.toLowerCase().includes(q) && !(r.zone || "").toLowerCase().includes(q)) return false;
      }
      return true;
    });
  }, [reports, riskFilter, searchTerm]);

  useEffect(() => {
    if (!mapElRef.current || mapInstanceRef.current) return;

    const map = L.map(mapElRef.current, {
      center: [12.9718, 77.5946],
      zoom: defaultView === "city" ? 12 : 13,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const cluster =
      typeof L.markerClusterGroup === "function"
        ? L.markerClusterGroup({ maxClusterRadius: 34, disableClusteringAtZoom: 14 })
        : L.layerGroup();
    const overlays = L.layerGroup();

    map.addLayer(cluster);
    map.addLayer(overlays);

    mapInstanceRef.current = map;
    clusterGroupRef.current = cluster;
    overlayGroupRef.current = overlays;

    setTimeout(() => map.invalidateSize(), 120);

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapInstanceRef.current;
    const cluster = clusterGroupRef.current;
    const overlays = overlayGroupRef.current;
    if (!map || !cluster || !overlays) return;

    cluster.clearLayers();
    overlays.clearLayers();

    if (showDrains && activeLayer !== "reports") {
      filteredDrains.forEach((d) => {
        const assess = d.risk_assessment || {};
        const reading = d.latest_reading;
        const st = assess.risk_status || "unknown";
        const riskPct = assess.risk_score !== null && assess.risk_score !== undefined ? `${assess.risk_score}%` : t("common.risk.unknown");
        const waterLvl = reading ? `${reading.water_level_cm} cm (${t("common.simulated")})` : t("live.sensorless");
        const rainVal = reading ? `${reading.rainfall_mm_hr} mm/hr` : t("common.noData");
        const updatedAt = reading?.recorded_at || assess.assessed_at || d.updated_at;
        const modeLabel = d.has_sensor ? t("map.sensorMode") : t("map.sensorlessMode");

        const marker = L.marker([d.latitude, d.longitude], { icon: buildDrainDivIcon(d) });
        marker.bindPopup(`
          <div style="min-width:225px;font-size:12px;line-height:1.45;color:#25213A;">
            <div style="font-weight:700;font-size:13px;color:#7653B5;">${escapeHtml(d.id)} &mdash; ${escapeHtml(d.name)}</div>
            <div style="color:#68627B;margin-bottom:6px;">${escapeHtml(d.zone)} &bull; ${escapeHtml(modeLabel)}</div>
            <div><strong>${escapeHtml(t("map.riskPct"))}:</strong> ${escapeHtml(riskPct)} (${escapeHtml(t(`common.risk.${st}`))})</div>
            <div><strong>${escapeHtml(t("map.waterLevel"))}:</strong> ${escapeHtml(waterLvl)}</div>
            <div><strong>${escapeHtml(t("map.rainfall"))}:</strong> ${escapeHtml(rainVal)}</div>
            <div><strong>${escapeHtml(t("map.updated"))}:</strong> ${updatedAt ? new Date(updatedAt).toLocaleString() : "--"}</div>
          </div>
        `);

        marker.on("click", () => {
          setSelectedDrain(d);
          if (onSelectLocation) onSelectLocation(d);
        });

        cluster.addLayer(marker);

        if (showHotspots && ["high", "critical", "moderate"].includes(st)) {
          L.circle([d.latitude, d.longitude], {
            radius: st === "critical" ? 260 : 180,
            color: RISK_COLORS[st],
            fillColor: RISK_COLORS[st],
            fillOpacity: 0.14,
            weight: 1.5,
          }).addTo(overlays);
        }

        if (showAlerts && d.active_alerts_count > 0) {
          L.circleMarker([d.latitude, d.longitude], {
            radius: 19,
            color: "#F87171",
            fillOpacity: 0,
            weight: 2,
            dashArray: "4 3",
          }).addTo(overlays);
        }
      });
    }

    if (showReports && activeLayer !== "alerts") {
      filteredReports.forEach((rep) => {
        const marker = L.marker([rep.latitude, rep.longitude], { icon: buildReportDivIcon(rep) });
        marker.bindPopup(`
          <div style="min-width:210px;font-size:12px;">
            <div style="font-weight:700;color:#FBBF24;">${escapeHtml(rep.report_code || `RPT-${rep.id}`)}</div>
            <div><strong>${escapeHtml(t("analytics.location"))}:</strong> ${escapeHtml(rep.location_text)}</div>
            <div><strong>${escapeHtml(t("reports.colStatus"))}:</strong> ${escapeHtml(t(`common.reportStatus.${rep.status}`, rep.status))}</div>
            <div style="margin-top:4px;">${escapeHtml(rep.description)}</div>
          </div>
        `);
        marker.addTo(overlays);
      });
    }

    if (!selectedDrain && filteredDrains.length) {
      setSelectedDrain(filteredDrains[0]);
    }
  }, [filteredDrains, filteredReports, showDrains, showReports, showHotspots, showAlerts, activeLayer, t]);

  function handleLocateMe() {
    if (!navigator.geolocation) {
      setGpsStatus(t("map.gpsUnsupported"));
      return;
    }
    setGpsStatus(t("map.gpsRequesting"));
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = [pos.coords.latitude, pos.coords.longitude];
        setGpsStatus(`${t("map.gpsActive")}: ${coords[0].toFixed(4)}, ${coords[1].toFixed(4)}`);
        const map = mapInstanceRef.current;
        if (map) {
          if (gpsMarkerRef.current) gpsMarkerRef.current.remove();
          gpsMarkerRef.current = L.circleMarker(coords, {
            radius: 9,
            color: "#FFFFFF",
            fillColor: "#7653B5",
            fillOpacity: 0.95,
            weight: 3,
          }).addTo(map);
          map.setView(coords, 14);
        }
      },
      () => setGpsStatus(t("map.gpsDenied")),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }

  const activeSel = selectedDrain || filteredDrains[0] || null;
  const selStatus = activeSel?.risk_assessment?.risk_status || "unknown";

  return (
    <div className="glass-card" style={{ padding: 16 }}>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <h3 style={{ fontSize: "1.02rem" }}>
          {fullScreenMode ? t("map.title") : t("map.overviewMapTitle")}
        </h3>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-aqua btn-sm" onClick={handleLocateMe}>
            <LocateFixed size={14} /> {t("map.locateMe")}
          </button>
          {gpsStatus && <span className="pill pill-aqua" style={{ fontSize: "0.68rem" }}>{gpsStatus}</span>}
        </div>
      </div>

      {/* Filters Bar */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 10, alignItems: "center" }}>
        <div className="input-wrap" style={{ minWidth: 180, flex: "1 1 180px", maxWidth: 250 }}>
          <Search size={14} style={{ position: "absolute", left: 10, color: "var(--muted)" }} />
          <input
            type="text"
            className="input-control"
            style={{ paddingLeft: 30, paddingTop: 6, paddingBottom: 6, fontSize: "0.82rem" }}
            placeholder={t("map.searchPlaceholder")}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>

        <select className="input-control" style={{ width: "auto", padding: "6px 9px", fontSize: "0.82rem" }} value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
          <option value="all">{t("map.allRisks")}</option>
          <option value="critical">{t("common.risk.critical")}</option>
          <option value="high">{t("common.risk.high")}</option>
          <option value="moderate">{t("common.risk.moderate")}</option>
          <option value="low">{t("common.risk.low")}</option>
          <option value="unknown">{t("common.risk.unknown")}</option>
        </select>

        <select className="input-control" style={{ width: "auto", padding: "6px 9px", fontSize: "0.82rem" }} value={activeLayer} onChange={(e) => setActiveLayer(e.target.value)}>
          <option value="all">{t("map.allLayers")}</option>
          <option value="drains">{t("map.drainNodes")}</option>
          <option value="hotspots">{t("map.hotspots")}</option>
          <option value="alerts">{t("map.alerts")}</option>
          <option value="reports">{t("map.citizenReports")}</option>
        </select>

        <label style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: "0.76rem", color: "var(--muted)" }}>
          <input type="checkbox" checked={showDrains} onChange={(e) => setShowDrains(e.target.checked)} /> {t("map.drainNodes")}
        </label>
        <label style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: "0.76rem", color: "var(--muted)" }}>
          <input type="checkbox" checked={showHotspots} onChange={(e) => setShowHotspots(e.target.checked)} /> {t("map.hotspots")}
        </label>
        <label style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: "0.76rem", color: "var(--muted)" }}>
          <input type="checkbox" checked={showReports} onChange={(e) => setShowReports(e.target.checked)} /> {t("map.citizenReports")}
        </label>
        <label style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: "0.76rem", color: "var(--muted)" }}>
          <input type="checkbox" checked={showSensorOnly} onChange={(e) => setShowSensorOnly(e.target.checked)} /> {t("map.sensorCoverage")}
        </label>
      </div>

      {/* Map + Side Info */}
      <div style={{ display: "grid", gridTemplateColumns: fullScreenMode ? "minmax(0, 1.85fr) minmax(260px, 1fr)" : "1fr", gap: 12 }}>
        <div style={{ borderRadius: 12, overflow: "hidden", border: "1px solid var(--glass-border)", minHeight: height }}>
          <div ref={mapElRef} style={{ width: "100%", height }} />
        </div>

        <aside className="activity-item" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 8 }}>
          {activeSel ? (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                <div>
                  <span style={{ fontSize: "0.74rem", color: "var(--aqua)", fontWeight: 700 }}>{activeSel.id}</span>
                  <strong style={{ display: "block", fontSize: "0.94rem" }}>{activeSel.name}</strong>
                  <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{activeSel.zone}</span>
                </div>
                <span className="pill" style={{ fontSize: "0.66rem", borderColor: RISK_COLORS[selStatus], color: RISK_COLORS[selStatus] }}>
                  {t(`common.risk.${selStatus}`)}
                </span>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))", gap: 8, marginTop: 10, fontSize: "0.8rem" }}>
                <div className="risk-tile" style={{ padding: 8 }}>
                  <div style={{ color: "var(--muted)", fontSize: "0.7rem" }}>{t("map.riskPct")}</div>
                  <strong>{activeSel.risk_assessment?.risk_score != null ? `${activeSel.risk_assessment.risk_score}%` : t("common.risk.unknown")}</strong>
                </div>
                <div className="risk-tile" style={{ padding: 8 }}>
                  <div style={{ color: "var(--muted)", fontSize: "0.7rem" }}>{t("map.mode")}</div>
                  <strong>{activeSel.has_sensor ? t("map.sensorMode") : t("map.sensorlessMode")}</strong>
                </div>
                <div className="risk-tile" style={{ padding: 8 }}>
                  <div style={{ color: "var(--muted)", fontSize: "0.7rem" }}>{t("map.waterLevel")}</div>
                  <strong>{activeSel.latest_reading ? `${activeSel.latest_reading.water_level_cm} cm` : t("live.sensorless")}</strong>
                </div>
                <div className="risk-tile" style={{ padding: 8 }}>
                  <div style={{ color: "var(--muted)", fontSize: "0.7rem" }}>{t("map.priority")}</div>
                  <strong>{activeSel.risk_assessment?.cleaning_priority_score ?? "--"}/100</strong>
                </div>
              </div>
            </div>
          ) : (
            <div style={{ color: "var(--muted)", fontSize: "0.84rem" }}>{t("map.selectPrompt")}</div>
          )}

          {/* Legend */}
          <div style={{ borderTop: "1px solid var(--glass-border)", paddingTop: 8, fontSize: "0.74rem", color: "var(--muted)", display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
            <strong style={{ color: "var(--soft-white)" }}>{t("map.legend")}:</strong>
            {Object.entries(RISK_COLORS).map(([k, c]) => (
              <span key={k} style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 9, height: 9, borderRadius: "50%", background: c }} /> {t(`common.risk.${k}`)}
              </span>
            ))}
          </div>
        </aside>
      </div>
    </div>
  );
}
