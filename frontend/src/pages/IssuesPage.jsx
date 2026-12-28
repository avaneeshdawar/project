import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ThumbsUp } from "lucide-react";
import { api } from "../api/client";
import CityMap from "../components/CityMap";
import { CategoryIcon, PriorityBadge, StatusBadge } from "../components/Badges";

const CATEGORIES = ["pothole", "garbage", "streetlight", "drainage", "water_supply", "road_damage", "illegal_dumping", "other"];

export default function IssuesPage() {
  const { t } = useTranslation();
  const [issues, setIssues] = useState([]);
  const [cat, setCat] = useState("");
  const [status, setStatus] = useState("open");
  const [flyTo, setFlyTo] = useState(null);
  const [msg, setMsg] = useState("");

  async function load() {
    const params = new URLSearchParams();
    if (cat) params.set("category", cat);
    if (status) params.set("status", status);
    const r = await api.get(`/api/public/issues?${params.toString()}`);
    setIssues(r.issues || []);
  }

  useEffect(() => {
    load().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cat, status]);

  async function affect(id) {
    try {
      const r = await api.post(`/api/public/issues/${id}/affected`);
      setMsg(r.already_counted ? "Already counted on your profile." : t("report.affectedDone"));
      setIssues((prev) => prev.map((x) => (x.id === id ? { ...x, report_count: r.report_count, priority: r.priority } : x)));
    } catch (err) {
      setMsg(err.message);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-5">
      <div>
        <h1 className="font-display text-3xl font-extrabold text-[#1B2632]">{t("issues.title")}</h1>
        <p className="mt-1 text-sm text-slate-600">{t("issues.subtitle")}</p>
      </div>

      <div className="flex flex-wrap gap-3 items-center">
        <select value={cat} onChange={(e) => setCat(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">{t("issues.allCategories")}</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{t(`category.${c}`, c)}</option>)}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="open">{t("issues.openOnly")}</option>
          <option value="">{t("issues.allStatuses")}</option>
          <option value="Closed">{t("status.Closed")}</option>
          <option value="Escalated">{t("status.Escalated")}</option>
        </select>
        {msg && <span className="text-xs font-semibold text-[#1E8A5A]">{msg}</span>}
      </div>

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <CityMap issues={issues} flyTo={flyTo} showLegend heightClass="h-[440px] lg:h-[580px]" onSelectIssue={(i) => setFlyTo({ lat: i.lat, lng: i.lng, zoom: 14 })} />
        </div>
        <div className="lg:col-span-2 max-h-[580px] overflow-y-auto space-y-2.5 pr-1">
          {issues.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">{t("issues.empty")}</div>
          ) : (
            issues.map((i) => (
              <div
                key={i.id}
                onClick={() => i.lat != null && setFlyTo({ lat: i.lat, lng: i.lng, zoom: 14.5 })}
                className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm hover:border-[#1859C9] cursor-pointer space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-sm font-bold text-[#1B2632]">
                    <CategoryIcon category={i.category} className="h-4 w-4 text-[#1859C9]" />
                    {t(`category.${i.category}`, i.category)}
                  </span>
                  <PriorityBadge priority={i.priority} />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                  <StatusBadge status={i.status} />
                  <span>{i.area_slug} · {i.lat?.toFixed(3)}, {i.lng?.toFixed(3)}</span>
                </div>
                <div className="flex items-center justify-between pt-1">
                  <span className="text-xs font-medium text-slate-500">{i.report_count} {t("common.reports")}</span>
                  {i.status !== "Closed" && (
                    <button
                      type="button"
                      onClick={(e) => { e.stopPropagation(); affect(i.id); }}
                      className="inline-flex items-center gap-1 rounded-lg border border-[#1859C9]/40 px-2.5 py-1 text-xs font-semibold text-[#1859C9] hover:bg-blue-50 cursor-pointer"
                    >
                      <ThumbsUp className="h-3 w-3" /> {t("issues.affectedBtn")}
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
