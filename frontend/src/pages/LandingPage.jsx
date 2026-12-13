import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BellRing,
  Bot,
  Droplets,
  Layers,
  MapPin,
  Menu,
  MessageSquareWarning,
  Radar,
  ShieldAlert,
  X,
} from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import HeroRiverFlow from "../components/HeroRiverFlow";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { useAuth } from "../context/AuthContext";

const FEATURE_ICONS = [Droplets, Radar, ShieldAlert, MapPin, Bot, MessageSquareWarning, BellRing, Layers];
const STAGE_THUMBS = ["/river-then.jpg", "/river-now.jpg", "/journey-intel.jpg", "/journey-beyond.jpg"];

export default function LandingPage() {
  const { t, i18n } = useTranslation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isAuthenticated } = useAuth();

  useEffect(() => {
    document.title = `${t("common.brand")} — ${t("common.subtitle")}`;
  }, [i18n.language, t]);

  const features = t("landing.features", { returnObjects: true }) || [];
  const stages = [
    { img: STAGE_THUMBS[0], title: t("landing.stages.s1Num"), desc: t("landing.stages.s1Desc") },
    { img: STAGE_THUMBS[1], title: t("landing.stages.s2Num"), desc: t("landing.stages.s2Desc") },
    { img: STAGE_THUMBS[2], title: t("landing.stages.s3Num"), desc: t("landing.stages.s3Desc") },
    { img: STAGE_THUMBS[3], title: t("landing.stages.s4Num"), desc: t("landing.stages.s4Desc") },
  ];

  return (
    <div id="home">
      {/* Transparent Header */}
      <header className="nav-wrap">
        <div className="container nav-inner">
          <a href="#home" aria-label="VRISHABHA Home">
            <BrandLogo />
          </a>

          <nav className="nav-links" aria-label="Primary Navigation">
            <a href="#home" className="nav-active">{t("nav.home")}</a>
            <a href="#features">{t("nav.features")}</a>
            <a href="#about">{t("nav.about")}</a>
            <Link to={isAuthenticated ? "/dashboard" : "/login"}>{t("nav.dashboard")}</Link>
            <a href="#contact">{t("nav.contact")}</a>
          </nav>

          <div className="nav-actions">
            <LanguageSwitcher compact />
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn btn-aqua btn-sm">
                {t("nav.dashboard")} <ArrowRight size={14} />
              </Link>
            ) : (
              <Link to="/login" className="btn btn-aqua btn-sm">
                {t("nav.loginSignUp")}
              </Link>
            )}
          </div>

          <button className="mobile-menu-btn" aria-label="Toggle Menu" onClick={() => setMobileOpen((v) => !v)}>
            {mobileOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>

        {mobileOpen && (
          <div className="container" style={{ paddingBottom: 16, display: "flex", flexDirection: "column", gap: 10 }}>
            <LanguageSwitcher />
            <a href="#home" onClick={() => setMobileOpen(false)}>{t("nav.home")}</a>
            <a href="#features" onClick={() => setMobileOpen(false)}>{t("nav.features")}</a>
            <a href="#about" onClick={() => setMobileOpen(false)}>{t("nav.about")}</a>
            <Link to={isAuthenticated ? "/dashboard" : "/login"} onClick={() => setMobileOpen(false)}>{t("nav.dashboard")}</Link>
            <a href="#contact" onClick={() => setMobileOpen(false)}>{t("nav.contact")}</a>
            <Link to={isAuthenticated ? "/dashboard" : "/login"} className="btn btn-aqua btn-sm" onClick={() => setMobileOpen(false)}>
              {t("nav.loginSignUp")}
            </Link>
          </div>
        )}
      </header>

      {/* Radiant Purple Cityscape & River Hero */}
      <section className="hero-section">
        <div className="hero-backdrop-vibrant" />
        <HeroRiverFlow />
        <div className="hero-overlay" />
        <div className="hero-water-sheen" aria-hidden="true" />
        <div className="hero-particles" aria-hidden="true">
          <span /><span /><span /><span /><span /><span /><span /><span />
        </div>

        <div className="hero-side-badge left">
          <strong style={{ color: "#FFFFFF" }}>{t("landing.thenTitle")}</strong>
          <div style={{ color: "#EAE0FF" }}>{t("landing.thenSub")}</div>
        </div>

        <div className="hero-side-badge right">
          <strong style={{ color: "#FFFFFF" }}>{t("landing.nowTitle")}</strong>
          <div style={{ color: "#EAE0FF" }}>{t("landing.nowSub")}</div>
        </div>

        <div className="container hero-center">
          {/* Crisp Vidhana Soudha architectural silhouette crest */}
          <svg className="hero-anim-1" width="164" height="38" viewBox="0 0 180 40" fill="none" style={{ opacity: 0.92, marginBottom: 4 }} aria-hidden="true">
            <path d="M10 38H170M25 38V24H55V16H78L90 6L102 16H125V24H155V38M65 38V24M115 38V24M90 6V2" stroke="#FFFFFF" strokeWidth="1.7" strokeLinecap="round" />
          </svg>

          <div className="hero-anim-1">
            <span className="pill hero-badge-pill">{t("landing.heroBadge")}</span>
          </div>
          <h1 className="hero-title hero-anim-2 notranslate" translate="no">
            {t("landing.brandPrefix")}<span className="hero-title-accent">{t("landing.brandAccent")}</span>
          </h1>
          <p className="hero-tagline hero-anim-3">&ldquo;{t("common.tagline")}&rdquo;</p>
          <p className="hero-desc hero-anim-4">{t("landing.heroDesc")}</p>

          <div className="hero-cta-row hero-anim-5">
            <a href="#journey" className="btn hero-btn-primary">
              {t("landing.exploreVrishabha")} <ArrowRight size={16} />
            </a>
            <Link to={isAuthenticated ? "/dashboard" : "/login"} className="btn hero-btn-secondary">
              <Activity size={16} /> {t("landing.exploreDashboard")}
            </Link>
          </div>
        </div>

        {/* Continuous Flowing Translucent Lavender Silk Waves */}
        <svg className="hero-wave hero-wave-back" viewBox="0 0 1440 120" preserveAspectRatio="none" height="106" aria-hidden="true">
          <defs>
            <linearGradient id="river-wave-back-fill" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(169, 139, 255, 0.42)" />
              <stop offset="50%" stopColor="rgba(255, 255, 255, 0.24)" />
              <stop offset="100%" stopColor="rgba(182, 92, 255, 0.46)" />
            </linearGradient>
          </defs>
          <path d="M0,54 C260,8 560,96 890,46 C1130,10 1320,76 1440,42 L1440,120 L0,120 Z" fill="url(#river-wave-back-fill)" />
          <path d="M0,54 C260,8 560,96 890,46 C1130,10 1320,76 1440,42" fill="none" stroke="rgba(255, 255, 255, 0.62)" strokeWidth="1.8" />
        </svg>

        <svg className="hero-wave hero-wave-front" viewBox="0 0 1440 96" preserveAspectRatio="none" height="84" aria-hidden="true">
          <defs>
            <linearGradient id="river-wave-stroke" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#D9BFFF" />
              <stop offset="50%" stopColor="#FFFFFF" />
              <stop offset="100%" stopColor="#B65CFF" />
            </linearGradient>
          </defs>
          <path d="M0,50 C320,88 640,12 980,52 C1180,74 1340,44 1440,30 L1440,96 L0,96 Z" fill="#100B24" />
          <path d="M0,48 C320,86 640,10 980,50 C1180,72 1340,42 1440,28" fill="none" stroke="url(#river-wave-stroke)" strokeOpacity="0.92" strokeWidth="2.4" />
        </svg>
      </section>

      {/* River's Journey 4-Stage Timeline */}
      <section id="journey" className="section">
        <div className="container">
          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-end", gap: 12 }}>
            <div>
              <h2>{t("landing.journeyTitle")}</h2>
              <p style={{ color: "var(--muted)", margin: "6px 0 0", maxWidth: 640 }}>{t("landing.journeySub")}</p>
            </div>
            <span style={{ fontSize: "0.75rem", color: "var(--muted-dim)" }}>{t("landing.artworkNotice")}</span>
          </div>

          <div className="journey-track">
            {stages.map((st) => (
              <article key={st.title} className="glass-card journey-node">
                <img src={st.img} alt={st.title} className="journey-thumb" />
                <h3 style={{ fontSize: "1.02rem", color: "var(--aqua)" }}>{st.title}</h3>
                <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--muted)" }}>{st.desc}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Core Features */}
      <section id="features" className="section" style={{ paddingTop: 20 }}>
        <div className="container">
          <h2>{t("landing.featuresTitle")}</h2>
          <p style={{ color: "var(--muted)", margin: "6px 0 26px", maxWidth: 680 }}>{t("landing.featuresSub")}</p>

          <div className="features-grid">
            {Array.isArray(features) &&
              features.map((feat, idx) => {
                const Icon = FEATURE_ICONS[idx % FEATURE_ICONS.length];
                return (
                  <article key={feat.title} className="glass-card feature-card">
                    <div className="icon-box"><Icon size={20} /></div>
                    <h3 style={{ fontSize: "1.02rem", marginBottom: 6 }}>{feat.title}</h3>
                    <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--muted)" }}>{feat.desc}</p>
                  </article>
                );
              })}
          </div>
        </div>
      </section>

      {/* About / Final CTA */}
      <section id="about" className="section" style={{ paddingTop: 20 }}>
        <div className="container">
          <div className="glass-card" style={{ padding: "42px 28px", textAlign: "center" }}>
            <h2 style={{ fontSize: "clamp(1.5rem, 2.8vw, 2.15rem)", maxWidth: 740, margin: "0 auto 14px" }}>
              {t("landing.aboutTitle")}
            </h2>
            <p style={{ color: "var(--muted)", maxWidth: 640, margin: "0 auto 24px" }}>{t("landing.aboutDesc")}</p>
            <Link to={isAuthenticated ? "/dashboard" : "/login"} className="btn btn-aqua">
              {t("landing.accessDashboard")} <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer id="contact" className="footer">
        <div className="container" style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 22 }}>
          <div style={{ maxWidth: 420 }}>
            <BrandLogo />
            <p style={{ marginTop: 10 }}>{t("landing.footerCopy")}</p>
          </div>
          <div>
            <div style={{ fontWeight: 700, color: "var(--soft-white)", marginBottom: 6 }}>{t("landing.contactTitle")}</div>
            <div>{t("landing.contactText")}</div>
            <div style={{ display: "flex", gap: 16, marginTop: 12 }}>
              <a href="#home">{t("nav.home")}</a>
              <a href="#features">{t("nav.features")}</a>
              <Link to="/login">{t("nav.signIn")}</Link>
              <Link to="/register">{t("nav.signUp")}</Link>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
