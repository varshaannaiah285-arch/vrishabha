import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { AlertTriangle, CheckCircle2, Plus, Upload, Wrench } from "lucide-react";
import { dashboardApi } from "../services/api";

const SEV_COLOR = {
  critical: "#F87171",
  high: "#FB923C",
  warning: "#FBBF24",
  info: "#A98BFF",
};

export function AlertsView({ onDataChanged, onSelectAlert = null }) {
  const { t } = useTranslation();
  const [alerts, setAlerts] = useState([]);
  const [reports, setReports] = useState([]);
  const [statusFilter, setStatusFilter] = useState("active");
  const [loading, setLoading] = useState(true);

  async function loadAlerts() {
    setLoading(true);
    try {
      const [al, rep] = await Promise.all([
        dashboardApi.getAlerts(statusFilter === "all" ? "" : statusFilter),
        dashboardApi.getReports(),
      ]);
      setAlerts(al);
      setReports(rep.slice(0, 5));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAlerts();
  }, [statusFilter]);

  async function handleUpdate(id, status) {
    await dashboardApi.updateAlert(id, status);
    await loadAlerts();
    if (onDataChanged) await onDataChanged();
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="glass-card" style={{ padding: 16, display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
        <div>
          <h2 style={{ fontSize: "1.15rem", display: "flex", alignItems: "center", gap: 8 }}>
            <AlertTriangle size={18} color="#FBBF24" /> {t("alerts.title")}
          </h2>
          <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "4px 0 0" }}>{t("alerts.subtitle")}</p>
        </div>

        <select className="input-control" style={{ width: "auto", padding: "6px 10px" }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="active">{t("alerts.filterActive")}</option>
          <option value="acknowledged">{t("alerts.filterAck")}</option>
          <option value="resolved">{t("alerts.filterResolved")}</option>
          <option value="all">{t("alerts.filterAll")}</option>
        </select>
      </div>

      <div className="dash-grid-2">
        <div className="glass-card" style={{ padding: 16 }}>
          <h3 style={{ fontSize: "1rem", marginBottom: 10 }}>{t("alerts.systemAlerts")} ({alerts.length})</h3>
          {loading ? (
            <div style={{ color: "var(--muted)" }}>{t("common.loading")}</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {alerts.map((al) => (
                <div
                  key={al.id}
                  className="activity-item"
                  onClick={() => onSelectAlert && onSelectAlert(al.id)}
                  style={{ cursor: "pointer" }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>{al.title}</strong>
                    <span className="pill" style={{ fontSize: "0.64rem", color: SEV_COLOR[al.severity] || "#FBBF24", borderColor: SEV_COLOR[al.severity] || "#FBBF24" }}>
                      {al.severity}
                    </span>
                  </div>
                  <div style={{ fontSize: "0.76rem", color: "var(--aqua)", marginTop: 3 }}>
                    {al.drain_id} &bull; {al.zone} &bull; {new Date(al.created_at).toLocaleString()}
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)", marginTop: 5 }}>{al.message}</div>
                  {al.status !== "resolved" && (
                    <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                      {al.status === "active" && (
                        <button className="btn btn-outline btn-sm" onClick={(e) => { e.stopPropagation(); handleUpdate(al.id, "acknowledged"); }}>
                          {t("alerts.acknowledge")}
                        </button>
                      )}
                      <button className="btn btn-aqua btn-sm" onClick={(e) => { e.stopPropagation(); handleUpdate(al.id, "resolved"); }}>
                        <CheckCircle2 size={13} /> {t("alerts.resolve")}
                      </button>
                    </div>
                  )}
                </div>
              ))}
              {!alerts.length && <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>{t("dashboard.noAlerts")}</div>}
            </div>
          )}
        </div>

        <div className="glass-card" style={{ padding: 16 }}>
          <h3 style={{ fontSize: "1rem", marginBottom: 10 }}>{t("alerts.incidentTriggers")}</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {reports.map((rep) => (
              <div key={rep.id} className="activity-item">
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <strong>{rep.report_code} &mdash; {rep.location_text}</strong>
                  <span className="pill pill-aqua" style={{ fontSize: "0.64rem" }}>{t(`common.reportStatus.${rep.status}`, rep.status)}</span>
                </div>
                <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: 4 }}>
                  {rep.drain_id || "--"} &bull; {t(`common.risk.${rep.severity_reported}`, rep.severity_reported)} &bull; {new Date(rep.created_at).toLocaleString()}
                </div>
                <div style={{ fontSize: "0.8rem", marginTop: 4 }}>{rep.description}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export function MaintenanceView({ drains = [], onDataChanged }) {
  const { t } = useTranslation();
  const [priorityList, setPriorityList] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [evidenceTask, setEvidenceTask] = useState(null);
  const [evStage, setEvStage] = useState("after");
  const [evNotes, setEvNotes] = useState("");
  const [evLevel, setEvLevel] = useState("");
  const [evPhoto, setEvPhoto] = useState(null);
  const [newTitle, setNewTitle] = useState("");
  const [newDrain, setNewDrain] = useState(drains[0]?.id || "DRN-001");
  const [newTeam, setNewTeam] = useState("Crew Alpha");
  const [newDesc, setNewDesc] = useState("");
  const [showNew, setShowNew] = useState(false);

  async function loadMaintenance() {
    setLoading(true);
    try {
      const [prio, tks, reps] = await Promise.all([
        dashboardApi.getPriority(),
        dashboardApi.getMaintenanceTasks(),
        dashboardApi.getReports(),
      ]);
      setPriorityList(prio);
      setTasks(tks);
      setReports(reps);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadMaintenance();
  }, []);

  async function handleCreateTask(e) {
    e.preventDefault();
    await dashboardApi.createTask({ drain_id: newDrain, title: newTitle, description: newDesc, assigned_team: newTeam });
    setNewTitle("");
    setNewDesc("");
    setShowNew(false);
    await loadMaintenance();
    if (onDataChanged) await onDataChanged();
  }

  async function handleQuickDispatch(item) {
    await dashboardApi.createTask({
      drain_id: item.drain_id,
      title: `${item.drain_id} (${item.cleaning_priority_score}/100)`,
      description: item.explanation_summary,
      assigned_team: "Crew Alpha",
    });
    await loadMaintenance();
    if (onDataChanged) await onDataChanged();
  }

  async function handleEvidenceSubmit(e) {
    e.preventDefault();
    if (!evidenceTask) return;
    const fd = new FormData();
    fd.append("stage", evStage);
    if (evNotes) fd.append("notes", evNotes);
    if (evLevel) fd.append("water_level_cm", evLevel);
    if (evPhoto) fd.append("photo", evPhoto);
    await dashboardApi.uploadTaskEvidence(evidenceTask.id, fd);
    setEvidenceTask(null);
    setEvNotes("");
    setEvLevel("");
    setEvPhoto(null);
    await loadMaintenance();
    if (onDataChanged) await onDataChanged();
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="glass-card" style={{ padding: 16, display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
        <div>
          <h2 style={{ fontSize: "1.15rem", display: "flex", alignItems: "center", gap: 8 }}>
            <Wrench size={18} color="#A98BFF" /> {t("maintenance.title")}
          </h2>
          <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "4px 0 0" }}>{t("maintenance.subtitle")}</p>
        </div>
        <button className="btn btn-aqua btn-sm" onClick={() => setShowNew((v) => !v)}>
          <Plus size={14} /> {showNew ? t("common.close") : t("maintenance.createTask")}
        </button>
      </div>

      {showNew && (
        <form className="glass-card" style={{ padding: 16 }} onSubmit={handleCreateTask}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10 }}>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("analytics.location")}</label>
              <select className="input-control" value={newDrain} onChange={(e) => setNewDrain(e.target.value)}>
                {drains.map((d) => <option key={d.id} value={d.id}>{d.id} &mdash; {d.name}</option>)}
              </select>
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("maintenance.createTask")}</label>
              <input className="input-control" required value={newTitle} onChange={(e) => setNewTitle(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("maintenance.assigned")}</label>
              <input className="input-control" required value={newTeam} onChange={(e) => setNewTeam(e.target.value)} />
            </div>
          </div>
          <div className="form-field" style={{ marginTop: 10 }}>
            <label>{t("reports.description")}</label>
            <textarea className="input-control" rows={2} required value={newDesc} onChange={(e) => setNewDesc(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-aqua btn-sm">{t("common.save")}</button>
        </form>
      )}

      {loading ? (
        <div className="glass-card" style={{ padding: 20 }}>{t("common.loading")}</div>
      ) : (
        <div className="dash-grid-2">
          <div className="glass-card" style={{ padding: 16 }}>
            <h3 style={{ fontSize: "1rem", marginBottom: 10 }}>{t("maintenance.priorityQueue")}</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {priorityList.map((p) => {
                const linkedReports = reports.filter((r) => r.drain_id === p.drain_id);
                return (
                  <div key={p.drain_id} className="activity-item">
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                      <strong>{p.drain_id} &mdash; {p.drain_name}</strong>
                      <span className="pill pill-aqua">{p.cleaning_priority_score}/100</span>
                    </div>
                    <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: 4 }}>{p.explanation_summary}</div>
                    <div style={{ fontSize: "0.75rem", color: "var(--aqua)", marginTop: 4 }}>
                      {t("maintenance.associatedReports")}: {linkedReports.length} &bull; {t("maintenance.actionLabel")}: {p.recommended_action}
                    </div>
                    <button className="btn btn-outline btn-sm" style={{ marginTop: 8 }} onClick={() => handleQuickDispatch(p)}>
                      {t("maintenance.dispatch")}
                    </button>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="glass-card" style={{ padding: 16 }}>
            <h3 style={{ fontSize: "1rem", marginBottom: 10 }}>{t("maintenance.tasksList")} ({tasks.length})</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {tasks.map((task) => (
                <div key={task.id} className="activity-item">
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>#{task.id} {task.title}</strong>
                    <span className="pill pill-aqua" style={{ fontSize: "0.64rem" }}>{task.status}</span>
                  </div>
                  <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: 3 }}>
                    {task.drain_id} &bull; {t("maintenance.assigned")}: {task.assigned_team}
                  </div>
                  <div style={{ fontSize: "0.78rem", marginTop: 5 }}>{task.description}</div>
                  {task.after_notes && (
                    <div style={{ fontSize: "0.76rem", color: "#38BDF8", marginTop: 4 }}>
                      {t("maintenance.completion")}: {task.after_notes}
                    </div>
                  )}
                  <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                    <button className="btn btn-outline btn-sm" onClick={() => { setEvidenceTask(task); setEvStage("before"); }}>
                      <Upload size={12} /> {t("maintenance.beforeEvidence")}
                    </button>
                    <button className="btn btn-aqua btn-sm" onClick={() => { setEvidenceTask(task); setEvStage("after"); }}>
                      <CheckCircle2 size={12} /> {t("maintenance.afterEvidence")}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {evidenceTask && (
        <div className="modal-overlay" onClick={() => setEvidenceTask(null)}>
          <div className="glass-card modal-panel" style={{ maxWidth: 460 }} onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginBottom: 10 }}>{evStage === "before" ? t("maintenance.beforeEvidence") : t("maintenance.afterEvidence")}</h3>
            <form onSubmit={handleEvidenceSubmit}>
              <div className="form-field">
                <label>{t("live.waterLevel")}</label>
                <input type="number" step="0.1" className="input-control" value={evLevel} onChange={(e) => setEvLevel(e.target.value)} />
              </div>
              <div className="form-field">
                <label>{t("reports.description")}</label>
                <textarea className="input-control" rows={2} value={evNotes} onChange={(e) => setEvNotes(e.target.value)} />
              </div>
              <div className="form-field">
                <input type="file" accept="image/*" onChange={(e) => setEvPhoto(e.target.files?.[0] || null)} />
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button type="submit" className="btn btn-aqua btn-sm">{t("common.save")}</button>
                <button type="button" className="btn btn-outline btn-sm" onClick={() => setEvidenceTask(null)}>{t("common.cancel")}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
