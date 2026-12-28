import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en.json";
import hi from "./locales/hi.json";

const saved = typeof window !== "undefined" ? localStorage.getItem("civicdesk_lang") : null;
const initialLang = saved === "hi" ? "hi" : "en";

i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    hi: { translation: hi },
  },
  lng: initialLang,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export function setAppLanguage(lang) {
  const safe = lang === "hi" ? "hi" : "en";
  i18n.changeLanguage(safe);
  localStorage.setItem("civicdesk_lang", safe);
  document.documentElement.lang = safe;
  document.documentElement.dir = "ltr";
}

if (typeof document !== "undefined") {
  document.documentElement.lang = initialLang;
  document.documentElement.dir = "ltr";
}

export default i18n;
