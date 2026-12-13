import React from "react";
import { useTranslation } from "react-i18next";

export default function BrandLogo({ compact = false }) {
  const { t } = useTranslation();
  return (
    <div style={{ display: "inline-flex", alignItems: "center", gap: "10px" }}>
      <svg width="36" height="36" viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="vrs-grad" x1="6" y1="4" x2="34" y2="36">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="48%" stopColor="#D9BFFF" />
            <stop offset="100%" stopColor="#7C3AED" />
          </linearGradient>
        </defs>
        <path
          d="M20 4C20 4 8 16.5 8 24.5C8 31.1 13.4 36.5 20 36.5C26.6 36.5 32 31.1 32 24.5C32 16.5 20 4 20 4Z"
          fill="url(#vrs-grad)"
          stroke="#FFFFFF"
          strokeOpacity="0.65"
          strokeWidth="1.2"
        />
        <path
          d="M20 4C16 14 14 21 20 36.5C23 29 27 25 32 24.5C32 16.5 20 4 20 4Z"
          fill="#2E1065"
          fillOpacity="0.65"
        />
        <path
          d="M12.5 25C15.5 22 18.2 22.5 20 25C21.8 27.5 24.5 27.5 27.5 24.5"
          stroke="#FFFFFF"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </svg>
      {!compact && (
        <div>
          <div className="notranslate" translate="no" style={{ fontWeight: 800, fontSize: "1.06rem", letterSpacing: "0.04em", color: "var(--soft-white)" }}>
            {t("common.brand")}
          </div>
          <div style={{ fontSize: "0.64rem", color: "#D9BFFF", letterSpacing: "0.08em", textTransform: "uppercase" }}>
            {t("common.subtitle")}
          </div>
        </div>
      )}
    </div>
  );
}
