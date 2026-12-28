import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { api } from "../api/client";
import CityMap from "../components/CityMap";
import { formatLocalDate } from "../components/Badges";

const COLORS = ["#1859C9", "#E8710A", "#FFC21A", "#1E8A5A", "#D7373F", "#64748B", "#38BDF8", "#A78BFA"];

export default function AdminDashboardPage() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get("/api/admin/dashboard").then(setData).catch((e) => setErr(e.message));
  }, []);

  if (err) return <p className="text-sm text-red-300">{err}</p>;
  if (!data) return <p className="text-sm text-slate-300">Loading dashboard...</p>;

  const t = data.totals;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300">
        <span>As of: <strong className="text-white">{formatLocalDate(data.as_of)}</strong> (clock offset +{data.clock_offset_hours}h)</span>
        <span className={`rounded px-2.5 py-0.5 font-semibold ${data.ai_enabled ? "bg-emerald-900/60 text-emerald-200" : "bg-amber-900/60 text-amber-200"}`}>
          AI {data.ai_enabled ? "ON" : "OFF (fallback rules)"}
        </span>
      </div>

      {/* KPI strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {[
          { label: "Total cases", val: t.total },
          { label: "Open", val: t.open },
          { label: "Overdue", val: t.overdue },
          { label: "Avg triage (ms)", val: t.avg_triage_ms },
          { label: "Failed-fix rate", val: `${t.failed_fix_rate}%` },
          { label: "Fallback events", val: t.fallback_count },
        ].map((k) => (
          <div key={k.label} className="rounded-xl border border-[#344659] bg-[#243241] p-3.5">
            <p className="font-display text-2xl font-extrabold text-white">{k.val}</p>
            <p className="text-xs text-slate-300">{k.label}</p>
          </div>
        ))}
      </div>

      {/* Heatmap + Categories */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold text-white">Hotspot heatmap (Delhi sample)</h2>
          <CityMap dark showHeatmap issues={data.heatmap.map((h, idx) => ({ id: idx, lat: h.lat, lng: h.lng, priority: h.priority, report_count: h.weight, status: "Assigned" }))} heightClass="h-[300px]" />
        </div>

        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold text-white">Cases by category</h2>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_category}>
                <XAxis dataKey="name" tick={{ fill: "#CBD5E1", fontSize: 10 }} angle={-15} textAnchor="end" height={50} />
                <YAxis allowDecimals={false} tick={{ fill: "#CBD5E1", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#1B2632", border: "1px solid #344659", color: "#fff" }} />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {data.by_category.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Status + Overdue by Dept */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold text-white">Cases by status</h2>
          <div className="h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_status}>
                <XAxis dataKey="name" tick={{ fill: "#CBD5E1", fontSize: 10 }} angle={-15} textAnchor="end" height={55} />
                <YAxis allowDecimals={false} tick={{ fill: "#CBD5E1", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#1B2632", border: "1px solid #344659", color: "#fff" }} />
                <Bar dataKey="value" fill="#FFC21A" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold text-white">Overdue by department</h2>
          <div className="h-[250px]">
            {data.overdue_by_department.length === 0 ? (
              <p className="text-xs text-slate-400 pt-10 text-center">No overdue cases right now.</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.overdue_by_department}>
                  <XAxis dataKey="name" tick={{ fill: "#CBD5E1", fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "#CBD5E1", fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: "#1B2632", border: "1px solid #344659", color: "#fff" }} />
                  <Bar dataKey="value" fill="#D7373F" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Model calls + Eval results */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold text-white">Model calls counter</h2>
          {Object.keys(data.model_calls || {}).length === 0 ? (
            <p className="text-xs text-slate-400">No model calls recorded yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {Object.entries(data.model_calls).map(([model, stats]) => (
                <div key={model} className="flex justify-between rounded bg-[#1B2632] px-3 py-2">
                  <span className="font-mono text-[#FFC21A]">{model}</span>
                  <span>{stats.calls} calls · {stats.errors} errors</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold text-white">Evaluation results (20 labelled cases)</h2>
          {!data.eval_results ? (
            <p className="text-xs text-slate-400">Run <code className="text-[#FFC21A]">npm run eval</code> to populate real evaluation numbers.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {["fallback", "ai"].map((k) => {
                const r = data.eval_results[k];
                if (!r) return null;
                return (
                  <div key={k} className="rounded bg-[#1B2632] p-3 space-y-1">
                    <p className="font-bold uppercase text-[#FFC21A]">{k}</p>
                    <p>Category: <strong>{r.category_accuracy}%</strong> · Department: <strong>{r.department_accuracy}%</strong> · Hazard: <strong>{r.hazard_accuracy}%</strong> · Avg: <strong>{r.avg_ms} ms</strong></p>
                    {r.by_language && <p className="text-slate-400">EN: {r.by_language.en}% · HI: {r.by_language.hi}%</p>}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Recent activity */}
      <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
        <h2 className="font-display text-sm font-bold text-white">Recent agent &amp; staff activity</h2>
        <div className="space-y-1.5 text-xs">
          {(data.recent_activity || []).slice(0, 10).map((e) => (
            <div key={e.id} className="flex flex-wrap justify-between gap-2 border-b border-[#344659]/60 py-1.5 last:border-0">
              <span><strong className="text-white">{e.actor}</strong> · {e.action} — <span className="text-slate-300">{e.reason}</span></span>
              <span className="text-slate-400">{formatLocalDate(e.created_at)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
