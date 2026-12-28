import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Menu, X, MapPin, Shield, Globe, LogOut } from "lucide-react";
import { setAppLanguage } from "../i18n";
import { api } from "../api/client";
import HelpChatbot from "./HelpChatbot";

export function PublicLayout({ children, citizen, chatPrefillCode = "", chatOpen = false, onChatClose = null }) {
  const { t, i18n } = useTranslation();
  const [menuOpen, setMenuOpen] = useState(false);
  const loc = useLocation();

  const toggleLang = () => {
    const next = i18n.language === "hi" ? "en" : "hi";
    setAppLanguage(next);
  };

  const links = [
    { to: "/report", label: t("nav.report") },
    { to: "/track", label: t("nav.track") },
    { to: "/issues", label: t("nav.issues") },
    { to: "/about", label: t("nav.about") },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#EEF1F4] text-[#1B2632]">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#1859C9] text-white">
              <MapPin className="h-4.5 w-4.5" />
            </span>
            <span className="font-display text-lg font-extrabold tracking-tight text-[#1B2632]">
              {t("appName")}
            </span>
            <span className="hidden sm:inline-flex rounded bg-[#FFC21A] px-2 py-0.5 text-[11px] font-bold text-[#1B2632]">
              {t("prototypeBadge")}
            </span>
          </Link>

          <nav className="hidden md:flex items-center gap-5 text-sm font-medium">
            {links.map((l) => (
              <Link
                key={l.to}
                to={l.to}
                className={`hover:text-[#1859C9] ${loc.pathname === l.to ? "text-[#1859C9] font-semibold" : "text-slate-700"}`}
              >
                {l.label}
              </Link>
            ))}
            {citizen ? (
              <Link to="/me" className="text-[#1859C9] font-semibold">{t("nav.myDashboard")}</Link>
            ) : (
              <Link to="/signin" className="text-slate-700 hover:text-[#1859C9]">{t("nav.signIn")}</Link>
            )}
            <Link to="/login" className="text-slate-500 hover:text-[#1B2632]">{t("nav.staffLogin")}</Link>
            <button
              type="button"
              onClick={toggleLang}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-100 cursor-pointer"
            >
              <Globe className="h-3.5 w-3.5" />
              {i18n.language === "hi" ? "English" : "हिंदी"}
            </button>
          </nav>

          <div className="flex md:hidden items-center gap-2">
            <button
              type="button"
              onClick={toggleLang}
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold"
            >
              {i18n.language === "hi" ? "EN" : "हि"}
            </button>
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              className="rounded-lg p-1.5 hover:bg-slate-100"
              aria-label="Menu"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {menuOpen && (
          <div className="md:hidden border-t border-slate-200 bg-white px-4 py-3 flex flex-col gap-2.5 text-sm font-medium">
            {links.map((l) => (
              <Link key={l.to} to={l.to} onClick={() => setMenuOpen(false)} className="py-1 text-[#1B2632]">
                {l.label}
              </Link>
            ))}
            <Link to={citizen ? "/me" : "/signin"} onClick={() => setMenuOpen(false)} className="py-1 text-[#1859C9] font-semibold">
              {citizen ? t("nav.myDashboard") : t("nav.signIn")}
            </Link>
            <Link to="/login" onClick={() => setMenuOpen(false)} className="py-1 text-slate-600">
              {t("nav.staffLogin")}
            </Link>
          </div>
        )}
      </header>

      <main className="flex-1">{children}</main>

      <footer className="mt-10 border-t border-slate-300 bg-[#1B2632] text-slate-200">
        <div className="mx-auto max-w-7xl px-4 py-4 text-xs leading-relaxed flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <p>{t("footerDisclaimer")}</p>
          <p className="text-slate-400">OpenFreeMap · OpenMapTiles · OpenStreetMap</p>
        </div>
      </footer>

      <HelpChatbot prefillCode={chatPrefillCode} externalOpen={chatOpen} onExternalClose={onChatClose} />
    </div>
  );
}

export function StaffLayout({ children, staff, title }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const loc = useLocation();
  const isAdmin = staff?.role === "admin";

  async function logout() {
    await api.post("/api/auth/logout");
    navigate("/login");
  }

  const navItems = [
    { to: "/officer", label: t("nav.controlRoom") },
    ...(isAdmin
      ? [
          { to: "/admin", label: t("nav.admin") },
          { to: "/admin/demo", label: t("nav.demoTools") },
          { to: "/admin/lab", label: t("nav.agentLab") },
          { to: "/admin/policies", label: t("nav.policies") },
          { to: "/admin/staff", label: t("nav.staff") },
          { to: "/admin/audit", label: t("nav.audit") },
        ]
      : []),
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#1B2632] text-slate-100">
      <header className="sticky top-0 z-30 border-b border-[#344659] bg-[#16202A]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-3">
          <div className="flex items-center gap-3">
            <Link to="/officer" className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FFC21A] text-[#1B2632]">
                <Shield className="h-4.5 w-4.5" />
              </span>
              <span className="font-display text-base font-extrabold">{t("appName")}</span>
            </Link>
            <span className="rounded bg-[#243241] border border-[#344659] px-2 py-0.5 text-[11px] font-medium text-[#FFC21A]">
              {staff?.role} · {staff?.username}
            </span>
          </div>

          <nav className="flex flex-wrap items-center gap-3 text-xs sm:text-sm font-medium">
            {navItems.map((n) => (
              <Link
                key={n.to}
                to={n.to}
                className={`rounded px-2 py-1 ${
                  loc.pathname === n.to ? "bg-[#1859C9] text-white" : "text-slate-300 hover:text-white hover:bg-white/5"
                }`}
              >
                {n.label}
              </Link>
            ))}
            <button
              type="button"
              onClick={() => setAppLanguage(i18n.language === "hi" ? "en" : "hi")}
              className="rounded border border-[#344659] px-2 py-1 text-xs text-slate-200 cursor-pointer"
            >
              {i18n.language === "hi" ? "EN" : "हि"}
            </button>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1 rounded border border-[#344659] px-2.5 py-1 text-xs text-slate-200 hover:bg-red-900/40 cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" /> {t("nav.logout")}
            </button>
          </nav>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-7xl px-4 py-6">
        {title && <h1 className="font-display text-2xl font-bold mb-4 text-white">{title}</h1>}
        {children}
      </main>

      <footer className="border-t border-[#344659] bg-[#16202A] text-slate-400">
        <div className="mx-auto max-w-7xl px-4 py-3 text-xs flex flex-col sm:flex-row sm:justify-between gap-2">
          <p>{t("footerDisclaimer")}</p>
          <p>Sample data · Control room</p>
        </div>
      </footer>
    </div>
  );
}
