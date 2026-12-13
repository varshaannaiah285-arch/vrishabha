import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Save, Shield, UserCheck } from "lucide-react";
import { dashboardApi } from "../services/api";

export default function SettingsView({ user, settings, onSettingsSaved, onProfileUpdated }) {
  const { t, i18n } = useTranslation();
  const isAdmin = user?.role === "Administrator";

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [prefs, setPrefs] = useState(
    settings || {
      language: i18n.language || "en",
      map_default_view: "catchment",
      map_default_layer: "all",
      show_drain_nodes: true,
      show_citizen_reports: true,
      show_risk_markers: true,
      notify_critical: true,
      notify_high: true,
      notify_reports: true,
      notify_maintenance: true,
      theme_mode: "dark",
      date_format: "DD MMM YYYY",
    }
  );

  const [adminUsers, setAdminUsers] = useState([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (settings) setPrefs(settings);
  }, [settings]);

  useEffect(() => {
    if (isAdmin) {
      dashboardApi.adminListUsers().then(setAdminUsers).catch(() => {});
    }
  }, [isAdmin]);

  async function saveProfile(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const updated = await dashboardApi.updateProfile({ full_name: fullName, email });
      setMsg(t("settings.savedMsg"));
      if (onProfileUpdated) onProfileUpdated(updated);
    } catch (error) {
      setErr(error.message);
    }
  }

  async function savePassword(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await dashboardApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setMsg(t("settings.savedMsg"));
    } catch (error) {
      setErr(error.message);
    }
  }

  async function savePreferences(e) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const saved = await dashboardApi.updateSettings(prefs);
      setPrefs(saved);
      document.body.setAttribute("data-theme", saved.theme_mode);
      if (saved.language && saved.language !== i18n.language) {
        await i18n.changeLanguage(saved.language);
      }
      setMsg(t("settings.savedMsg"));
      if (onSettingsSaved) onSettingsSaved(saved);
    } catch (error) {
      setErr(error.message);
    }
  }

  async function handleRoleChange(userId, newRole) {
    setMsg("");
    setErr("");
    try {
      const updated = await dashboardApi.adminUpdateUser(userId, { role: newRole });
      setAdminUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
      setMsg(`${updated.email} -> ${updated.role}`);
    } catch (error) {
      setErr(error.message);
    }
  }

  async function handleActiveToggle(targetUser) {
    setMsg("");
    setErr("");
    try {
      const updated = await dashboardApi.adminUpdateUser(targetUser.id, { is_active: !targetUser.is_active });
      setAdminUsers((prev) => prev.map((u) => (u.id === targetUser.id ? updated : u)));
      setMsg(`${updated.email}`);
    } catch (error) {
      setErr(error.message);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {msg && <div className="form-success" style={{ marginBottom: 0 }}>{msg}</div>}
      {err && <div className="form-error" style={{ marginBottom: 0 }}>{err}</div>}

      <div className="dash-grid-2">
        <form className="glass-card" style={{ padding: 18 }} onSubmit={saveProfile}>
          <h3 style={{ fontSize: "1.04rem", marginBottom: 12 }}>{t("settings.profileTitle")}</h3>
          <div className="form-field">
            <label>{t("settings.fullName")}</label>
            <input className="input-control" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          </div>
          <div className="form-field">
            <label>{t("settings.email")}</label>
            <input type="email" className="input-control" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="activity-item" style={{ marginBottom: 12, fontSize: "0.8rem" }}>
            <strong>{t("settings.assignedRole")}:</strong> {t(`common.roles.${user?.role}`, user?.role)}
          </div>
          <button type="submit" className="btn btn-aqua btn-sm"><Save size={14} /> {t("settings.saveProfile")}</button>
        </form>

        <form className="glass-card" style={{ padding: 18 }} onSubmit={savePassword}>
          <h3 style={{ fontSize: "1.04rem", marginBottom: 12 }}>{t("settings.passwordTitle")}</h3>
          <div className="form-field">
            <label>{t("settings.currentPw")}</label>
            <input type="password" className="input-control" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} required />
          </div>
          <div className="form-field">
            <label>{t("settings.newPw")}</label>
            <input type="password" className="input-control" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
          </div>
          <div className="form-field">
            <label>{t("settings.confirmPw")}</label>
            <input type="password" className="input-control" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required />
          </div>
          <button type="submit" className="btn btn-outline btn-sm">{t("settings.updatePw")}</button>
        </form>
      </div>

      <form className="glass-card" style={{ padding: 18 }} onSubmit={savePreferences}>
        <h3 style={{ fontSize: "1.04rem", marginBottom: 12 }}>{t("settings.prefsTitle")}</h3>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label>{t("settings.languageSetting")}</label>
            <select className="input-control" value={prefs.language} onChange={(e) => setPrefs({ ...prefs, language: e.target.value })}>
              <option value="en">English</option>
              <option value="kn">ಕನ್ನಡ (Kannada)</option>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="te">తెలుగు (Telugu)</option>
              <option value="ta">தமிழ் (Tamil)</option>
            </select>
          </div>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label>{t("settings.mapView")}</label>
            <select className="input-control" value={prefs.map_default_view} onChange={(e) => setPrefs({ ...prefs, map_default_view: e.target.value })}>
              <option value="catchment">Catchment</option>
              <option value="city">Citywide</option>
              <option value="gps">GPS</option>
            </select>
          </div>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label>{t("settings.mapLayer")}</label>
            <select className="input-control" value={prefs.map_default_layer} onChange={(e) => setPrefs({ ...prefs, map_default_layer: e.target.value })}>
              <option value="all">{t("map.allLayers")}</option>
              <option value="drains">{t("map.drainNodes")}</option>
              <option value="hotspots">{t("map.hotspots")}</option>
              <option value="alerts">{t("map.alerts")}</option>
              <option value="reports">{t("map.citizenReports")}</option>
            </select>
          </div>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label>{t("settings.displayMode")}</label>
            <select className="input-control" value={prefs.theme_mode} onChange={(e) => setPrefs({ ...prefs, theme_mode: e.target.value })}>
              <option value="dark">{t("settings.darkMode")}</option>
              <option value="light">{t("settings.lightMode")}</option>
            </select>
          </div>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label>{t("settings.dateFormat")}</label>
            <select className="input-control" value={prefs.date_format} onChange={(e) => setPrefs({ ...prefs, date_format: e.target.value })}>
              <option value="DD MMM YYYY">DD MMM YYYY</option>
              <option value="YYYY-MM-DD">YYYY-MM-DD</option>
            </select>
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 8, marginTop: 12, fontSize: "0.82rem" }}>
          <label><input type="checkbox" checked={prefs.show_drain_nodes} onChange={(e) => setPrefs({ ...prefs, show_drain_nodes: e.target.checked })} /> {t("settings.showDrains")}</label>
          <label><input type="checkbox" checked={prefs.show_citizen_reports} onChange={(e) => setPrefs({ ...prefs, show_citizen_reports: e.target.checked })} /> {t("settings.showReports")}</label>
          <label><input type="checkbox" checked={prefs.show_risk_markers} onChange={(e) => setPrefs({ ...prefs, show_risk_markers: e.target.checked })} /> {t("settings.showHotspots")}</label>
          <label><input type="checkbox" checked={prefs.notify_critical} onChange={(e) => setPrefs({ ...prefs, notify_critical: e.target.checked })} /> {t("settings.notifyCrit")}</label>
          <label><input type="checkbox" checked={prefs.notify_high} onChange={(e) => setPrefs({ ...prefs, notify_high: e.target.checked })} /> {t("settings.notifyHigh")}</label>
          <label><input type="checkbox" checked={prefs.notify_reports} onChange={(e) => setPrefs({ ...prefs, notify_reports: e.target.checked })} /> {t("settings.notifyReports")}</label>
          <label><input type="checkbox" checked={prefs.notify_maintenance} onChange={(e) => setPrefs({ ...prefs, notify_maintenance: e.target.checked })} /> {t("settings.notifyMaint")}</label>
        </div>

        <button type="submit" className="btn btn-aqua btn-sm" style={{ marginTop: 14 }}>
          <Save size={14} /> {t("settings.saveAll")}
        </button>
      </form>

      {isAdmin && (
        <div className="glass-card" style={{ padding: 18 }}>
          <h3 style={{ fontSize: "1.04rem", marginBottom: 10, display: "flex", alignItems: "center", gap: 8 }}>
            <Shield size={17} color="#A98BFF" /> {t("settings.adminTitle")}
          </h3>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>{t("settings.fullName")}</th>
                  <th>{t("settings.email")}</th>
                  <th>{t("auth.role")}</th>
                  <th>{t("live.status")}</th>
                  <th>{t("maintenance.actionLabel")}</th>
                </tr>
              </thead>
              <tbody>
                {adminUsers.map((u) => (
                  <tr key={u.id}>
                    <td>{u.id}</td>
                    <td>{u.full_name}</td>
                    <td>{u.email}</td>
                    <td>
                      <select className="input-control" style={{ width: "auto", padding: "5px 8px" }} value={u.role} onChange={(e) => handleRoleChange(u.id, e.target.value)}>
                        <option value="Citizen">{t("common.roles.Citizen")}</option>
                        <option value="Administrator">{t("common.roles.Administrator")}</option>
                        <option value="Municipal Authority">{t("common.roles.Municipal Authority")}</option>
                        <option value="Monitoring Operator">{t("common.roles.Monitoring Operator")}</option>
                      </select>
                    </td>
                    <td>{u.is_active ? t("common.yes") : t("common.no")}</td>
                    <td>
                      <button type="button" className="btn btn-outline btn-sm" onClick={() => handleActiveToggle(u)} disabled={u.id === user.id}>
                        <UserCheck size={12} /> {u.is_active ? "Disable" : "Enable"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
