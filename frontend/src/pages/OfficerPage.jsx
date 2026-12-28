import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Flame, AlertTriangle, RefreshCw, ArrowRight } from "lucide-react";
import { api } from "../api/client";
import CityMap from "../components/CityMap";
import { PriorityBadge, StatusBadge } from "../components/Badges";

export default function OfficerPage() {
  const [tab, setTab] = useState("all");
  const [department, setDepartment] = useState("");
  const [priority, setPriority] = useState("");
  const [showHotspots, setShowHotspots] = useState(false);
  const [data, setData] = useState({ metrics: {}, cases: [] });
  const [flyTo, setFlyTo] = useState(null);
  const [msg, setMsg] = useState("");

  async function load() {
    const p = new URLSearchParams({ tab });
    if (department) p.set("department", department);
    if (priority) p.set("priority", priority);
    const res = await api.get(`/api/officer/cases?${p.toString()}`);
    setData(res);
  }

  useEffect(() => {
    load().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, department, priority]);

  async function overdueCheck() {
    const r = await api.post("/api/officer/run-overdue-check");
    setMsg(`Overdue check done: checked ${r.checked}, escalated ${r.escalated}.`);
    load();
  }

  const m = data.metrics || {};

  return (
    <div className="space-y-5">
      {/* Metrics strip */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {[
          { label: "Total cases", val: m.total ?? 0, color: "text-white" },
          { label: "Open", val: m.open ?? 0, color: "text-blue-300" },
          { label: "Needs review", val: m.needs_review ?? 0, color: "text-[#FFC21A]" },
          { label: "Overdue", val: m.overdue ?? 0, color: "text-[#E8710A]" },
          { label: "Critical open", val: m.critical ?? 0, color: "text-[#D7373F]" },
        ].map((x) => (
          <div key={x.label} className="rounded-xl border border-[#344659] bg-[#243241] p-3.5">
            <p className={`font-display text-2xl font-extrabold ${x.color}`}>{x.val}</p>
            <p className="text-xs text-slate-300">{x.label}</p>
          </div>
        ))}
      </div>

      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#344659] bg-[#243241] p-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "all", label: "All" },
            { id: "needs_review", label: "Needs review" },
            { id: "overdue", label: "Overdue" },
          ].map((tb) => (
            <button
              key={tb.id}
              onClick={() => setTab(tb.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer ${
                tab === tb.id ? "bg-[#1859C9] text-white" : "bg-[#1B2632] text-slate-300"
              }`}
            >
              {tb.label}
            </button>
          ))}
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded-lg border border-[#344659] bg-[#1B2632] px-2.5 py-1.5 text-xs text-white">
            <option value="">All priorities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
          <select value={department} onChange={(e) => setDepartment(e.target.value)} className="rounded-lg border border-[#344659] bg-[#1B2632] px-2.5 py-1.5 text-xs text-white">
            <option value="">All departments</option>
            <option value="Roads & Pavements (Sample)">Roads &amp; Pavements (Sample)</option>
            <option value="Sanitation & Waste (Sample)">Sanitation &amp; Waste (Sample)</option>
            <option value="Street Lighting & Electrical (Sample)">Street Lighting &amp; Electrical (Sample)</option>
            <option value="Stormwater & Drainage (Sample)">Stormwater &amp; Drainage (Sample)</option>
            <option value="Water Supply (Sample)">Water Supply (Sample)</option>
            <option value="Civic Review Desk (Sample)">Civic Review Desk (Sample)</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-1.5 text-xs text-slate-200 cursor-pointer">
            <input type="checkbox" checked={showHotspots} onChange={(e) => setShowHotspots(e.target.checked)} />
            <Flame className="h-3.5 w-3.5 text-[#E8710A]" /> Show hotspots
          </label>
          <button
            onClick={overdueCheck}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#FFC21A] px-3 py-1.5 text-xs font-bold text-[#1B2632] cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Run overdue check
          </button>
        </div>
      </div>

      {msg && <p className="text-xs font-semibold text-emerald-300">{msg}</p>}

      {/* Map + Priority Queue side by side */}
      <div className="grid gap-5 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <CityMap
            dark
            issues={data.cases}
            showHeatmap={showHotspots}
            showLegend
            flyTo={flyTo}
            heightClass="h-[460px] lg:h-[600px]"
            onSelectIssue={(i) => setFlyTo({ lat: i.lat, lng: i.lng, zoom: 15 })}
          />
        </div>
        <div className="lg:col-span-2 max-h-[600px] overflow-y-auto space-y-2.5 pr-1">
          {data.cases.length === 0 ? (
            <div className="rounded-xl border border-[#344659] bg-[#243241] p-6 text-center text-sm text-slate-300">No matching cases.</div>
          ) : (
            data.cases.map((c) => (
              <div
                key={c.id}
                onClick={() => c.lat != null && setFlyTo({ lat: c.lat, lng: c.lng, zoom: 15 })}
                className="rounded-xl border border-[#344659] bg-[#243241] p-3.5 hover:border-[#FFC21A] cursor-pointer space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-[11px] text-slate-400">{c.tracking_code}</span>
                    <p className="text-sm font-bold text-white capitalize flex items-center gap-1.5">
                      {c.is_hazard && <AlertTriangle className="h-3.5 w-3.5 text-[#D7373F]" />}
                      {c.category.replace("_", " ")}
                    </p>
                  </div>
                  <PriorityBadge priority={c.priority} />
                </div>
                <p className="text-xs text-slate-300 line-clamp-2">{c.english_summary || c.description_clean}</p>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <StatusBadge status={c.status} dark />
                  <Link
                    to={`/officer/cases/${c.id}`}
                    onClick={(e) => e.stopPropagation()}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#1859C9] px-2.5 py-1 text-xs font-semibold text-white hover:bg-[#1348A6]"
                  >
                    Open case <ArrowRight className="h-3 w-3" />
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
