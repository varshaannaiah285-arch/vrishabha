import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Bot,
  Camera,
  ChevronDown,
  Droplets,
  Flame,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Menu,
  MessageSquareWarning,
  Mic,
  Radio,
  Settings,
  ShieldAlert,
  SlidersHorizontal,
  User,
  Wrench,
  X,
} from "lucide-react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import AIAssistantView from "../components/AIAssistantView";
import { AlertsView, MaintenanceView } from "../components/AlertsAndMaintenanceView";
import AnalyticsAndScenarioView from "../components/AnalyticsAndScenarioView";
import BrandLogo from "../components/BrandLogo";
import CitizenReportsView from "../components/CitizenReportsView";
import DrainageMap from "../components/DrainageMap";
import LanguageSwitcher from "../components/LanguageSwitcher";
import LiveMonitoringView from "../components/LiveMonitoringView";
import SettingsView from "../components/SettingsView";
import { useAuth } from "../context/AuthContext";
import { dashboardApi } from "../services/api";

const NAV_ITEMS = [
  { id: "overview", path: "/dashboard", labelKey: "nav.overview", icon: LayoutDashboard },
  { id: "liveMonitoring", path: "/dashboard/monitoring", labelKey: "nav.liveMonitoring", icon: Radio },
  { id: "interactiveMap", path: "/dashboard/map", labelKey: "nav.interactiveMap", icon: MapIcon },
  { id: "citizenReports", path: "/dashboard/reports", labelKey: "nav.citizenReports", icon: MessageSquareWarning },
  { id: "scenarioSimulation", path: "/dashboard/simulation", labelKey: "nav.scenarioSimulation", icon: SlidersHorizontal },
  { id: "analytics", path: "/dashboard/analytics", labelKey: "nav.analytics", icon: BarChart3 },
  { id: "alerts", path: "/dashboard/alerts", labelKey: "nav.alerts", icon: Bell },
  { id: "maintenance", path: "/dashboard/maintenance", labelKey: "nav.maintenance", icon: Wrench },
  { id: "settings", path: "/dashboard/settings", labelKey: "nav.settings", icon: Settings },
];

const RISK_COLORS = {
  low: "#7653B5",
  moderate: "#D97706",
  high: "#EA580C",
  critical: "#DC2626",
  unknown: "#68627B",
};

function CircularRiskRing({ percent = 0, status = "moderate", label }) {
  const radius = 50;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, Number(percent) || 0));
  const offset = circumference - (clamped / 100) * circumference;
  const color = RISK_COLORS[status] || "#7653B5";

  return (
    <div style={{ position: "relative", width: 128, height: 128, flexShrink: 0 }}>
      <svg width="128" height="128" viewBox="0 0 128 128">
        <circle cx="64" cy="64" r={radius} fill="none" stroke="#E5DDFB" strokeWidth="11" />
        <circle
          cx="64"
          cy="64"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="11"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform="rotate(-90 64 64)"
        />
      </svg>
      <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", textAlign: "center" }}>
        <strong style={{ fontSize: "1.45rem", lineHeight: 1.1 }}>{Math.round(clamped)}%</strong>
        <span style={{ fontSize: "0.66rem", color: "var(--muted)", marginTop: 2 }}>{label}</span>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { t, i18n } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [profileUser, setProfileUser] = useState(user);
  const [summary, setSummary] = useState(null);
  const [reports, setReports] = useState([]);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [aiMobileOpen, setAiMobileOpen] = useState(false);
  const [assistantAction, setAssistantAction] = useState({ type: null, seq: 0 });
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [trendWindow, setTrendWindow] = useState("24h");

  // Shared context passed to right-side AI Assistant
  const [selectedDrainId, setSelectedDrainId] = useState(null);
  const [selectedReportId, setSelectedReportId] = useState(null);
  const [selectedAlertId, setSelectedAlertId] = useState(null);
  const [activeScenario, setActiveScenario] = useState(null);

  const currentNav = NAV_ITEMS.find((n) => n.path === location.pathname) || NAV_ITEMS[0];

  useEffect(() => {
    setProfileUser(user);
  }, [user]);

  async function loadDashboard() {
    setError("");
    try {
      const [sumData, repData, userPrefs] = await Promise.all([
        dashboardApi.getSummary(),
        dashboardApi.getReports(),
        dashboardApi.getSettings().catch(() => null),
      ]);
      setSummary(sumData);
      setReports(repData);
      if (userPrefs) {
        setSettings(userPrefs);
        document.body.setAttribute("data-theme", userPrefs.theme_mode || "light");
        if (userPrefs.language && userPrefs.language !== i18n.language) {
          await i18n.changeLanguage(userPrefs.language);
        }
      }
    } catch (err) {
      if (err.status === 401) {
        await logout();
        navigate("/login", { replace: true });
        return;
      }
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
    return () => {
      document.body.removeAttribute("data-theme");
    };
  }, []);

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  const localeTag =
    i18n.language === "kn" ? "kn-IN" : i18n.language === "hi" ? "hi-IN" : i18n.language === "te" ? "te-IN" : i18n.language === "ta" ? "ta-IN" : "en-IN";
  const todayFormatted =
    settings?.date_format === "YYYY-MM-DD"
      ? new Date().toISOString().slice(0, 10)
      : new Date().toLocaleDateString(localeTag, { weekday: "short", day: "numeric", month: "short", year: "numeric" });

  const metrics = summary?.metrics || {};
  const riskOverview = summary?.risk_overview || {};
  const charts = summary?.charts || {};
  const activity = summary?.recent_activity || {};
  const drains = summary?.drains_preview || [];

  // Compute overall flood risk percentage from active drain risk assessments
  const scoredDrains = drains.filter((d) => d.risk_assessment?.risk_score != null);
  const avgRiskPct = scoredDrains.length
    ? Math.round(scoredDrains.reduce((acc, d) => acc + Number(d.risk_assessment.risk_score), 0) / scoredDrains.length)
    : 0;
  const overallStatus = riskOverview.overall_status || "moderate";

  const filteredNotifs = (activity.alerts || []).filter((al) => {
    if (!settings) return true;
    if (al.severity === "critical" && !settings.notify_critical) return false;
    if (al.severity === "high" && !settings.notify_high) return false;
    return true;
  });

  const metricCards = [
    { label: t("dashboard.metrics.totalDrains"), value: metrics.total_drains ?? "--", desc: t("dashboard.metrics.totalDrainsDesc"), icon: Droplets, accent: "#7653B5" },
    { label: t("dashboard.metrics.sensorMonitored"), value: metrics.sensor_monitored ?? "--", desc: t("dashboard.metrics.sensorMonitoredDesc"), icon: Activity, accent: "#5B6EE1", simulated: true },
    { label: t("dashboard.metrics.hotspots"), value: metrics.potential_blockage_hotspots ?? "--", desc: t("dashboard.metrics.hotspotsDesc"), icon: Flame, accent: "#EA580C" },
    { label: t("dashboard.metrics.highRisk"), value: metrics.high_risk_locations ?? "--", desc: t("dashboard.metrics.highRiskDesc"), icon: ShieldAlert, accent: "#DC2626" },
    { label: t("dashboard.metrics.activeAlerts"), value: metrics.active_alerts ?? "--", desc: t("dashboard.metrics.activeAlertsDesc"), icon: AlertTriangle, accent: "#D97706" },
    { label: t("dashboard.metrics.pendingMaint"), value: metrics.pending_maintenance ?? "--", desc: t("dashboard.metrics.pendingMaintDesc"), icon: Wrench, accent: "#5E3F99" },
  ];

  const miniSeries = (charts.telemetry_series || []).slice(trendWindow === "24h" ? -8 : trendWindow === "7d" ? -14 : -20);

  function renderOverview() {
    return (
      <>
        <div className="glass-card" style={{ padding: "10px 14px", display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
          <div style={{ fontSize: "0.8rem" }}>{t("dashboard.prototypeNotice")}</div>
          <span className="pill pill-sim">{t("common.demoCatchment")}</span>
        </div>

        {/* Main 2-Part Overview matching Reference Image: Prominent Map Left + Risk Overview & Recent Alerts Right */}
        <div className="overview-hero-grid">
          <DrainageMap
            drains={drains}
            reports={reports}
            height={445}
            defaultView={settings?.map_default_view || "catchment"}
            defaultLayer={settings?.map_default_layer || "all"}
            defaultShowDrains={settings?.show_drain_nodes ?? true}
            defaultShowReports={settings?.show_citizen_reports ?? true}
            defaultShowRiskMarkers={settings?.show_risk_markers ?? true}
            onSelectLocation={(d) => setSelectedDrainId(d.id)}
          />

          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {/* Risk Overview Card with Circular Progress Indicator + Rainfall & Water-Level Mini-Trend */}
            <div className="glass-card" style={{ padding: 16 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 10 }}>
                <h3 style={{ fontSize: "1rem" }}>{t("dashboard.riskOverview")}</h3>
                <div className="lang-pills" style={{ flexShrink: 0, whiteSpace: "nowrap" }}>
                  {["24h", "7d", "30d"].map((w) => (
                    <button key={w} type="button" className={`lang-pill-btn ${trendWindow === w ? "active" : ""}`} onClick={() => setTrendWindow(w)}>
                      {w}
                    </button>
                  ))}
                </div>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
                <CircularRiskRing
                  percent={activeScenario ? activeScenario.simulated_risk_pct : avgRiskPct}
                  status={activeScenario ? activeScenario.risk_category : overallStatus}
                  label={t("dashboard.overallFloodRisk")}
                />

                <div style={{ flex: 1, minWidth: 150, height: 120 }}>
                  <ResponsiveContainer width="100%" height={115}>
                    <LineChart data={miniSeries}>
                      <XAxis dataKey="drain_id" hide />
                      <YAxis hide />
                      <Tooltip contentStyle={{ background: "#FFFFFF", border: "1px solid #DDD3F8", borderRadius: 10, fontSize: 11, color: "#25213A" }} />
                      <Line type="monotone" dataKey="rainfall_mm_hr" name={t("dashboard.rainfallTrend")} stroke="#5B6EE1" strokeWidth={2.2} dot={false} />
                      <Line type="monotone" dataKey="water_level_cm" name={t("dashboard.waterLevelTrend")} stroke="#7653B5" strokeWidth={2.2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.78rem", color: "var(--muted)", marginTop: 8 }}>
                <span>
                  {t(`common.risk.${overallStatus}`)} &bull;{" "}
                  {activeScenario
                    ? `${t("dashboard.riskChange")}: +${activeScenario.percentage_point_change} pp`
                    : `${t("common.risk.critical")}: ${riskOverview.critical ?? 0} | ${t("common.risk.high")}: ${riskOverview.high ?? 0}`}
                </span>
                <span style={{ color: "var(--aqua)" }}>
                  ● {t("dashboard.rainfallTrend")} &nbsp; ● {t("dashboard.waterLevelTrend")}
                </span>
              </div>
            </div>

            {/* Recent Alerts Card */}
            <div className="glass-card" style={{ padding: 16 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                <h3 style={{ fontSize: "1rem" }}>{t("dashboard.recentAlerts")}</h3>
                <button className="btn btn-ghost btn-sm" onClick={() => navigate("/dashboard/alerts")}>
                  {t("common.viewAll")} &rarr;
                </button>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {(activity.alerts || []).slice(0, 3).map((al) => (
                  <div
                    key={al.id}
                    className="activity-item"
                    style={{ padding: "8px 10px", cursor: "pointer" }}
                    onClick={() => {
                      setSelectedAlertId(al.id);
                      setSelectedDrainId(al.drain_id);
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                      <strong style={{ fontSize: "0.82rem" }}>{al.title}</strong>
                      <span style={{ color: RISK_COLORS[al.severity] || "#FBBF24", fontSize: "0.7rem", fontWeight: 700 }}>
                        {t(`common.risk.${al.severity}`, al.severity)}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                      {al.drain_id} &bull; {new Date(al.created_at).toLocaleTimeString(localeTag, { hour: "2-digit", minute: "2-digit" })}
                    </div>
                  </div>
                ))}
                {!(activity.alerts || []).length && (
                  <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>{t("dashboard.noAlerts")}</div>
                )}
              </div>
            </div>

            {/* Recent Citizen Reports Card (connected to Voice Reporting) */}
            <div className="glass-card" style={{ padding: 16 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                <h3 style={{ fontSize: "1rem" }}>{t("dashboard.recentReports")}</h3>
                <button className="btn btn-ghost btn-sm" onClick={() => navigate("/dashboard/reports")}>
                  {t("common.viewAll")} &rarr;
                </button>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {(reports || []).slice(0, 3).map((rep) => (
                  <div
                    key={rep.id}
                    className="activity-item"
                    style={{ padding: "8px 10px", cursor: "pointer" }}
                    onClick={() => {
                      setSelectedReportId(rep.id);
                      if (rep.drain_id) setSelectedDrainId(rep.drain_id);
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                      <strong style={{ fontSize: "0.82rem" }}>
                        {rep.report_code} &bull; {rep.location_text}
                      </strong>
                      <span className="pill" style={{ fontSize: "0.64rem", padding: "1px 7px" }}>
                        {t(`common.reportStatus.${rep.status}`, rep.status)}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 2 }}>
                      {rep.issue_type.replaceAll("_", " ")} &bull; {(rep.language || "en").toUpperCase()} &bull; {new Date(rep.created_at).toLocaleTimeString(localeTag, { hour: "2-digit", minute: "2-digit" })}
                    </div>
                  </div>
                ))}
                {!(reports || []).length && (
                  <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>{t("dashboard.noReports")}</div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Monitoring Summaries (6 Metric Cards) */}
        <div>
          <h3 style={{ fontSize: "0.96rem", marginBottom: 10, color: "var(--muted)" }}>{t("dashboard.monitoringSummaries")}</h3>
          <div className="metrics-grid">
            {metricCards.map((card) => {
              const Icon = card.icon;
              return (
                <div key={card.label} className="glass-card metric-card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div className="icon-box" style={{ marginBottom: 0, width: 34, height: 34, color: card.accent }}>
                      <Icon size={16} />
                    </div>
                    {card.simulated && <span className="pill pill-sim" style={{ fontSize: "0.6rem", padding: "2px 7px" }}>{t("common.simulated")}</span>}
                  </div>
                  <div className="metric-val" style={{ color: card.accent }}>{card.value}</div>
                  <div style={{ fontWeight: 600, fontSize: "0.84rem" }}>{card.label}</div>
                  <div style={{ color: "var(--muted)", fontSize: "0.73rem", marginTop: 2 }}>{card.desc}</div>
                </div>
              );
            })}
          </div>
        </div>
      </>
    );
  }

  function renderSubView() {
    switch (currentNav.id) {
      case "overview":
        return renderOverview();
      case "liveMonitoring":
        return <LiveMonitoringView drains={drains} onDataChanged={loadDashboard} onSelectDrain={setSelectedDrainId} />;
      case "interactiveMap":
        return (
          <DrainageMap
            drains={drains}
            reports={reports}
            height={560}
            fullScreenMode
            defaultView={settings?.map_default_view || "catchment"}
            defaultLayer={settings?.map_default_layer || "all"}
            defaultShowDrains={settings?.show_drain_nodes ?? true}
            defaultShowReports={settings?.show_citizen_reports ?? true}
            defaultShowRiskMarkers={settings?.show_risk_markers ?? true}
            onSelectLocation={(d) => setSelectedDrainId(d.id)}
          />
        );
      case "citizenReports":
        return <CitizenReportsView user={profileUser} drains={drains} onDataChanged={loadDashboard} onSelectReport={setSelectedReportId} />;
      case "scenarioSimulation":
        return <AnalyticsAndScenarioView viewMode="scenario" onScenarioApplied={setActiveScenario} />;
      case "analytics":
        return <AnalyticsAndScenarioView viewMode="analytics" onScenarioApplied={setActiveScenario} />;
      case "alerts":
        return <AlertsView onDataChanged={loadDashboard} onSelectAlert={setSelectedAlertId} />;
      case "maintenance":
        return <MaintenanceView drains={drains} onDataChanged={loadDashboard} />;
      case "settings":
        return (
          <SettingsView
            user={profileUser}
            settings={settings}
            onSettingsSaved={(s) => setSettings(s)}
            onProfileUpdated={(u) => setProfileUser(u)}
          />
        );
      default:
        return renderOverview();
    }
  }

  return (
    <div className="dash-shell-3">
      {/* 1. LEFT SIDEBAR */}
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 4px" }}>
            <BrandLogo />
            <button className="mobile-menu-btn" onClick={() => setSidebarOpen(false)} aria-label={t("common.close")}>
              <X size={18} />
            </button>
          </div>

          <nav className="sidebar-nav" aria-label="Dashboard Navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = currentNav.id === item.id;
              return (
                <button
                  key={item.id}
                  className={`side-link ${isActive ? "active" : ""}`}
                  onClick={() => {
                    navigate(item.path);
                    setSidebarOpen(false);
                  }}
                >
                  <span className="side-link-left">
                    <Icon size={16} />
                    {t(item.labelKey)}
                  </span>
                  {item.id === "alerts" && (metrics.active_alerts || 0) > 0 && (
                    <span className="pill" style={{ background: "#DC2626", color: "#FFFFFF", padding: "1px 6px", fontSize: "0.66rem" }}>
                      {metrics.active_alerts}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {/* Subtle Bengaluru Vidhana Soudha illustration at bottom of sidebar */}
          <svg viewBox="0 0 200 48" width="100%" height="44" fill="none" style={{ opacity: 0.45 }} aria-hidden="true">
            <path d="M8 44H192M24 44V28H58V20H82L100 8L118 20H142V28H176V44M70 44V28M130 44V28M100 8V3" stroke="#A98BFF" strokeWidth="1.4" />
          </svg>
          <button className="side-link" style={{ color: "#FECACA" }} onClick={handleLogout}>
            <span className="side-link-left">
              <LogOut size={16} /> {t("nav.logout")}
            </span>
          </button>
        </div>
      </aside>

      {/* 2. CENTER MAIN WORKSPACE */}
      <div className="dash-main">
        <header className="dash-topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <button className="mobile-menu-btn" onClick={() => setSidebarOpen(true)} aria-label="Menu">
              <Menu size={18} />
            </button>
            <div>
              <div style={{ fontWeight: 700, fontSize: "0.98rem" }}>{t(currentNav.labelKey)}</div>
              <div style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                {t("dashboard.welcome")}, {profileUser?.full_name} &bull; {todayFormatted}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8, position: "relative" }}>
            <LanguageSwitcher />
            <span className="pill pill-aqua" style={{ fontSize: "0.66rem" }}>
              {t(`common.roles.${profileUser?.role}`, profileUser?.role)}
            </span>

            <div className="ai-mobile-toggle-group">
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => {
                  setAiMobileOpen(true);
                  setAssistantAction((prev) => ({ type: "camera", seq: prev.seq + 1 }));
                }}
                aria-label={t("voiceReport.takePhoto")}
                title={t("voiceReport.takePhoto")}
              >
                <Camera size={15} color="#7653B5" />
              </button>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => {
                  setAiMobileOpen(true);
                  setAssistantAction((prev) => ({ type: "mic", seq: prev.seq + 1 }));
                }}
                aria-label={t("voiceReport.startRec")}
                title={t("voiceReport.startRec")}
              >
                <Mic size={15} color="#5B6EE1" />
              </button>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => setAiMobileOpen(true)}
                aria-label={t("ai.heading")}
                title={t("ai.heading")}
              >
                <Bot size={15} color="#5E3F99" />
              </button>
            </div>

            <div style={{ position: "relative" }}>
              <button
                className="btn btn-outline btn-sm"
                onClick={() => {
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                aria-label={t("dashboard.notifications")}
              >
                <Bell size={15} />
                <span>{filteredNotifs.length}</span>
              </button>
              {notifOpen && (
                <div className="glass-card popover">
                  <div style={{ fontWeight: 700, marginBottom: 8, fontSize: "0.86rem" }}>{t("dashboard.notifications")}</div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    {filteredNotifs.slice(0, 4).map((al) => (
                      <div key={al.id} className="activity-item" style={{ padding: 7, fontSize: "0.78rem" }}>{al.title}</div>
                    ))}
                    {!filteredNotifs.length && <div style={{ color: "var(--muted)", fontSize: "0.8rem" }}>{t("dashboard.noNotifs")}</div>}
                  </div>
                </div>
              )}
            </div>

            <div style={{ position: "relative" }}>
              <button
                className="btn btn-outline btn-sm"
                onClick={() => {
                  setProfileOpen((v) => !v);
                  setNotifOpen(false);
                }}
              >
                <User size={14} /> <ChevronDown size={13} />
              </button>
              {profileOpen && (
                <div className="glass-card popover" style={{ width: 220 }}>
                  <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>{profileUser?.full_name}</div>
                  <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: 10 }}>{profileUser?.email}</div>
                  <button
                    className="btn btn-outline btn-sm"
                    style={{ width: "100%", marginBottom: 6 }}
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/dashboard/settings");
                    }}
                  >
                    {t("dashboard.accountSettings")}
                  </button>
                  <button className="btn btn-aqua btn-sm" style={{ width: "100%" }} onClick={handleLogout}>
                    <LogOut size={13} /> {t("dashboard.signOut")}
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="dash-body">
          {error && <div className="form-error">{error}</div>}
          {loading ? (
            <div className="glass-card" style={{ padding: 24 }}>{t("common.loading")}</div>
          ) : (
            renderSubView()
          )}
        </main>
      </div>

      {/* 3. RIGHT-SIDE PERSISTENT MULTILINGUAL VOICE, CAMERA & AI ASSISTANT */}
      <AIAssistantView
        user={profileUser}
        drains={drains}
        isDocked
        isOpenMobile={aiMobileOpen}
        onCloseMobile={() => setAiMobileOpen(false)}
        externalAction={assistantAction}
        onReportSubmitted={async (res) => {
          if (res?.report?.id) setSelectedReportId(res.report.id);
          await loadDashboard();
        }}
        contextData={{
          selectedDrainId,
          selectedReportId,
          selectedAlertId,
          currentView: currentNav.id,
          activeScenario,
        }}
      />
    </div>
  );
}
