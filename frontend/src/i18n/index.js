import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en.json";
import kn from "./locales/kn.json";
import hi from "./locales/hi.json";
import te from "./locales/te.json";
import ta from "./locales/ta.json";

export const LANG_STORAGE_KEY = "vrishabha_lang";

export const SUPPORTED_LANGS = [
  { code: "en", short: "EN", label: "English", locale: "en-IN" },
  { code: "kn", short: "ಕನ್ನಡ", label: "ಕನ್ನಡ", locale: "kn-IN" },
  { code: "hi", short: "हिन्दी", label: "हिन्दी", locale: "hi-IN" },
  { code: "te", short: "తెలుగు", label: "తెలుగు", locale: "te-IN" },
  { code: "ta", short: "தமிழ்", label: "தமிழ்", locale: "ta-IN" },
];

const savedLang = typeof window !== "undefined" ? localStorage.getItem(LANG_STORAGE_KEY) : "en";
const initialLang = SUPPORTED_LANGS.some((l) => l.code === savedLang) ? savedLang : "en";

i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    kn: { translation: kn },
    hi: { translation: hi },
    te: { translation: te },
    ta: { translation: ta },
  },
  lng: initialLang,
  fallbackLng: "en",
  interpolation: {
    escapeValue: false,
  },
});

if (typeof document !== "undefined") {
  document.documentElement.lang = initialLang;
}

i18n.on("languageChanged", (lng) => {
  if (typeof window !== "undefined") {
    localStorage.setItem(LANG_STORAGE_KEY, lng);
  }
  if (typeof document !== "undefined") {
    document.documentElement.lang = lng;
  }
});

export default i18n;
