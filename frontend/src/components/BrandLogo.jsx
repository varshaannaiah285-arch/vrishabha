import React from "react";
import { useTranslation } from "react-i18next";

export default function BrandLogo({ compact = false }) {
  const { t } = useTranslation();
  return (
    <div style={{ display: "inline-flex", alignItems: "center", gap: "10px" }}>
      <svg width="36" height="36" viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="vrs-grad" x1="0" y1="0" x2="40" y2="40">
            <stop offset="0%" stopColor="#18D6D0" />
            <stop offset="100%" stopColor="#168BC4" />
          </linearGradient>
        </defs>
        <rect width="40" height="40" rx="11" fill="#082F3B" stroke="url(#vrs-grad)" strokeWidth="1.6" />
        <path
          d="M20 7C20 7 12 16 12 22C12 26.4 15.6 30 20 30C24.4 30 28 26.4 28 22C28 16 20 7 20 7Z"
          stroke="#18D6D0"
          strokeWidth="2.1"
          fill="rgba(24, 214, 208, 0.14)"
        />
        <path
          d="M14 23C16.5 21 18.5 21 20 22.5C21.5 24 23.5 24 26 22"
          stroke="#EAF5F5"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </svg>
      {!compact && (
        <div>
          <div style={{ fontWeight: 800, fontSize: "1.06rem", letterSpacing: "0.06em", color: "var(--soft-white)" }}>
            VRISHABHA
          </div>
          <div style={{ fontSize: "0.64rem", color: "#18D6D0", letterSpacing: "0.08em", textTransform: "uppercase" }}>
            {t("common.subtitle")}
          </div>
        </div>
      )}
    </div>
  );
}
