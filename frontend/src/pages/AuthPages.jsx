import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff, Lock, Mail, ShieldCheck } from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { useAuth } from "../context/AuthContext";
import { authApi } from "../services/api";

const ROLES = ["Administrator", "Municipal Authority", "Monitoring Operator"];

export function SignInPage() {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget = location.state?.from || "/dashboard";

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!email.trim() || !password) {
      setError(t("auth.errEmptyLogin"));
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password, rememberMe);
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="hero-split" style={{ opacity: 0.25 }}>
        <div className="hero-pane-then" />
        <div className="hero-pane-now" />
      </div>
      <div className="hero-overlay" />
      <div className="glass-card auth-card" style={{ position: "relative", zIndex: 2 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <Link to="/"><BrandLogo /></Link>
          <Link to="/" className="btn btn-ghost btn-sm"><ArrowLeft size={14} /> {t("auth.backHome")}</Link>
        </div>

        <div style={{ marginBottom: 16, display: "flex", justifyContent: "flex-end" }}>
          <LanguageSwitcher compact />
        </div>

        <h1 style={{ fontSize: "1.55rem", marginBottom: 6 }}>{t("auth.signInTitle")}</h1>
        <p style={{ color: "var(--muted)", fontSize: "0.88rem", margin: "0 0 18px" }}>{t("auth.signInSub")}</p>

        {error && <div className="form-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-field">
            <label htmlFor="login-email">{t("auth.email")}</label>
            <input
              id="login-email"
              type="email"
              className="input-control"
              placeholder="operator@vrishabha.city"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="login-password">{t("auth.password")}</label>
            <div className="input-wrap">
              <input
                id="login-password"
                type={showPw ? "text" : "password"}
                className="input-control"
                style={{ paddingRight: 42 }}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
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
            <label style={{ display: "inline-flex", alignItems: "center", gap: 8, color: "var(--muted)", cursor: "pointer" }}>
              <input type="checkbox" checked={rememberMe} onChange={(e) => setRememberMe(e.target.checked)} />
              {t("auth.rememberMe")}
            </label>
            <Link to="/forgot-password" style={{ color: "var(--aqua)" }}>{t("auth.forgotPw")}</Link>
          </div>

          <button type="submit" className="btn btn-aqua" style={{ width: "100%" }} disabled={submitting}>
            <Lock size={16} /> {submitting ? t("auth.signingIn") : t("auth.signInBtn")}
          </button>
        </form>

        <div style={{ marginTop: 12, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => {
              setEmail("operator@vrishabha.city");
              setPassword("Vrishabha@2026");
              setError("");
            }}
          >
            {t("auth.demoOperator")}
          </button>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => {
              setEmail("admin@vrishabha.city");
              setPassword("Admin@2026");
              setError("");
            }}
          >
            {t("auth.demoAdmin")}
          </button>
        </div>

        <p style={{ textAlign: "center", color: "var(--muted)", fontSize: "0.86rem", margin: "18px 0 0" }}>
          {t("auth.noAccount")}{" "}
          <Link to="/register" style={{ color: "var(--aqua)", fontWeight: 600 }}>{t("auth.createAccountLink")}</Link>
        </p>
      </div>
    </div>
  );
}

export function RegisterPage() {
  const { t } = useTranslation();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [role, setRole] = useState("Monitoring Operator");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { register } = useAuth();
  const navigate = useNavigate();

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (fullName.trim().length < 2) {
      setError(t("auth.errName"));
      return;
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setError(t("auth.errPwWeak"));
      return;
    }
    if (password !== confirmPassword) {
      setError(t("auth.errPwMatch"));
      return;
    }
    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
        role,
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="hero-split" style={{ opacity: 0.25 }}>
        <div className="hero-pane-then" />
        <div className="hero-pane-now" />
      </div>
      <div className="hero-overlay" />
      <div className="glass-card auth-card" style={{ position: "relative", zIndex: 2 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <Link to="/"><BrandLogo /></Link>
          <Link to="/" className="btn btn-ghost btn-sm"><ArrowLeft size={14} /> {t("auth.backHome")}</Link>
        </div>

        <div style={{ marginBottom: 14, display: "flex", justifyContent: "flex-end" }}>
          <LanguageSwitcher compact />
        </div>

        <h1 style={{ fontSize: "1.5rem", marginBottom: 6 }}>{t("auth.registerTitle")}</h1>
        <p style={{ color: "var(--muted)", fontSize: "0.86rem", margin: "0 0 18px" }}>{t("auth.registerSub")}</p>

        {error && <div className="form-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-field">
            <label htmlFor="reg-name">{t("auth.fullName")}</label>
            <input id="reg-name" type="text" className="input-control" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          </div>
          <div className="form-field">
            <label htmlFor="reg-email">{t("auth.email")}</label>
            <input id="reg-email" type="email" className="input-control" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="form-field">
            <label htmlFor="reg-role">{t("auth.role")}</label>
            <select id="reg-role" className="input-control" value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => <option key={r} value={r}>{t(`common.roles.${r}`)}</option>)}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="reg-password">{t("auth.passwordHint")}</label>
            <div className="input-wrap">
              <input
                id="reg-password"
                type={showPw ? "text" : "password"}
                className="input-control"
                style={{ paddingRight: 42 }}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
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
          <div className="form-field">
            <label htmlFor="reg-confirm">{t("auth.confirmPassword")}</label>
            <input id="reg-confirm" type={showPw ? "text" : "password"} className="input-control" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required />
          </div>

          <button type="submit" className="btn btn-aqua" style={{ width: "100%", marginTop: 4 }} disabled={submitting}>
            <ShieldCheck size={16} /> {submitting ? t("auth.creating") : t("auth.createBtn")}
          </button>
        </form>

        <p style={{ textAlign: "center", color: "var(--muted)", fontSize: "0.86rem", margin: "16px 0 0" }}>
          {t("auth.haveAccount")}{" "}
          <Link to="/login" style={{ color: "var(--aqua)", fontWeight: 600 }}>{t("nav.signIn")}</Link>
        </p>
      </div>
    </div>
  );
}

export function ForgotPasswordPage() {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    setSubmitting(true);
    try {
      const res = await authApi.forgotPassword(email.trim());
      setMessage(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="hero-split" style={{ opacity: 0.25 }}>
        <div className="hero-pane-then" />
        <div className="hero-pane-now" />
      </div>
      <div className="hero-overlay" />
      <div className="glass-card auth-card" style={{ position: "relative", zIndex: 2 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <Link to="/"><BrandLogo /></Link>
          <Link to="/login" className="btn btn-ghost btn-sm"><ArrowLeft size={14} /> {t("nav.signIn")}</Link>
        </div>

        <div style={{ marginBottom: 14, display: "flex", justifyContent: "flex-end" }}>
          <LanguageSwitcher compact />
        </div>

        <h1 style={{ fontSize: "1.45rem", marginBottom: 6 }}>{t("auth.resetTitle")}</h1>
        <p style={{ color: "var(--muted)", fontSize: "0.86rem", margin: "0 0 18px" }}>{t("auth.resetSub")}</p>

        {error && <div className="form-error">{error}</div>}
        {message && <div className="form-success">{message}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-field">
            <label htmlFor="fp-email">{t("auth.email")}</label>
            <input id="fp-email" type="email" className="input-control" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <button type="submit" className="btn btn-aqua" style={{ width: "100%" }} disabled={submitting}>
            <Mail size={16} /> {submitting ? t("auth.submitting") : t("auth.resetBtn")}
          </button>
        </form>
      </div>
    </div>
  );
}
