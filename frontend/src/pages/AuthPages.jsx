import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Building2, CheckCircle2, Clock, Eye, EyeOff, Lock, Mail, Phone, ShieldCheck, Sparkles } from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { useAuth } from "../context/AuthContext";
import { authApi } from "../services/api";

const ROLES = ["Citizen", "Monitoring Operator", "Municipal Authority", "Administrator"];

function AuthModeSelector({ mode, onSelect, t }) {
  return (
    <div className="auth-mode-tabs" role="tablist" aria-label="Authentication Method">
      <button
        type="button"
        role="tab"
        aria-selected={mode === "email"}
        className={`auth-mode-btn ${mode === "email" ? "active" : ""}`}
        onClick={() => onSelect("email")}
      >
        <Mail size={16} />
        <span>{t("auth.continueEmail")}</span>
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={mode === "phone"}
        className={`auth-mode-btn ${mode === "phone" ? "active" : ""}`}
        onClick={() => onSelect("phone")}
      >
        <Phone size={16} />
        <span>{t("auth.continuePhone")}</span>
      </button>
    </div>
  );
}

function PhoneOtpForm({ defaultRole = "Citizen", showRoleField = false, redirectTarget = "/dashboard" }) {
  const { t } = useTranslation();
  const { verifyPhoneOtp, completePhoneRegistration } = useAuth();
  const navigate = useNavigate();

  const [phoneInput, setPhoneInput] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState(defaultRole);
  const [rememberMe, setRememberMe] = useState(false);

  const [step, setStep] = useState("phone"); // "phone" | "otp" | "complete_reg"
  const [otpCode, setOtpCode] = useState("");
  const [demoOtp, setDemoOtp] = useState("");
  const [isDemoOtpActive, setIsDemoOtpActive] = useState(false);
  const [regToken, setRegToken] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [otpExpiresIn, setOtpExpiresIn] = useState(0);
  const [providerInfo, setProviderInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    authApi
      .phoneStatus()
      .then((res) => setProviderInfo(res))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (cooldown <= 0 && otpExpiresIn <= 0) return undefined;
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
      setOtpExpiresIn((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown, otpExpiresIn]);

  function cleanDigits(val) {
    return val.replace(/\D/g, "").slice(0, 10);
  }

  function formatMmSs(totalSeconds) {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins}:${secs < 10 ? "0" : ""}${secs}`;
  }

  async function handleSendOtp(e) {
    if (e) e.preventDefault();
    setError("");
    setSuccess("");

    const digits = cleanDigits(phoneInput);
    if (!/^[6-9]\d{9}$/.test(digits)) {
      setError(t("auth.errInvalidPhone"));
      return;
    }

    setBusy(true);
    try {
      const res = await authApi.sendPhoneOtp({
        phone_number: `+91${digits}`,
        full_name: fullName.trim() || undefined,
        role,
      });
      setIsDemoOtpActive(Boolean(res.demo_mode));
      setDemoOtp(res.demo_mode && res.demo_otp ? res.demo_otp : "");
      setOtpCode("");
      setSuccess(res.message);
      setStep("otp");
      setCooldown(res.cooldown_seconds || 45);
      setOtpExpiresIn(res.expires_in_seconds || 300);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyOtp(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    const digits = cleanDigits(phoneInput);
    const cleanedOtp = otpCode.replace(/\D/g, "");
    if (!/^\d{4,8}$/.test(cleanedOtp)) {
      setError(t("auth.errInvalidOtp"));
      return;
    }

    setBusy(true);
    try {
      const res = await verifyPhoneOtp({
        phone_number: `+91${digits}`,
        otp_code: cleanedOtp,
        full_name: showRoleField ? (fullName.trim() || undefined) : undefined,
        role,
        remember_me: rememberMe,
      });

      if (res && res.requires_registration) {
        setRegToken(res.registration_token || "");
        setStep("complete_reg");
        setSuccess(t("auth.phoneVerifiedReg"));
        return;
      }

      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCompleteRegistration(e) {
    e.preventDefault();
    setError("");
    if (fullName.trim().length < 2) {
      setError(t("auth.errName"));
      return;
    }
    const digits = cleanDigits(phoneInput);
    setBusy(true);
    try {
      await completePhoneRegistration({
        phone_number: `+91${digits}`,
        registration_token: regToken,
        full_name: fullName.trim(),
        role,
        remember_me: rememberMe,
      });
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      {providerInfo && providerInfo.demo_mode && (
        <div className="demo-otp-box" style={{ fontSize: "0.8rem" }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: 4 }}>
            <span className="demo-mode-pill"><Sparkles size={11} /> {t("auth.demoPhoneBadge")}</span>
            <span style={{ color: "var(--mint)", fontSize: "0.73rem" }}>Dev Only</span>
          </div>
          <span style={{ color: "var(--muted)" }}>{t("auth.demoPhoneInfo")}</span>
        </div>
      )}

      {providerInfo && !providerInfo.configured && !providerInfo.demo_mode && (
        <div className="activity-item" style={{ marginBottom: 14, borderColor: "rgba(251, 191, 36, 0.45)", fontSize: "0.8rem" }}>
          <strong style={{ color: "#FBBF24", display: "block", marginBottom: 3 }}>{t("auth.smsUnavailableTitle")}</strong>
          <span style={{ color: "var(--muted)" }}>{providerInfo.message}</span>
        </div>
      )}

      {error && <div className="form-error">{error}</div>}
      {success && (
        <div className="form-success" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <CheckCircle2 size={16} /> <span>{success}</span>
        </div>
      )}

      {step === "phone" && (
        <form onSubmit={handleSendOtp}>
          <div className="form-field">
            <label htmlFor="phone-number-input">{t("auth.phoneLabel")}</label>
            <div className="phone-input-group">
              <span className="phone-prefix">+91</span>
              <input
                id="phone-number-input"
                type="tel"
                inputMode="numeric"
                autoComplete="tel-national"
                className="input-control phone-number-field"
                placeholder={t("auth.phonePlaceholder")}
                value={phoneInput}
                onChange={(e) => setPhoneInput(cleanDigits(e.target.value))}
                required
              />
            </div>
            <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
              {providerInfo?.demo_mode ? t("auth.demoPhoneHelper") : t("auth.phoneHelper")}
            </span>
          </div>

          {showRoleField && (
            <>
              <div className="form-field">
                <label htmlFor="phone-fullname">{t("auth.optionalName")}</label>
                <input
                  id="phone-fullname"
                  type="text"
                  className="input-control"
                  placeholder="e.g. Ramesh Kumar"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>

              <div className="form-field">
                <label htmlFor="phone-role">{t("auth.role")}</label>
                <select id="phone-role" className="input-control" value={role} onChange={(e) => setRole(e.target.value)}>
                  {ROLES.map((r) => (
                    <option key={r} value={r}>{t(`common.roles.${r}`)}</option>
                  ))}
                </select>
              </div>
            </>
          )}

          <button type="submit" className="btn btn-aqua" style={{ width: "100%" }} disabled={busy}>
            <Phone size={16} /> {busy ? t("auth.sendingOtp") : t("auth.sendOtp")}
          </button>
        </form>
      )}

      {step === "otp" && (
        <form onSubmit={handleVerifyOtp}>
          <div className="activity-item" style={{ marginBottom: 14, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
            <div style={{ fontSize: "0.84rem" }}>
              <span style={{ color: "var(--muted)" }}>
                {isDemoOtpActive ? t("auth.demoOtpFor") : t("auth.otpSentTo")}{" "}
              </span>
              <strong>+91 {phoneInput}</strong>
              {otpExpiresIn > 0 && (
                <span style={{ display: "inline-flex", alignItems: "center", gap: 4, marginLeft: 8, color: "var(--mint)", fontSize: "0.75rem" }}>
                  <Clock size={12} /> {formatMmSs(otpExpiresIn)}
                </span>
              )}
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => {
                setStep("phone");
                setOtpCode("");
                setDemoOtp("");
                setError("");
                setSuccess("");
              }}
            >
              {t("auth.changePhone")}
            </button>
          </div>

          {isDemoOtpActive && demoOtp && (
            <div className="demo-otp-box" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
              <div>
                <span style={{ fontSize: "0.74rem", color: "var(--muted)", display: "block" }}>
                  {t("auth.demoOtpDisplayLabel")}
                </span>
                <strong style={{ fontSize: "1.35rem", letterSpacing: "0.24em", color: "#FFFFFF" }}>{demoOtp}</strong>
              </div>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => setOtpCode(demoOtp)}
              >
                {t("auth.fillDemoOtp")}
              </button>
            </div>
          )}

          <div className="form-field">
            <label htmlFor="phone-otp-code">{t("auth.otpLabel")}</label>
            <input
              id="phone-otp-code"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              className="input-control otp-input-box"
              placeholder={t("auth.otpPlaceholder")}
              maxLength={6}
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              required
            />
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, fontSize: "0.83rem" }}>
            <label style={{ display: "inline-flex", alignItems: "center", gap: 8, color: "var(--muted)", cursor: "pointer" }}>
              <input type="checkbox" checked={rememberMe} onChange={(e) => setRememberMe(e.target.checked)} />
              {t("auth.rememberMe")}
            </label>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              disabled={cooldown > 0 || busy}
              onClick={() => handleSendOtp()}
              style={{ color: cooldown > 0 ? "var(--muted)" : "var(--mint)" }}
            >
              {cooldown > 0 ? `${t("auth.resendWait")} ${cooldown}s` : t("auth.resendOtp")}
            </button>
          </div>

          <button type="submit" className="btn btn-aqua" style={{ width: "100%" }} disabled={busy}>
            <ShieldCheck size={16} /> {busy ? t("auth.verifyingOtp") : t("auth.verifyOtpBtn")}
          </button>
        </form>
      )}

      {step === "complete_reg" && (
        <form onSubmit={handleCompleteRegistration}>
          <div className="activity-item" style={{ marginBottom: 14, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ fontSize: "0.84rem" }}>
              <span style={{ color: "var(--muted)" }}>{t("auth.verifiedNumber")}: </span>
              <strong>+91 {phoneInput}</strong>
            </div>
            <span className="badge badge-low">Verified</span>
          </div>

          <div className="form-field">
            <label htmlFor="phone-reg-name">{t("auth.fullName")}</label>
            <input
              id="phone-reg-name"
              type="text"
              className="input-control"
              placeholder="e.g. Ramesh Kumar"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="phone-reg-role">{t("auth.role")}</label>
            <select id="phone-reg-role" className="input-control" value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>{t(`common.roles.${r}`)}</option>
              ))}
            </select>
          </div>

          <button type="submit" className="btn btn-aqua" style={{ width: "100%" }} disabled={busy}>
            <ShieldCheck size={16} /> {busy ? t("auth.creating") : t("auth.completePhoneRegBtn")}
          </button>
        </form>
      )}
    </div>
  );
}

export function SignInPage() {
  const { t } = useTranslation();
  const [authMode, setAuthMode] = useState("email"); // "email" | "phone"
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
      <div className="hero-split" style={{ opacity: 0.34 }}>
        <div className="hero-pane-then" />
        <div className="hero-pane-now" />
      </div>
      <div className="hero-overlay" />
      <div className="glass-card auth-card" style={{ position: "relative", zIndex: 2 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <Link to="/"><BrandLogo /></Link>
          <Link to="/" className="btn btn-ghost btn-sm"><ArrowLeft size={14} /> {t("auth.backHome")}</Link>
        </div>

        <div style={{ marginBottom: 14, display: "flex", justifyContent: "flex-end" }}>
          <LanguageSwitcher compact />
        </div>

        <h1 style={{ fontSize: "1.55rem", marginBottom: 6 }}>{t("auth.signInTitle")}</h1>
        <p style={{ color: "var(--muted)", fontSize: "0.88rem", margin: "0 0 16px" }}>{t("auth.signInSub")}</p>

        <AuthModeSelector mode={authMode} onSelect={(m) => { setAuthMode(m); setError(""); }} t={t} />

        {authMode === "phone" ? (
          <PhoneOtpForm defaultRole="Citizen" redirectTarget={redirectTarget} />
        ) : (
          <>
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

            <div style={{ marginTop: 12, display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6 }}>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => {
                  setEmail("citizen@vrishabha.city");
                  setPassword("Citizen@2026");
                  setError("");
                }}
              >
                {t("auth.demoCitizen")}
              </button>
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
          </>
        )}

        <p style={{ textAlign: "center", color: "var(--muted)", fontSize: "0.86rem", margin: "18px 0 0" }}>
          {t("auth.noAccount")}{" "}
          <Link to="/register" style={{ color: "var(--mint)", fontWeight: 600 }}>{t("auth.createAccountLink")}</Link>
        </p>

        <div className="org-login-cta">
          <div style={{ textAlign: "center", fontSize: "0.78rem", color: "var(--muted)" }}>
            {t("orgAuth.orgSwitchPrompt")}
          </div>
          <Link to="/org-login" className="btn btn-outline" style={{ width: "100%" }}>
            <Building2 size={16} /> {t("orgAuth.orgLoginBtn")}
          </Link>
        </div>
      </div>
    </div>
  );
}

export function RegisterPage() {
  const { t } = useTranslation();
  const [authMode, setAuthMode] = useState("email");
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
      <div className="hero-split" style={{ opacity: 0.34 }}>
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
        <p style={{ color: "var(--muted)", fontSize: "0.86rem", margin: "0 0 16px" }}>{t("auth.registerSub")}</p>

        <AuthModeSelector mode={authMode} onSelect={(m) => { setAuthMode(m); setError(""); }} t={t} />

        {authMode === "phone" ? (
          <PhoneOtpForm defaultRole="Citizen" showRoleField redirectTarget="/dashboard" />
        ) : (
          <>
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
          </>
        )}

        <p style={{ textAlign: "center", color: "var(--muted)", fontSize: "0.86rem", margin: "16px 0 0" }}>
          {t("auth.haveAccount")}{" "}
          <Link to="/login" style={{ color: "var(--mint)", fontWeight: 600 }}>{t("nav.signIn")}</Link>
        </p>

        <div className="org-login-cta">
          <Link to="/org-login" className="btn btn-outline" style={{ width: "100%" }}>
            <Building2 size={16} /> {t("orgAuth.orgLoginBtn")}
          </Link>
        </div>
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
      <div className="hero-split" style={{ opacity: 0.34 }}>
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
