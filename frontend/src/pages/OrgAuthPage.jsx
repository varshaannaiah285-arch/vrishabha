import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  Sparkles,
  UserCheck,
} from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { useOrgAuth } from "../context/OrgAuthContext";
import { DEMO_ORGANISATIONS } from "../data/demoOrganisations";

export default function OrgAuthPage() {
  const { t } = useTranslation();
  const { loginOrganisation } = useOrgAuth();
  const navigate = useNavigate();

  const [organisationName, setOrganisationName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [forgotNotice, setForgotNotice] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setForgotNotice(false);

    if (!organisationName.trim() || !email.trim() || !password) {
      setError(t("orgAuth.errEmptyFields"));
      return;
    }

    setSubmitting(true);
    try {
      await loginOrganisation({
        organisationName: organisationName.trim(),
        email: email.trim(),
        password,
      });
      navigate("/org-dashboard", { replace: true });
    } catch (err) {
      setError(err.errorKey ? t(err.errorKey) : err.message);
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemoOrg(org) {
    setOrganisationName(org.name);
    setEmail(org.email);
    setPassword(org.password);
    setError("");
    setForgotNotice(false);
  }

  return (
    <div className="auth-page">
      <div className="hero-split" style={{ opacity: 0.34 }}>
        <div className="hero-pane-then" />
        <div className="hero-pane-now" />
      </div>
      <div className="hero-overlay" />

      <div className="org-auth-shell" style={{ position: "relative", zIndex: 2 }}>
        <div className="glass-card auth-card" style={{ width: "100%" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 8 }}>
            <Link to="/"><BrandLogo /></Link>
            <Link to="/login" className="btn btn-ghost btn-sm">
              <ArrowLeft size={14} /> {t("orgAuth.backToUserLogin")}
            </Link>
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 14, flexWrap: "wrap" }}>
            <span className="demo-mode-pill">
              <Sparkles size={13} /> {t("orgAuth.demoBadge")}
            </span>
            <LanguageSwitcher compact />
          </div>

          <h1 style={{ fontSize: "1.55rem", marginBottom: 6 }}>{t("orgAuth.welcomeTitle")}</h1>
          <p style={{ color: "var(--muted)", fontSize: "0.88rem", margin: "0 0 18px" }}>
            {t("orgAuth.welcomeDesc")}
          </p>

          {error && <div className="form-error">{error}</div>}
          {forgotNotice && (
            <div className="form-success" style={{ marginBottom: 14, fontSize: "0.83rem" }}>
              <strong style={{ display: "block", marginBottom: 3 }}>{t("orgAuth.forgotDemoTitle")}</strong>
              <span>{t("orgAuth.forgotDemoMsg")}</span>
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="form-field">
              <label htmlFor="org-name-input">{t("orgAuth.orgName")}</label>
              <div className="input-wrap">
                <input
                  id="org-name-input"
                  type="text"
                  className="input-control"
                  style={{ paddingLeft: 38 }}
                  placeholder="e.g. Green City Foundation"
                  value={organisationName}
                  onChange={(e) => setOrganisationName(e.target.value)}
                  required
                />
                <Building2 size={16} style={{ position: "absolute", left: 12, color: "var(--lavender)", pointerEvents: "none" }} />
              </div>
            </div>

            <div className="form-field">
              <label htmlFor="org-email-input">{t("orgAuth.orgEmail")}</label>
              <div className="input-wrap">
                <input
                  id="org-email-input"
                  type="email"
                  className="input-control"
                  style={{ paddingLeft: 38 }}
                  placeholder="contact@greencityfoundation.demo"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
                <Mail size={16} style={{ position: "absolute", left: 12, color: "var(--lavender)", pointerEvents: "none" }} />
              </div>
            </div>

            <div className="form-field">
              <label htmlFor="org-password-input">{t("auth.password")}</label>
              <div className="input-wrap">
                <input
                  id="org-password-input"
                  type={showPw ? "text" : "password"}
                  className="input-control"
                  style={{ paddingLeft: 38, paddingRight: 42 }}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <KeyRound size={16} style={{ position: "absolute", left: 12, color: "var(--lavender)", pointerEvents: "none" }} />
                <button
                  type="button"
                  className="pw-toggle"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? t("auth.hidePw") : t("auth.showPw")}
                >
                  {showPw ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18, fontSize: "0.84rem" }}>
              <Link to="/login" style={{ color: "var(--muted)", display: "inline-flex", alignItems: "center", gap: 6 }}>
                <UserCheck size={14} /> {t("orgAuth.switchToUser")}
              </Link>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                style={{ padding: "4px 8px", color: "var(--aqua)" }}
                onClick={() => setForgotNotice((v) => !v)}
              >
                {t("auth.forgotPw")}
              </button>
            </div>

            <button type="submit" className="btn btn-aqua" style={{ width: "100%" }} disabled={submitting}>
              <Lock size={16} /> {submitting ? t("orgAuth.loggingIn") : t("orgAuth.loginBtn")}
            </button>
          </form>
        </div>

        {/* Clearly labelled Demo Credentials card */}
        <aside className="glass-card org-demo-creds-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, gap: 8 }}>
            <h2 style={{ fontSize: "1.08rem", margin: 0 }}>{t("orgAuth.demoCredsTitle")}</h2>
            <span className="demo-mode-pill">{t("orgAuth.demoBadge")}</span>
          </div>
          <p style={{ color: "var(--muted)", fontSize: "0.82rem", margin: "0 0 14px", lineHeight: 1.5 }}>
            {t("orgAuth.demoCredsDesc")}
          </p>

          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {DEMO_ORGANISATIONS.map((org) => {
              const selected = email.trim().toLowerCase() === org.email.toLowerCase();
              return (
                <div
                  key={org.id}
                  className="activity-item"
                  style={{
                    borderColor: selected ? "rgba(182, 92, 255, 0.72)" : "rgba(169, 139, 255, 0.25)",
                    background: selected ? "rgba(72, 32, 128, 0.42)" : "rgba(16, 11, 36, 0.62)",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                    <div>
                      <strong style={{ color: "#FFFFFF", fontSize: "0.92rem", display: "block" }}>{org.name}</strong>
                      <span style={{ color: "var(--lilac)", fontSize: "0.75rem" }}>{org.category}</span>
                    </div>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={() => fillDemoOrg(org)}
                    >
                      {selected ? <><CheckCircle2 size={13} /> {t("orgAuth.filledBtn")}</> : t("orgAuth.useDemoBtn")}
                    </button>
                  </div>
                  <div style={{ marginTop: 8, fontSize: "0.78rem", color: "var(--muted)", display: "grid", gap: 2 }}>
                    <div><strong style={{ color: "var(--lilac)" }}>{t("orgAuth.orgEmail")}:</strong> <code>{org.email}</code></div>
                    <div><strong style={{ color: "var(--lilac)" }}>{t("auth.password")}:</strong> <code>{org.password}</code></div>
                  </div>
                </div>
              );
            })}
          </div>
        </aside>
      </div>
    </div>
  );
}
