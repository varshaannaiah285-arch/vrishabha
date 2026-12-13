import React, { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Building2,
  CheckCheck,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileCheck2,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import BrandLogo from "../components/BrandLogo";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { useOrgAuth } from "../context/OrgAuthContext";

const REPORT_FILTERS = ["All", "Pending Review", "Acknowledged", "Dispatched", "Completed"];

export default function OrgDashboardPage() {
  const { t } = useTranslation();
  const { organisation, logoutOrganisation } = useOrgAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("overview");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [period, setPeriod] = useState("week");
  const [reportFilter, setReportFilter] = useState("All");

  const [reports, setReports] = useState(() => organisation?.reports || []);
  const [activities, setActivities] = useState(() => organisation?.activities || []);
  const [notifications, setNotifications] = useState(() => organisation?.notifications || []);
  const [newActivityText, setNewActivityText] = useState("");
  const [statusFeedback, setStatusFeedback] = useState("");
  const [coordinatorNote, setCoordinatorNote] = useState(
    "Standard monsoon preventive monitoring active across assigned corridor."
  );

  if (!organisation) return null;

  const stats = organisation.statsByPeriod[period] || organisation.statsByPeriod.week;
  const unreadCount = useMemo(
    () => notifications.filter((n) => n.unread).length,
    [notifications]
  );

  const visibleReports = useMemo(() => {
    if (reportFilter === "All") return reports;
    return reports.filter((r) => r.status === reportFilter);
  }, [reports, reportFilter]);

  function handleLogout() {
    logoutOrganisation();
    navigate("/org-login", { replace: true });
  }

  function updateReportStatus(reportId, nextStatus) {
    setReports((prev) =>
      prev.map((r) => (r.id === reportId ? { ...r, status: nextStatus } : r))
    );
    const target = reports.find((r) => r.id === reportId);
    const loc = target ? target.location : reportId;
    setActivities((prev) => [
      {
        id: `act-${Date.now()}`,
        time: "Just now",
        title: `${reportId} marked ${nextStatus}`,
        detail: `${organisation.name} updated field status for ${loc} (Demo).`,
        type: nextStatus === "Completed" ? "resolved" : "dispatch",
      },
      ...prev,
    ]);
    setNotifications((prev) => [
      {
        id: `notif-${Date.now()}`,
        severity: "info",
        title: `Report ${reportId} Updated`,
        body: `Status transitioned to ${nextStatus} for ${loc}.`,
        time: "Just now",
        unread: true,
      },
      ...prev,
    ]);
    setStatusFeedback(`${reportId} updated to "${nextStatus}" (Demo state).`);
  }

  function handleAddDemoActivity(e) {
    e.preventDefault();
    const text = newActivityText.trim();
    if (!text) return;
    setActivities((prev) => [
      {
        id: `act-manual-${Date.now()}`,
        time: "Just now",
        title: "Field Partner Log Added",
        detail: text,
        type: "info",
      },
      ...prev,
    ]);
    setNewActivityText("");
    setStatusFeedback(t("orgDash.activityAdded"));
  }

  function markAllNotificationsRead() {
    setNotifications((prev) => prev.map((n) => ({ ...n, unread: false })));
  }

  function markOneRead(id) {
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, unread: false } : n))
    );
  }

  const navItems = [
    { key: "overview", icon: LayoutDashboard, label: t("orgDash.navOverview") },
    { key: "reports", icon: ClipboardList, label: t("orgDash.navReports") },
    { key: "activities", icon: Activity, label: t("orgDash.navActivities") },
    { key: "notifications", icon: Bell, label: t("orgDash.navNotifications"), count: unreadCount },
    { key: "profile", icon: Building2, label: t("orgDash.navProfile") },
  ];

  return (
    <div className="org-dash-shell">
      {/* Sidebar */}
      <aside className={`sidebar ${mobileMenu ? "open" : ""}`}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
            <Link to="/"><BrandLogo /></Link>
            <button
              type="button"
              className="mobile-menu-btn"
              aria-label="Close Menu"
              onClick={() => setMobileMenu(false)}
            >
              <X size={18} />
            </button>
          </div>

          <div className="activity-item" style={{ marginBottom: 14, borderColor: "rgba(182, 92, 255, 0.45)" }}>
            <span className="demo-mode-pill" style={{ marginBottom: 6 }}>
              <Sparkles size={11} /> {t("orgAuth.demoBadge")}
            </span>
            <strong style={{ display: "block", fontSize: "0.9rem", color: "#FFFFFF" }}>{organisation.name}</strong>
            <span style={{ fontSize: "0.74rem", color: "var(--muted)" }}>{organisation.category}</span>
          </div>

          <nav className="sidebar-nav">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.key}
                  type="button"
                  className={`side-link ${activeTab === item.key ? "active" : ""}`}
                  onClick={() => {
                    setActiveTab(item.key);
                    setMobileMenu(false);
                  }}
                >
                  <span className="side-link-left">
                    <Icon size={17} />
                    <span>{item.label}</span>
                  </span>
                  {typeof item.count === "number" && item.count > 0 && (
                    <span className="badge badge-high" style={{ padding: "2px 7px", fontSize: "0.7rem" }}>
                      {item.count}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div style={{ display: "grid", gap: 8, marginTop: 14 }}>
          <Link to="/login" className="btn btn-outline btn-sm" style={{ justifyContent: "center" }}>
            {t("orgAuth.switchToUser")}
          </Link>
          <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout} style={{ color: "#FCA5A5" }}>
            <LogOut size={15} /> {t("nav.logout")}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="dash-main">
        <header className="dash-topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <button
              type="button"
              className="mobile-menu-btn"
              aria-label="Open Navigation"
              onClick={() => setMobileMenu(true)}
            >
              <Menu size={20} />
            </button>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <strong style={{ fontSize: "1.05rem", color: "#FFFFFF" }}>{organisation.name}</strong>
                <span className="demo-mode-pill">
                  <Sparkles size={11} /> {t("orgAuth.demoBadge")}
                </span>
              </div>
              <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                {organisation.zoneFocus} • {t("orgDash.portalSubtitle")}
              </span>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <LanguageSwitcher compact />
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={() => setActiveTab("notifications")}
            >
              <Bell size={14} /> {unreadCount}
            </button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout} style={{ color: "#FCA5A5" }}>
              <LogOut size={15} /> {t("nav.logout")}
            </button>
          </div>
        </header>

        <div className="dash-body">
          <div className="notice-banner" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
            <span>{t("orgDash.demoDisclaimer")}</span>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {[
                { key: "week", label: t("orgDash.periodWeek") },
                { key: "month", label: t("orgDash.periodMonth") },
                { key: "monsoon", label: t("orgDash.periodMonsoon") },
              ].map((p) => (
                <button
                  key={p.key}
                  type="button"
                  className={`btn btn-sm ${period === p.key ? "btn-aqua" : "btn-outline"}`}
                  onClick={() => setPeriod(p.key)}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          {statusFeedback && (
            <div className="form-success" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                <CheckCircle2 size={16} /> {statusFeedback}
              </span>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setStatusFeedback("")}>
                <X size={14} />
              </button>
            </div>
          )}

          {/* KPI Cards */}
          <div className="metrics-grid">
            <div className="glass-card metric-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>{t("orgDash.statCorridors")}</span>
                <MapPin size={17} color="#A98BFF" />
              </div>
              <div className="metric-val">{stats.monitoredNodes}</div>
              <span style={{ fontSize: "0.75rem", color: "var(--mint)" }}>{organisation.zoneFocus}</span>
            </div>

            <div className="glass-card metric-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>{t("orgDash.statOperations")}</span>
                <Activity size={17} color="#B65CFF" />
              </div>
              <div className="metric-val">{stats.activeOperations}</div>
              <span style={{ fontSize: "0.75rem", color: "var(--mint)" }}>{t("orgDash.statOperationsSub")}</span>
            </div>

            <div className="glass-card metric-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>{t("orgDash.statResolved")}</span>
                <FileCheck2 size={17} color="#38BDF8" />
              </div>
              <div className="metric-val">{stats.resolvedReports + reports.filter((r) => r.status === "Completed").length}</div>
              <span style={{ fontSize: "0.75rem", color: "var(--mint)" }}>{t("orgDash.statAvgResp")}: {stats.avgResponseHours}</span>
            </div>

            <div className="glass-card metric-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>{t("orgDash.statReadiness")}</span>
                <ShieldCheck size={17} color="#D9BFFF" />
              </div>
              <div className="metric-val">{stats.readinessScore}%</div>
              <span style={{ fontSize: "0.75rem", color: "var(--mint)" }}>{t("orgDash.statMembers")}: {organisation.memberCount}</span>
            </div>
          </div>

          {(activeTab === "overview" || activeTab === "profile") && (
            <div className="dash-grid-2">
              {/* Chart Card */}
              <div className="glass-card panel-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <div>
                    <h3 style={{ margin: 0, fontSize: "1rem" }}>{t("orgDash.chartTitle")}</h3>
                    <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{t("orgDash.chartSub")}</span>
                  </div>
                  <span className="demo-mode-pill">{t("orgAuth.demoBadge")}</span>
                </div>
                <div style={{ width: "100%", height: 220 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={organisation.chartSeries}>
                      <CartesianGrid stroke="rgba(169, 139, 255, 0.14)" strokeDasharray="3 3" />
                      <XAxis dataKey="label" stroke="#C9BFE6" fontSize={12} />
                      <YAxis stroke="#C9BFE6" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          background: "rgba(22, 13, 52, 0.96)",
                          border: "1px solid rgba(169, 139, 255, 0.45)",
                          borderRadius: 10,
                          color: "#FFFFFF",
                        }}
                      />
                      <Bar dataKey="reported" name={t("orgDash.chartReported")} fill="#A98BFF" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="cleared" name={t("orgDash.chartCleared")} fill="#B65CFF" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Organisation Profile Card */}
              <div className="glass-card panel-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <h3 style={{ margin: 0, fontSize: "1rem", display: "inline-flex", alignItems: "center", gap: 8 }}>
                    <Building2 size={17} color="#B65CFF" /> {t("orgDash.profileTitle")}
                  </h3>
                  <span className="badge badge-low">{organisation.registrationCode}</span>
                </div>

                <div style={{ display: "grid", gap: 8, fontSize: "0.85rem", marginBottom: 14 }}>
                  <div className="activity-item" style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--muted)" }}>{t("orgAuth.orgName")}</span>
                    <strong style={{ color: "#FFFFFF" }}>{organisation.name}</strong>
                  </div>
                  <div className="activity-item" style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--muted)" }}>{t("orgAuth.orgEmail")}</span>
                    <strong>{organisation.email}</strong>
                  </div>
                  <div className="activity-item" style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--muted)" }}>{t("orgDash.coordinatorLabel")}</span>
                    <strong>{organisation.coordinator}</strong>
                  </div>
                  <div className="activity-item" style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--muted)" }}>{t("orgDash.corridorLabel")}</span>
                    <strong>{organisation.zoneFocus}</strong>
                  </div>
                </div>

                <div className="form-field" style={{ marginBottom: 10 }}>
                  <label htmlFor="org-coord-note">{t("orgDash.noteLabel")}</label>
                  <input
                    id="org-coord-note"
                    type="text"
                    className="input-control"
                    value={coordinatorNote}
                    onChange={(e) => setCoordinatorNote(e.target.value)}
                  />
                </div>
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  onClick={() => setStatusFeedback(t("orgDash.noteSaved"))}
                >
                  <CheckCircle2 size={14} /> {t("orgDash.saveNoteBtn")}
                </button>
              </div>
            </div>
          )}

          {(activeTab === "overview" || activeTab === "reports") && (
            <div className="glass-card panel-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, flexWrap: "wrap", marginBottom: 14 }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: "1.02rem" }}>{t("orgDash.reportsTitle")}</h3>
                  <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{t("orgDash.reportsSub")}</span>
                </div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {REPORT_FILTERS.map((st) => (
                    <button
                      key={st}
                      type="button"
                      className={`btn btn-sm ${reportFilter === st ? "btn-aqua" : "btn-outline"}`}
                      onClick={() => setReportFilter(st)}
                    >
                      {st}
                    </button>
                  ))}
                </div>
              </div>

              <div className="data-table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>{t("orgDash.colLocation")}</th>
                      <th>{t("orgDash.colCategory")}</th>
                      <th>{t("orgDash.colSeverity")}</th>
                      <th>{t("orgDash.colStatus")}</th>
                      <th>{t("orgDash.colActions")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibleReports.map((rep) => (
                      <tr key={rep.id}>
                        <td><strong>{rep.id}</strong></td>
                        <td>
                          <strong style={{ display: "block" }}>{rep.location}</strong>
                          <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{rep.summary}</span>
                        </td>
                        <td>{rep.category}</td>
                        <td>
                          <span className={`badge badge-${rep.severity.toLowerCase()}`}>
                            {rep.severity}
                          </span>
                        </td>
                        <td>
                          <span className="demo-mode-pill" style={{ padding: "3px 10px", fontSize: "0.75rem" }}>
                            {rep.status}
                          </span>
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            {rep.status === "Pending Review" && (
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={() => updateReportStatus(rep.id, "Acknowledged")}
                              >
                                {t("orgDash.actAcknowledge")}
                              </button>
                            )}
                            {(rep.status === "Pending Review" || rep.status === "Acknowledged") && (
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={() => updateReportStatus(rep.id, "Dispatched")}
                              >
                                {t("orgDash.actDispatch")}
                              </button>
                            )}
                            {rep.status !== "Completed" && (
                              <button
                                type="button"
                                className="btn btn-aqua btn-sm"
                                onClick={() => updateReportStatus(rep.id, "Completed")}
                              >
                                {t("orgDash.actComplete")}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {(activeTab === "overview" || activeTab === "activities" || activeTab === "notifications") && (
            <div className="dash-grid-2">
              {/* Recent Activities */}
              <div className="glass-card panel-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <h3 style={{ margin: 0, fontSize: "1rem", display: "inline-flex", alignItems: "center", gap: 8 }}>
                    <Clock size={16} color="#A98BFF" /> {t("orgDash.activitiesTitle")}
                  </h3>
                  <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{activities.length} {t("orgDash.entriesLabel")}</span>
                </div>

                <form onSubmit={handleAddDemoActivity} style={{ display: "flex", gap: 8, marginBottom: 12 }}>
                  <input
                    type="text"
                    className="input-control"
                    placeholder={t("orgDash.addActivityPlaceholder")}
                    value={newActivityText}
                    onChange={(e) => setNewActivityText(e.target.value)}
                  />
                  <button type="submit" className="btn btn-aqua btn-sm">
                    <Plus size={15} /> {t("orgDash.addActivityBtn")}
                  </button>
                </form>

                <div style={{ display: "grid", gap: 8 }}>
                  {activities.map((act) => (
                    <div key={act.id} className="activity-item">
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                        <strong style={{ fontSize: "0.86rem", color: "#FFFFFF" }}>{act.title}</strong>
                        <span style={{ fontSize: "0.74rem", color: "var(--mint)" }}>{act.time}</span>
                      </div>
                      <p style={{ margin: "4px 0 0", fontSize: "0.8rem", color: "var(--muted)" }}>{act.detail}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Notifications */}
              <div className="glass-card panel-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <h3 style={{ margin: 0, fontSize: "1rem", display: "inline-flex", alignItems: "center", gap: 8 }}>
                    <Bell size={16} color="#B65CFF" /> {t("orgDash.notificationsTitle")}
                  </h3>
                  {unreadCount > 0 && (
                    <button type="button" className="btn btn-outline btn-sm" onClick={markAllNotificationsRead}>
                      <CheckCheck size={14} /> {t("orgDash.markAllRead")}
                    </button>
                  )}
                </div>

                <div style={{ display: "grid", gap: 8 }}>
                  {notifications.map((n) => (
                    <div
                      key={n.id}
                      className="activity-item"
                      style={{
                        borderColor: n.unread ? "rgba(182, 92, 255, 0.55)" : "rgba(169, 139, 255, 0.18)",
                        background: n.unread ? "rgba(72, 32, 128, 0.36)" : "rgba(16, 11, 36, 0.55)",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                          <span className={`badge badge-${n.severity === "info" ? "low" : n.severity}`}>{n.severity}</span>
                          <strong style={{ fontSize: "0.86rem", color: "#FFFFFF" }}>{n.title}</strong>
                        </div>
                        <span style={{ fontSize: "0.73rem", color: "var(--muted)" }}>{n.time}</span>
                      </div>
                      <p style={{ margin: "6px 0 8px", fontSize: "0.8rem", color: "var(--muted)" }}>{n.body}</p>
                      {n.unread && (
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => markOneRead(n.id)}>
                          <Send size={12} /> {t("orgDash.markRead")}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
