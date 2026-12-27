import React from "react";
import { useTranslation } from "react-i18next";
import { Globe } from "lucide-react";
import { SUPPORTED_LANGS } from "../i18n";
import { dashboardApi, getStoredToken } from "../services/api";

export default function LanguageSwitcher({ compact = false, onLanguageChange = null }) {
  const { i18n, t } = useTranslation();

  async function handleChange(code) {
    await i18n.changeLanguage(code);
    if (getStoredToken()) {
      dashboardApi.updateSettings({ language: code }).catch(() => {});
    }
    if (onLanguageChange) onLanguageChange(code);
  }

  if (compact) {
    return (
      <div className="lang-pills" role="group" aria-label={t("common.language")}>
        {SUPPORTED_LANGS.map((l) => (
          <button
            key={l.code}
            type="button"
            className={`lang-pill-btn ${i18n.language === l.code ? "active" : ""}`}
            onClick={() => handleChange(l.code)}
          >
            {l.short}
          </button>
        ))}
      </div>
    );
  }

  return (
    <div style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
      <Globe size={15} color="var(--teal)" />
      <select
        className="input-control"
        aria-label={t("common.language")}
        style={{ width: "auto", padding: "6px 10px", fontSize: "0.82rem" }}
        value={i18n.language}
        onChange={(e) => handleChange(e.target.value)}
      >
        {SUPPORTED_LANGS.map((l) => (
          <option key={l.code} value={l.code}>
            {l.label}
          </option>
        ))}
      </select>
    </div>
  );
}
