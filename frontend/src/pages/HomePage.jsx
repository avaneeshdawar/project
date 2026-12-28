import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { MapPin, Search, Cpu, CheckCircle2, ArrowRight } from "lucide-react";
import { api } from "../api/client";
import CityMap from "../components/CityMap";

export default function HomePage() {
  const { t } = useTranslation();
  const [stats, setStats] = useState({ open_count: 0, fixed_count: 0 });
  const [issues, setIssues] = useState([]);
  const [center, setCenter] = useState([77.209, 28.6139]);

  useEffect(() => {
    api.get("/api/config").then((c) => {
      if (c.city) setCenter([c.city.lng, c.city.lat]);
    }).catch(() => {});
    api.get("/api/public/stats").then(setStats).catch(() => {});
    api.get("/api/public/issues?status=open").then((r) => setIssues(r.issues || [])).catch(() => {});
  }, []);

  return (
    <div>
      {/* Hero map with floating panel */}
      <section className="relative mx-auto max-w-7xl px-4 pt-4">
        <div className="relative">
          <CityMap
            issues={issues}
            center={center}
            zoom={11.1}
            heightClass="h-[480px] sm:h-[560px]"
            showLegend
          />

          <div className="mt-4 lg:mt-0 lg:absolute lg:left-6 lg:top-6 lg:w-[370px] rounded-2xl border border-slate-200 bg-white/95 p-6 shadow-xl backdrop-blur">
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold leading-tight text-[#1B2632]">
              {t("home.tagline")}
            </h1>

            <div className="mt-5 grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-[#EEF1F4] p-3">
                <p className="font-display text-3xl font-extrabold text-[#1859C9]">{stats.open_count}</p>
                <p className="text-xs font-medium text-slate-600">{t("home.openCount")}</p>
              </div>
              <div className="rounded-xl bg-emerald-50 p-3 border border-emerald-200">
                <p className="font-display text-3xl font-extrabold text-[#1E8A5A]">{stats.fixed_count}</p>
                <p className="text-xs font-medium text-emerald-800">{t("home.fixedCount")}</p>
              </div>
            </div>

            <div className="mt-5 flex flex-col gap-2.5">
              <Link
                to="/report"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#1859C9] px-4 py-3 text-sm font-semibold text-white hover:bg-[#1348A6]"
              >
                <MapPin className="h-4 w-4" /> {t("home.reportBtn")}
              </Link>
              <Link
                to="/track"
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-[#1B2632] hover:bg-slate-50"
              >
                <Search className="h-4 w-4" /> {t("home.trackBtn")}
              </Link>
            </div>
            <p className="mt-3 text-[11px] text-slate-500">{t("home.sampleNote")}</p>
          </div>
        </div>
      </section>

      {/* Three-step visual */}
      <section className="mx-auto max-w-7xl px-4 py-12">
        <h2 className="font-display text-2xl font-bold text-[#1B2632] mb-6">{t("home.stepsTitle")}</h2>
        <div className="grid gap-6 md:grid-cols-3">
          {[
            { icon: MapPin, title: t("home.step1Title"), desc: t("home.step1Desc"), accent: "bg-[#1859C9]" },
            { icon: Cpu, title: t("home.step2Title"), desc: t("home.step2Desc"), accent: "bg-[#FFC21A] text-[#1B2632]" },
            { icon: CheckCircle2, title: t("home.step3Title"), desc: t("home.step3Desc"), accent: "bg-[#1E8A5A]" },
          ].map((s) => (
            <div key={s.title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className={`mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl text-white ${s.accent}`}>
                <s.icon className="h-5 w-5" />
              </div>
              <h3 className="font-display text-lg font-bold text-[#1B2632]">{s.title}</h3>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>

        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/issues" className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#1859C9] hover:underline">
            {t("nav.issues")} <ArrowRight className="h-4 w-4" />
          </Link>
          <Link to="/about" className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:underline">
            {t("nav.about")} <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
