import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckCircle2, LocateFixed, Mic, MicOff, Plus, ShieldAlert, X, XCircle } from "lucide-react";
import { apiUrl, dashboardApi } from "../services/api";

const REPORT_STATUSES = [
  "Submitted",
  "Under Review",
  "Acknowledged",
  "Assigned",
  "In Progress",
  "Resolved",
  "Rejected",
];

const STATUS_COLORS = {
  Submitted: "#38BDF8",
  "Under Review": "#A98BFF",
  Acknowledged: "#D9BFFF",
  Assigned: "#FBBF24",
  "In Progress": "#FB923C",
  Resolved: "#38BDF8",
  Rejected: "#F87171",
};

export default function CitizenReportsView({ user, drains = [], onDataChanged, onSelectReport = null }) {
  const { t, i18n } = useTranslation();
  const isAdmin = user?.role === "Administrator";

  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedReport, setSelectedReport] = useState(null);
  const [showCreateForm, setShowCreateForm] = useState(false);

  const [statusFilter, setStatusFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");

  const [reporterName, setReporterName] = useState(user?.full_name || "");
  const [drainId, setDrainId] = useState("");
  const [locationText, setLocationText] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [issueType, setIssueType] = useState("visible_trash_clog");
  const [severity, setSeverity] = useState("high");
  const [description, setDescription] = useState("");
  const [photoFile, setPhotoFile] = useState(null);
  const [audioBlob, setAudioBlob] = useState(null);
  const [recordingAudio, setRecordingAudio] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  const [adminAssignTeam, setAdminAssignTeam] = useState("Crew Alpha");
  const [adminNote, setAdminNote] = useState("");
  const [adminReason, setAdminReason] = useState("");
  const [adminBusy, setAdminBusy] = useState(false);

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  async function fetchReports() {
    setLoading(true);
    try {
      const data = await dashboardApi.getReports({
        status: statusFilter || undefined,
        risk_level: riskFilter || undefined,
        location: locationFilter || undefined,
        date_from: dateFrom || undefined,
      });
      setReports(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchReports();
  }, [statusFilter, riskFilter, locationFilter, dateFrom]);

  function handleUseGps() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition((pos) => {
      setLatitude(pos.coords.latitude.toFixed(5));
      setLongitude(pos.coords.longitude.toFixed(5));
    });
  }

  async function toggleAudioRecording() {
    if (recordingAudio && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setRecordingAudio(false);
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Audio recording is not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      audioChunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      mr.onstop = () => {
        stream.getTracks().forEach((tr) => tr.stop());
        setAudioBlob(new Blob(audioChunksRef.current, { type: "audio/webm" }));
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecordingAudio(true);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSubmitReport(e) {
    e.preventDefault();
    setError("");
    setFeedback("");
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("reporter_name", reporterName || "Anonymous Citizen");
      fd.append("location_text", locationText);
      fd.append("issue_type", issueType);
      fd.append("severity_reported", severity);
      fd.append("description", description);
      fd.append("language", i18n.language || "en");
      if (drainId) fd.append("drain_id", drainId);
      if (latitude) fd.append("latitude", latitude);
      if (longitude) fd.append("longitude", longitude);
      if (photoFile) fd.append("photo", photoFile);
      if (audioBlob) fd.append("audio", audioBlob, "citizen-voice.webm");

      const res = await dashboardApi.submitReport(fd);
      setFeedback(`${res.report.report_code} — ${res.matching_note}`);
      setLocationText("");
      setDescription("");
      setPhotoFile(null);
      setAudioBlob(null);
      setShowCreateForm(false);
      await fetchReports();
      if (onDataChanged) await onDataChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleAdminTransition(newStatus) {
    if (!selectedReport || !isAdmin) return;
    setError("");
    setAdminBusy(true);
    try {
      const payload = { status: newStatus, note: adminNote || undefined };
      if (newStatus === "Assigned") {
        payload.assigned_authority = adminAssignTeam || "Crew Alpha";
        payload.create_maintenance_task = true;
      }
      if (newStatus === "Resolved") {
        payload.resolution_notes = adminNote || "Resolved by Administrator.";
      }
      if (newStatus === "Rejected") {
        if (!adminReason.trim()) {
          setError(t("reports.rejectPlaceholder"));
          setAdminBusy(false);
          return;
        }
        payload.rejection_reason = adminReason.trim();
      }
      const updated = await dashboardApi.updateReportStatus(selectedReport.id, payload);
      setSelectedReport(updated);
      setAdminNote("");
      setAdminReason("");
      await fetchReports();
      if (onDataChanged) await onDataChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setAdminBusy(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="glass-card" style={{ padding: 16, display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
        <div>
          <h2 style={{ fontSize: "1.15rem" }}>{t("reports.title")}</h2>
          <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "4px 0 0" }}>
            {t("reports.subtitle")} {!isAdmin && t("reports.adminOnlyNote")}
          </p>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <span className="pill pill-aqua" style={{ fontSize: "0.68rem" }}>
            {isAdmin ? t("reports.adminActiveBadge") : t("reports.readSubmitBadge")}
          </span>
          <button className="btn btn-aqua btn-sm" onClick={() => setShowCreateForm((v) => !v)}>
            <Plus size={14} /> {showCreateForm ? t("reports.closeForm") : t("reports.submitBtn")}
          </button>
        </div>
      </div>

      {feedback && <div className="form-success" style={{ marginBottom: 0 }}>{feedback}</div>}
      {error && <div className="form-error" style={{ marginBottom: 0 }}>{error}</div>}

      {showCreateForm && (
        <form className="glass-card" style={{ padding: 18 }} onSubmit={handleSubmitReport}>
          <h3 style={{ fontSize: "1rem", marginBottom: 12 }}>{t("reports.newReportTitle")}</h3>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 10 }}>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("reports.reporterName")}</label>
              <input className="input-control" value={reporterName} onChange={(e) => setReporterName(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("reports.drainSelect")}</label>
              <select className="input-control" value={drainId} onChange={(e) => setDrainId(e.target.value)}>
                <option value="">{t("reports.autoMatch")}</option>
                {drains.map((d) => <option key={d.id} value={d.id}>{d.id} &mdash; {d.name}</option>)}
              </select>
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("reports.landmark")}</label>
              <input className="input-control" required value={locationText} onChange={(e) => setLocationText(e.target.value)} />
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("reports.category")}</label>
              <select className="input-control" value={issueType} onChange={(e) => setIssueType(e.target.value)}>
                <option value="visible_trash_clog">visible_trash_clog</option>
                <option value="surface_waterlogging">surface_waterlogging</option>
                <option value="overflowing_grate">overflowing_grate</option>
                <option value="foul_odor_stagnation">foul_odor_stagnation</option>
                <option value="structural_damage">structural_damage</option>
              </select>
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("reports.severity")}</label>
              <select className="input-control" value={severity} onChange={(e) => setSeverity(e.target.value)}>
                <option value="low">{t("common.risk.low")}</option>
                <option value="moderate">{t("common.risk.moderate")}</option>
                <option value="high">{t("common.risk.high")}</option>
                <option value="critical">{t("common.risk.critical")}</option>
              </select>
            </div>
            <div className="form-field" style={{ marginBottom: 0 }}>
              <label>{t("reports.gpsLabel")}</label>
              <div style={{ display: "flex", gap: 6 }}>
                <input className="input-control" placeholder="Lat" value={latitude} onChange={(e) => setLatitude(e.target.value)} />
                <input className="input-control" placeholder="Lng" value={longitude} onChange={(e) => setLongitude(e.target.value)} />
                <button type="button" className="btn btn-outline btn-sm" onClick={handleUseGps}><LocateFixed size={14} /></button>
              </div>
            </div>
          </div>

          <div className="form-field" style={{ marginTop: 10 }}>
            <label>{t("reports.description")}</label>
            <textarea className="input-control" rows={2} required value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
              {user?.role !== "Citizen" ? (
                <input type="file" accept="image/*" onChange={(e) => setPhotoFile(e.target.files?.[0] || null)} style={{ fontSize: "0.8rem" }} />
              ) : (
                <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{t("voiceReport.citizenPhotoNote")}</span>
              )}
              <button type="button" className="btn btn-outline btn-sm" onClick={toggleAudioRecording}>
                {recordingAudio ? <><MicOff size={14} /> {t("reports.stopVoice")}</> : <><Mic size={14} /> {t("reports.recordVoice")}</>}
              </button>
              {audioBlob && <span className="pill pill-aqua" style={{ fontSize: "0.68rem" }}>{t("reports.voiceAttached")}</span>}
            </div>
            <button type="submit" className="btn btn-aqua btn-sm" disabled={submitting}>
              {submitting ? t("reports.submitting") : t("reports.saveReport")}
            </button>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="glass-card" style={{ padding: 12, display: "flex", flexWrap: "wrap", gap: 8 }}>
        <select className="input-control" style={{ width: "auto", padding: "6px 10px" }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">{t("reports.allStatuses")}</option>
          {REPORT_STATUSES.map((s) => <option key={s} value={s}>{t(`common.reportStatus.${s}`, s)}</option>)}
        </select>
        <select className="input-control" style={{ width: "auto", padding: "6px 10px" }} value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
          <option value="">{t("reports.allRisks")}</option>
          <option value="critical">{t("common.risk.critical")}</option>
          <option value="high">{t("common.risk.high")}</option>
          <option value="moderate">{t("common.risk.moderate")}</option>
          <option value="low">{t("common.risk.low")}</option>
        </select>
        <input
          type="text"
          className="input-control"
          style={{ width: "auto", minWidth: 190, padding: "6px 10px" }}
          placeholder={t("reports.filterLocation")}
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
        />
        <input type="date" className="input-control" style={{ width: "auto", padding: "6px 10px" }} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
      </div>

      {/* Report Entries Table */}
      <div className="glass-card" style={{ padding: 16 }}>
        {loading ? (
          <div style={{ color: "var(--muted)" }}>{t("common.loading")}</div>
        ) : (
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>{t("reports.colId")}</th>
                  <th>{t("reports.colReporter")}</th>
                  <th>{t("reports.colCategory")}</th>
                  <th>{t("reports.colLocation")}</th>
                  <th>{t("reports.colSubmitted")}</th>
                  <th>{t("reports.colRisk")}</th>
                  <th>{t("reports.colStatus")}</th>
                  <th>{t("reports.colAssigned")}</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r) => {
                  const risk = (r.linked_risk_level || r.severity_reported || "moderate").toLowerCase();
                  return (
                    <tr
                      key={r.id}
                      onClick={() => {
                        setSelectedReport(r);
                        if (onSelectReport) onSelectReport(r.id);
                      }}
                    >
                      <td><strong>{r.report_code || `RPT-${r.id}`}</strong></td>
                      <td>{r.reporter_name}</td>
                      <td>{r.issue_type.replaceAll("_", " ")}</td>
                      <td>
                        <div>{r.location_text}</div>
                        {r.latitude != null && r.longitude != null && (
                          <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                            {Number(r.latitude).toFixed(4)}, {Number(r.longitude).toFixed(4)}
                          </div>
                        )}
                      </td>
                      <td style={{ fontSize: "0.74rem", color: "var(--muted)" }}>{new Date(r.created_at).toLocaleString()}</td>
                      <td><strong>{t(`common.risk.${risk}`, risk)}</strong></td>
                      <td>
                        <span className="pill" style={{ fontSize: "0.66rem", borderColor: STATUS_COLORS[r.status] || "#A98BFF", color: STATUS_COLORS[r.status] || "#A98BFF" }}>
                          {t(`common.reportStatus.${r.status}`, r.status)}
                        </span>
                      </td>
                      <td style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{r.assigned_authority || "—"}</td>
                    </tr>
                  );
                })}
                {!reports.length && (
                  <tr>
                    <td colSpan={8} style={{ color: "var(--muted)", textAlign: "center" }}>{t("reports.noReports")}</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Report Detail Modal */}
      {selectedReport && (
        <div className="modal-overlay" onClick={() => setSelectedReport(null)}>
          <div className="glass-card modal-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, marginBottom: 12 }}>
              <div>
                <div style={{ fontSize: "0.76rem", color: "var(--aqua)", fontWeight: 700 }}>
                  {selectedReport.report_code} &bull; {selectedReport.drain_id || "--"}
                </div>
                <h3 style={{ fontSize: "1.2rem", marginTop: 2 }}>{selectedReport.location_text}</h3>
                <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                  {selectedReport.reporter_name} &bull; {new Date(selectedReport.created_at).toLocaleString()}
                </div>
              </div>
              <button className="btn btn-ghost btn-sm" onClick={() => setSelectedReport(null)}><X size={18} /></button>
            </div>

            <div className="activity-item" style={{ marginBottom: 12 }}>
              <div>
                <strong>{t("reports.colCategory")}:</strong> {selectedReport.issue_type.replaceAll("_", " ")} &bull;{" "}
                <strong>{t("reports.colStatus")}:</strong> {t(`common.reportStatus.${selectedReport.status}`, selectedReport.status)} &bull;{" "}
                <strong>{(selectedReport.language || "en").toUpperCase()}</strong>
              </div>
              <p style={{ margin: "8px 0 0", fontSize: "0.88rem" }}>
                {selectedReport.voice_transcript || selectedReport.description}
              </p>
              {selectedReport.normalised_description && (
                <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginTop: 4 }}>
                  {selectedReport.normalised_description}
                </div>
              )}
              {selectedReport.audio_url && <audio controls src={apiUrl(selectedReport.audio_url)} style={{ width: "100%", marginTop: 8 }} />}
              {(selectedReport.image_urls?.length ? selectedReport.image_urls : selectedReport.photo_url ? [selectedReport.photo_url] : []).map((url, idx) => (
                <img key={idx} src={apiUrl(url)} alt={`Report ${idx + 1}`} style={{ marginTop: 10, maxHeight: 190, borderRadius: 10, width: "100%", objectFit: "cover" }} />
              ))}
              {selectedReport.image_analysis?.observation && (
                <div style={{ fontSize: "0.74rem", color: "var(--aqua)", marginTop: 8 }}>
                  {selectedReport.image_analysis.observation}
                </div>
              )}
            </div>

            {(selectedReport.acknowledged_by || selectedReport.resolved_by || selectedReport.rejection_reason) && (
              <div className="activity-item" style={{ marginBottom: 12, fontSize: "0.8rem" }}>
                {selectedReport.acknowledged_by && (
                  <div><strong>{t("reports.acknowledgedBy")}:</strong> {selectedReport.acknowledged_by} ({new Date(selectedReport.acknowledged_at).toLocaleString()})</div>
                )}
                {selectedReport.assigned_authority && (
                  <div><strong>{t("reports.assignedAuthority")}:</strong> {selectedReport.assigned_authority}</div>
                )}
                {selectedReport.resolved_by && (
                  <div><strong>{t("reports.resolvedBy")}:</strong> {selectedReport.resolved_by} ({new Date(selectedReport.resolved_at).toLocaleString()})</div>
                )}
                {selectedReport.resolution_notes && <div><strong>{t("reports.resolutionNotes")}:</strong> {selectedReport.resolution_notes}</div>}
                {selectedReport.rejection_reason && <div style={{ color: "#FCA5A5" }}><strong>{t("reports.rejectionReason")}:</strong> {selectedReport.rejection_reason}</div>}
              </div>
            )}

            {isAdmin ? (
              <div className="activity-item" style={{ marginBottom: 12, borderColor: "rgba(169,139,255,0.48)" }}>
                <div style={{ fontWeight: 700, fontSize: "0.88rem", color: "var(--aqua)", marginBottom: 8 }}>{t("reports.adminActions")}</div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 8 }}>
                  <input className="input-control" placeholder={t("reports.assignPlaceholder")} value={adminAssignTeam} onChange={(e) => setAdminAssignTeam(e.target.value)} />
                  <input className="input-control" placeholder={t("reports.notePlaceholder")} value={adminNote} onChange={(e) => setAdminNote(e.target.value)} />
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 8 }}>
                  <button className="btn btn-outline btn-sm" disabled={adminBusy} onClick={() => handleAdminTransition("Under Review")}>{t("reports.underReview")}</button>
                  <button className="btn btn-outline btn-sm" disabled={adminBusy} onClick={() => handleAdminTransition("Acknowledged")}>{t("reports.acknowledge")}</button>
                  <button className="btn btn-outline btn-sm" disabled={adminBusy} onClick={() => handleAdminTransition("Assigned")}>{t("reports.assignTask")}</button>
                  <button className="btn btn-outline btn-sm" disabled={adminBusy} onClick={() => handleAdminTransition("In Progress")}>{t("reports.markInProgress")}</button>
                  <button className="btn btn-aqua btn-sm" disabled={adminBusy} onClick={() => handleAdminTransition("Resolved")}>
                    <CheckCircle2 size={14} /> {t("reports.markResolved")}
                  </button>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <input className="input-control" placeholder={t("reports.rejectPlaceholder")} value={adminReason} onChange={(e) => setAdminReason(e.target.value)} />
                  <button className="btn btn-outline btn-sm" style={{ borderColor: "#F87171", color: "#FCA5A5" }} disabled={adminBusy} onClick={() => handleAdminTransition("Rejected")}>
                    <XCircle size={14} /> {t("reports.reject")}
                  </button>
                </div>
              </div>
            ) : (
              <div className="activity-item" style={{ marginBottom: 12, fontSize: "0.8rem", color: "var(--muted)" }}>
                <ShieldAlert size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
                {t("reports.readOnlyNotice")}
              </div>
            )}

            <div>
              <strong style={{ fontSize: "0.86rem" }}>{t("reports.auditTrail")}</strong>
              <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 6 }}>
                {(selectedReport.audit_logs || []).map((log) => (
                  <div key={log.id} className="risk-tile" style={{ padding: 8, fontSize: "0.76rem" }}>
                    <strong>{log.previous_status} &rarr; {log.new_status}</strong> &bull; {log.actor_name} ({log.actor_role}) &bull; {new Date(log.created_at).toLocaleString()}
                    {log.note && <div style={{ color: "var(--muted)" }}>{log.note}</div>}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
