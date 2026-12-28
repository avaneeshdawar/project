import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { User, MapPin, Trash2, LogOut, ThumbsUp } from "lucide-react";
import { api } from "../api/client";
import { setAppLanguage } from "../i18n";
import CityMap from "../components/CityMap";
import { StatusBadge, formatLocalDate } from "../components/Badges";

export function SignInPage({ onCitizenChange }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [step, setStep] = useState("id"); // id | profile
  const [areas, setAreas] = useState([]);
  const [demoMode, setDemoMode] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [locality, setLocality] = useState("connaught-place");
  const [language, setLanguage] = useState(i18n.language === "hi" ? "hi" : "en");
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/config").then((c) => {
      setAreas(c.areas || []);
      setDemoMode(Boolean(c.demo_mode));
      if (c.areas?.length) setLocality(c.areas[0].slug);
    }).catch(() => {});
  }, []);

  async function continueSignIn(e) {
    e.preventDefault();
    setError("");
    try {
      const r = await api.post("/api/auth/citizen/signin", { identifier: identifier.trim() });
      if (r.citizen) {
        onCitizenChange(r.citizen);
        setAppLanguage(r.citizen.language);
        navigate("/me");
      } else {
        setPhone(r.prefill?.phone || "");
        setEmail(r.prefill?.email || "");
        setStep("profile");
      }
    } catch (err) {
      setError(err.message);
    }
  }

  async function saveProfile(e) {
    e.preventDefault();
    setError("");
    try {
      const r = await api.post("/api/auth/citizen/profile", {
        name: name.trim(),
        phone: phone || null,
        email: email || null,
        locality_slug: locality,
        language,
      });
      onCitizenChange(r.citizen);
      setAppLanguage(r.citizen.language);
      navigate("/me");
    } catch (err) {
      setError(err.message);
    }
  }

  async function useDemo() {
    setError("");
    try {
      const r = await api.post("/api/auth/citizen/demo");
      onCitizenChange(r.citizen);
      setAppLanguage(r.citizen.language);
      navigate("/me");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h1 className="font-display text-2xl font-extrabold text-[#1B2632]">
          {step === "id" ? t("citizen.signInTitle") : t("citizen.firstTimeTitle")}
        </h1>
        <p className="text-xs text-slate-600">{t("citizen.signInSub")}</p>
        {error && <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">{error}</p>}

        {step === "id" ? (
          <form onSubmit={continueSignIn} className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("citizen.identifierLabel")}</label>
              <input
                type="text"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
              />
            </div>
            <button type="submit" className="w-full rounded-xl bg-[#1859C9] py-2.5 text-sm font-semibold text-white cursor-pointer">
              {t("citizen.continueBtn")}
            </button>
            {demoMode && (
              <button
                type="button"
                onClick={useDemo}
                className="w-full rounded-xl border border-slate-300 py-2 text-xs font-semibold text-[#1B2632] hover:bg-slate-50 cursor-pointer"
              >
                {t("citizen.demoProfileBtn")}
              </button>
            )}
          </form>
        ) : (
          <form onSubmit={saveProfile} className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("citizen.nameLabel")}</label>
              <input required value={name} onChange={(e) => setName(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("citizen.phoneLabel")}</label>
              <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("citizen.emailLabel")}</label>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("citizen.localityLabel")}</label>
              <select value={locality} onChange={(e) => setLocality(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
                {areas.map((a) => <option key={a.slug} value={a.slug}>{a.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("citizen.languageLabel")}</label>
              <select value={language} onChange={(e) => setLanguage(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
                <option value="en">English</option>
                <option value="hi">हिंदी (Hindi)</option>
              </select>
            </div>
            <button type="submit" className="w-full rounded-xl bg-[#1859C9] py-2.5 text-sm font-semibold text-white cursor-pointer">
              {t("citizen.saveContinue")}
            </button>
          </form>
        )}
        <p className="text-[11px] text-slate-500 border-t border-slate-100 pt-3">{t("citizen.otpNote")}</p>
      </div>
    </div>
  );
}

export function ProfilePage({ citizen, onCitizenChange }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [areas, setAreas] = useState([]);
  const [name, setName] = useState(citizen?.name || "");
  const [phone, setPhone] = useState(citizen?.phone || "");
  const [email, setEmail] = useState(citizen?.email || "");
  const [locality, setLocality] = useState(citizen?.locality_slug || "connaught-place");
  const [language, setLanguage] = useState(citizen?.language || "en");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api.get("/api/config").then((c) => setAreas(c.areas || [])).catch(() => {});
  }, []);

  if (!citizen) {
    return (
      <div className="mx-auto max-w-md px-4 py-12 text-center">
        <Link to="/signin" className="rounded-xl bg-[#1859C9] px-5 py-2.5 text-sm font-semibold text-white">{t("nav.signIn")}</Link>
      </div>
    );
  }

  async function save(e) {
    e.preventDefault();
    const r = await api.post("/api/auth/citizen/profile", { name, phone: phone || null, email: email || null, locality_slug: locality, language });
    onCitizenChange(r.citizen);
    setAppLanguage(r.citizen.language);
    setMsg("Saved!");
  }

  async function signOut() {
    await api.post("/api/auth/citizen/signout");
    onCitizenChange(null);
    navigate("/");
  }

  async function delProfile() {
    await api.del("/api/auth/citizen/profile");
    onCitizenChange(null);
    navigate("/");
  }

  return (
    <div className="mx-auto max-w-lg px-4 py-10">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h1 className="font-display text-2xl font-bold flex items-center gap-2"><User className="h-5 w-5 text-[#1859C9]" /> {t("citizen.profileTitle")}</h1>
        {msg && <p className="text-xs font-semibold text-[#1E8A5A]">{msg}</p>}
        <form onSubmit={save} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold mb-1">{t("citizen.nameLabel")}</label>
            <input required value={name} onChange={(e) => setName(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">{t("citizen.phoneLabel")}</label>
            <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">{t("citizen.emailLabel")}</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">{t("citizen.localityLabel")}</label>
            <select value={locality} onChange={(e) => setLocality(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
              {areas.map((a) => <option key={a.slug} value={a.slug}>{a.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">{t("citizen.languageLabel")}</label>
            <select value={language} onChange={(e) => setLanguage(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
              <option value="en">English</option>
              <option value="hi">हिंदी (Hindi)</option>
            </select>
          </div>
          <button type="submit" className="w-full rounded-xl bg-[#1859C9] py-2.5 text-sm font-semibold text-white cursor-pointer">{t("citizen.saveChanges")}</button>
        </form>
        <div className="flex flex-wrap justify-between gap-2 pt-3 border-t border-slate-200">
          <button onClick={signOut} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold cursor-pointer">
            <LogOut className="h-3.5 w-3.5" /> {t("citizen.signOut")}
          </button>
          <button onClick={delProfile} className="inline-flex items-center gap-1 rounded-lg border border-red-300 px-3 py-1.5 text-xs font-semibold text-red-700 cursor-pointer">
            <Trash2 className="h-3.5 w-3.5" /> {t("citizen.deleteProfile")}
          </button>
        </div>
      </div>
    </div>
  );
}

export function CitizenDashboardPage() {
  const { t, i18n } = useTranslation();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    api.get("/api/citizen/dashboard").then(setData).catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="mx-auto max-w-md px-4 py-12 text-center space-y-3">
        <p className="text-sm text-slate-700">{error}</p>
        <Link to="/signin" className="inline-block rounded-xl bg-[#1859C9] px-5 py-2.5 text-sm font-semibold text-white">{t("nav.signIn")}</Link>
      </div>
    );
  }
  if (!data) return <div className="mx-auto max-w-6xl px-4 py-12 text-sm text-slate-600">{t("common.loading")}</div>;

  const filtered = (data.history || []).filter((h) => {
    if (filter === "open") return h.status !== "Closed";
    if (filter === "fixed") return h.status === "Closed";
    return true;
  });

  async function affect(id) {
    const r = await api.post(`/api/public/issues/${id}/affected`);
    setData((prev) => ({
      ...prev,
      locality: {
        ...prev.locality,
        issues: prev.locality.issues.map((x) => (x.id === id ? { ...x, report_count: r.report_count } : x)),
      },
    }));
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-[#1B2632]">{t("citizen.dashboardTitle")}</h1>
          <p className="text-sm text-slate-600">{data.citizen.name} · {data.locality.area_slug}</p>
        </div>
        <Link to="/profile" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold">
          <MapPin className="h-3.5 w-3.5 text-[#1859C9]" /> {t("citizen.changeLocality")}
        </Link>
      </div>

      {/* Locality counts */}
      <div className="grid grid-cols-3 gap-3 sm:gap-4">
        <div className="rounded-xl bg-white border border-slate-200 p-4">
          <p className="font-display text-2xl sm:text-3xl font-extrabold text-[#1859C9]">{data.locality.open_count}</p>
          <p className="text-xs text-slate-600">{t("home.openCount")}</p>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-4">
          <p className="font-display text-2xl sm:text-3xl font-extrabold text-[#D7373F]">{data.locality.overdue_count}</p>
          <p className="text-xs text-slate-600">{t("common.overdue")}</p>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-4">
          <p className="font-display text-2xl sm:text-3xl font-extrabold text-[#1E8A5A]">{data.locality.fixed_count}</p>
          <p className="text-xs text-slate-600">{t("home.fixedCount")}</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-display text-base font-bold mb-3">{t("citizen.myLocality")}</h2>
          <CityMap issues={data.locality.issues} heightClass="h-[280px]" showLegend />
          {data.locality.issues.slice(0, 3).map((i) => (
            <div key={i.id} className="mt-2 flex items-center justify-between text-xs border-t border-slate-100 pt-2">
              <span>{t(`category.${i.category}`, i.category)} · {i.report_count} {t("common.reports")}</span>
              {i.status !== "Closed" && (
                <button onClick={() => affect(i.id)} className="inline-flex items-center gap-1 text-[#1859C9] font-semibold cursor-pointer">
                  <ThumbsUp className="h-3 w-3" /> {t("issues.affectedBtn")}
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-display text-base font-bold mb-3">Issues by category</h2>
          <div className="h-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.locality.by_category}>
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#1859C9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Complaint history */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold">{t("citizen.myHistory")}</h2>
          <div className="flex gap-2">
            {["all", "open", "fixed"].map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`rounded-lg px-3 py-1 text-xs font-semibold cursor-pointer ${
                  filter === f ? "bg-[#1859C9] text-white" : "bg-slate-100 text-slate-700"
                }`}
              >
                {t(`citizen.filter${f[0].toUpperCase()}${f.slice(1)}`)}
              </button>
            ))}
          </div>
        </div>
        {filtered.length === 0 ? (
          <p className="text-sm text-slate-500">{t("citizen.noHistory")}</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {filtered.map((h) => (
              <Link key={h.tracking_code} to={`/case/${h.tracking_code}`} className="flex flex-wrap items-center justify-between gap-2 py-3 hover:bg-slate-50 px-2 rounded-lg">
                <div>
                  <span className="font-mono text-xs font-bold text-[#1859C9]">{h.tracking_code}</span>
                  <span className="ml-2 text-sm font-semibold">{t(`category.${h.category}`, h.category)}</span>
                  {h.merged_into && <span className="ml-2 text-xs text-slate-500">(merged → {h.merged_into})</span>}
                </div>
                <div className="flex items-center gap-3 text-xs text-slate-500">
                  <StatusBadge status={h.status} />
                  <span>{formatLocalDate(h.updated_at, i18n.language)}</span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
