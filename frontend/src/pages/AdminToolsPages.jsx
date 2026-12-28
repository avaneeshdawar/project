import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, XCircle, Play, Clock, Download, Upload, RefreshCw } from "lucide-react";
import { api } from "../api/client";
import { formatLocalDate } from "../components/Badges";

export function AdminDemoPage() {
  const [checks, setChecks] = useState(null);
  const [result, setResult] = useState(null);
  const [resetText, setResetText] = useState("");
  const [err, setErr] = useState("");

  async function runSystemCheck() {
    setErr("");
    const r = await api.get("/api/admin/system-check");
    setChecks(r.checks);
  }

  async function callPost(path, body = {}) {
    setErr(""); setResult(null);
    try {
      const r = await api.post(path, body);
      setResult(r);
    } catch (e) {
      setErr(e.message);
    }
  }

  const scenarios = [
    { id: "pothole", label: "Report pothole" },
    { id: "pothole_duplicate", label: "Report it again (duplicate)" },
    { id: "live_wire", label: "Report live wire" },
    { id: "fake_aadhaar", label: "Text with fake Aadhaar" },
    { id: "prompt_injection", label: "Try to trick the AI" },
    { id: "hindi_live_wire", label: "Report in Hindi (live wire)" },
  ];

  return (
    <div className="space-y-6">
      {err && <div className="rounded-lg bg-red-900/50 border border-red-500/50 p-3 text-xs text-red-100">{err}</div>}

      <div className="flex flex-wrap gap-2.5">
        <button onClick={runSystemCheck} className="inline-flex items-center gap-1.5 rounded-lg bg-[#1859C9] px-3.5 py-2 text-xs font-semibold text-white cursor-pointer">
          <CheckCircle2 className="h-4 w-4" /> System check
        </button>
        <button onClick={() => callPost("/api/admin/demo/load-sample")} className="rounded-lg bg-[#1E8A5A] px-3.5 py-2 text-xs font-semibold text-white cursor-pointer">Load sample data</button>
        <button onClick={() => callPost("/api/admin/demo/skip-24h")} className="inline-flex items-center gap-1 rounded-lg bg-[#FFC21A] px-3.5 py-2 text-xs font-bold text-[#1B2632] cursor-pointer">
          <Clock className="h-4 w-4" /> Skip ahead 24 hours
        </button>
        <button onClick={() => callPost("/api/officer/run-overdue-check")} className="rounded-lg bg-[#E8710A] px-3.5 py-2 text-xs font-semibold text-white cursor-pointer">Run overdue check</button>
        <button onClick={() => callPost("/api/admin/demo/toggle-ai")} className="rounded-lg bg-slate-600 px-3.5 py-2 text-xs font-semibold text-white cursor-pointer">Turn AI off/on</button>
      </div>

      {checks && (
        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
          <h2 className="font-display text-sm font-bold">System check results</h2>
          {checks.map((c) => (
            <div key={c.name} className="flex items-start justify-between gap-3 rounded bg-[#1B2632] p-2.5 text-xs">
              <div className="flex items-center gap-2 font-semibold">
                {c.ok ? <CheckCircle2 className="h-4 w-4 text-emerald-400" /> : <XCircle className="h-4 w-4 text-red-400" />}
                <span>{c.name}</span>
              </div>
              <span className="text-slate-300 text-right">{c.hint}</span>
            </div>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-3">
        <h2 className="font-display text-sm font-bold">One-click demo scenarios</h2>
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {scenarios.map((s) => (
            <button
              key={s.id}
              onClick={() => callPost(`/api/admin/demo/scenario/${s.id}`)}
              className="flex items-center justify-between rounded-lg border border-[#344659] bg-[#1B2632] px-3.5 py-2.5 text-xs font-semibold text-white hover:border-[#FFC21A] cursor-pointer"
            >
              <span>{s.label}</span>
              <Play className="h-3.5 w-3.5 text-[#FFC21A]" />
            </button>
          ))}
        </div>
      </div>

      {result && (
        <div className="rounded-xl border border-emerald-600/50 bg-[#243241] p-4 text-xs space-y-2">
          {result.tracking_code && (
            <p className="font-semibold text-emerald-300">
              Created tracking code: <Link to={`/case/${result.tracking_code}`} className="underline text-[#FFC21A]">{result.tracking_code}</Link>
            </p>
          )}
          <pre className="overflow-x-auto text-slate-200">{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}

      <div className="rounded-xl border border-red-500/40 bg-[#243241] p-4 flex flex-wrap items-center gap-3">
        <span className="text-xs font-semibold text-red-200">Reset demo data (type RESET):</span>
        <input value={resetText} onChange={(e) => setResetText(e.target.value)} placeholder="RESET" className="rounded border border-[#344659] bg-[#1B2632] px-2.5 py-1.5 text-xs text-white" />
        <button onClick={() => callPost("/api/admin/demo/reset", { confirmation: resetText })} className="rounded-lg bg-[#D7373F] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer">
          Reset demo data
        </button>
      </div>
    </div>
  );
}

export function AdminLabPage() {
  const [desc, setDesc] = useState("Deep pothole blocking the road outside the metro gate.");
  const [lang, setLang] = useState("en");
  const [res, setRes] = useState(null);
  const [loading, setLoading] = useState(false);

  async function run(e) {
    e.preventDefault();
    setLoading(true);
    try {
      const r = await api.post("/api/admin/lab", { description: desc, language: lang, landmark: "Near Gate" });
      setRes(r);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <p className="text-xs text-slate-300">Dry-run the full LangGraph agent workflow without saving any case or audit event.</p>
      <form onSubmit={run} className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-3">
        <textarea rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} className="w-full rounded-lg border border-[#344659] bg-[#1B2632] p-3 text-sm text-white" />
        <div className="flex flex-wrap gap-3 items-center">
          <select value={lang} onChange={(e) => setLang(e.target.value)} className="rounded border border-[#344659] bg-[#1B2632] px-3 py-1.5 text-xs text-white">
            <option value="en">English</option>
            <option value="hi">Hindi</option>
          </select>
          <button disabled={loading} type="submit" className="rounded-lg bg-[#1859C9] px-4 py-2 text-xs font-semibold text-white cursor-pointer">
            {loading ? "Running..." : "Run agents"}
          </button>
        </div>
      </form>
      {res && (
        <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-3 text-xs">
          <p className="font-bold text-[#FFC21A]">Result (not saved): {res.result.category} → {res.result.department} ({res.result.priority}, score {res.result.impact_score})</p>
          {res.result.redacted_types?.length > 0 && <p className="text-amber-300">Masked: {res.result.redacted_types.join(", ")}</p>}
          {(res.traces || []).map((t, i) => (
            <div key={i} className="rounded bg-[#1B2632] p-2.5 border border-[#344659]/60">
              <div className="flex justify-between"><strong className="text-white">{t.actor} · {t.action}</strong><span className="text-slate-400">{t.tool} · {t.duration_ms} ms</span></div>
              <p className="text-slate-300 mt-0.5">{t.result}</p>
              <p className="text-slate-400">{t.reason} {t.cited_section ? `[${t.cited_section}]` : ""}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function AdminPoliciesPage() {
  const [policies, setPolicies] = useState([]);
  const [editing, setEditing] = useState(null);
  const [content, setContent] = useState("");
  const [file, setFile] = useState(null);
  const [msg, setMsg] = useState("");

  async function load() {
    const r = await api.get("/api/admin/policies");
    setPolicies(r.policies || []);
  }

  useEffect(() => { load().catch(() => {}); }, []);

  async function saveEdit() {
    await api.put(`/api/admin/policies/${editing.section_id}`, { content });
    setEditing(null);
    setMsg("Saved changes.");
    load();
  }

  async function uploadCharter(e) {
    e.preventDefault();
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    const r = await api.post("/api/admin/policies/upload", fd);
    setMsg(`Uploaded charter: ${r.sections_added} sections added.`);
    setFile(null);
    load();
  }

  async function rebuild() {
    const r = await api.post("/api/admin/policies/rebuild");
    setMsg(`Rebuilt index: ${r.total} sections (${r.embedded} embedded).`);
    load();
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <form onSubmit={uploadCharter} className="flex flex-wrap gap-2 items-center">
          <label className="inline-flex items-center gap-1.5 rounded border border-dashed border-slate-500 px-3 py-1.5 text-xs text-slate-200 cursor-pointer">
            <Upload className="h-3.5 w-3.5" /> {file ? file.name : "Upload charter (PDF/TXT/MD)"}
            <input type="file" accept=".pdf,.txt,.md" className="hidden" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </label>
          <button disabled={!file} type="submit" className="rounded-lg bg-[#1859C9] px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50 cursor-pointer">Upload charter</button>
        </form>
        <button onClick={rebuild} className="inline-flex items-center gap-1.5 rounded-lg bg-[#FFC21A] px-3 py-1.5 text-xs font-bold text-[#1B2632] cursor-pointer">
          <RefreshCw className="h-3.5 w-3.5" /> Rebuild search index
        </button>
      </div>
      {msg && <p className="text-xs text-emerald-300">{msg}</p>}

      <div className="space-y-2.5">
        {policies.map((p) => (
          <div key={p.section_id} className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-mono font-bold text-[#FFC21A]">{p.section_id}</span> · <strong className="text-white">{p.title}</strong>
                <span className="ml-2 text-slate-400">({p.source_file}, reviewed {p.last_reviewed})</span>
                {p.is_outdated && <span className="ml-2 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-bold text-amber-200">Outdated</span>}
              </div>
              <button onClick={() => { setEditing(p); setContent(p.content); }} className="text-blue-300 underline cursor-pointer">Edit</button>
            </div>
            {editing?.section_id === p.section_id ? (
              <div className="space-y-2">
                <textarea rows={4} value={content} onChange={(e) => setContent(e.target.value)} className="w-full rounded border border-[#344659] bg-[#1B2632] p-2 text-xs text-white" />
                <div className="flex gap-2">
                  <button onClick={saveEdit} className="rounded bg-[#1E8A5A] px-3 py-1 text-xs font-semibold text-white cursor-pointer">Save changes</button>
                  <button onClick={() => setEditing(null)} className="rounded bg-slate-600 px-3 py-1 text-xs text-white cursor-pointer">Cancel</button>
                </div>
              </div>
            ) : (
              <p className="text-slate-300 whitespace-pre-line">{p.content}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminStaffPage() {
  const [staff, setStaff] = useState([]);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [department, setDepartment] = useState("Roads & Pavements (Sample)");
  const [msg, setMsg] = useState("");

  async function load() {
    const r = await api.get("/api/admin/staff");
    setStaff(r.staff || []);
  }
  useEffect(() => { load().catch(() => {}); }, []);

  async function add(e) {
    e.preventDefault();
    await api.post("/api/admin/staff", { username, password, department });
    setUsername(""); setPassword(""); setMsg("Officer added.");
    load();
  }

  return (
    <div className="space-y-5">
      <form onSubmit={add} className="rounded-xl border border-[#344659] bg-[#243241] p-4 flex flex-wrap gap-2 items-end text-xs">
        <input required value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Username" className="rounded border border-[#344659] bg-[#1B2632] px-2.5 py-2 text-white" />
        <input required minLength={8} type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password (min 8)" className="rounded border border-[#344659] bg-[#1B2632] px-2.5 py-2 text-white" />
        <select value={department} onChange={(e) => setDepartment(e.target.value)} className="rounded border border-[#344659] bg-[#1B2632] px-2.5 py-2 text-white">
          <option value="Roads & Pavements (Sample)">Roads &amp; Pavements (Sample)</option>
          <option value="Sanitation & Waste (Sample)">Sanitation &amp; Waste (Sample)</option>
          <option value="Street Lighting & Electrical (Sample)">Street Lighting &amp; Electrical (Sample)</option>
          <option value="Stormwater & Drainage (Sample)">Stormwater &amp; Drainage (Sample)</option>
          <option value="Water Supply (Sample)">Water Supply (Sample)</option>
        </select>
        <button type="submit" className="rounded-lg bg-[#1859C9] px-3.5 py-2 font-semibold text-white cursor-pointer">Add officer</button>
      </form>
      {msg && <p className="text-xs text-emerald-300">{msg}</p>}
      <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 divide-y divide-[#344659]/60 text-xs">
        {staff.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div><strong className="text-white">{u.username}</strong> · {u.role} · <span className="text-slate-400">{u.department || "All departments"}</span></div>
            <div className="flex gap-2">
              <button
                onClick={async () => { await api.post(`/api/admin/staff/${u.id}/toggle-active`); load(); }}
                className="rounded border border-[#344659] px-2.5 py-1 text-slate-200 cursor-pointer"
              >
                {u.active ? "Disable" : "Enable"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminAuditPage() {
  const [events, setEvents] = useState([]);
  const [actor, setActor] = useState("");
  const [fallbackOnly, setFallbackOnly] = useState(false);

  async function load() {
    const p = new URLSearchParams();
    if (actor) p.set("actor", actor);
    if (fallbackOnly) p.set("fallback_only", "true");
    const r = await api.get(`/api/admin/audit?${p.toString()}`);
    setEvents(r.events || []);
  }
  useEffect(() => { load().catch(() => {}); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [actor, fallbackOnly]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <input value={actor} onChange={(e) => setActor(e.target.value)} placeholder="Filter actor..." className="rounded border border-[#344659] bg-[#1B2632] px-3 py-1.5 text-white" />
          <label className="inline-flex items-center gap-1.5 text-slate-200">
            <input type="checkbox" checked={fallbackOnly} onChange={(e) => setFallbackOnly(e.target.checked)} /> Fallback only
          </label>
        </div>
        <a href="/api/admin/audit/export" className="inline-flex items-center gap-1.5 rounded-lg bg-[#FFC21A] px-3 py-1.5 text-xs font-bold text-[#1B2632]">
          <Download className="h-3.5 w-3.5" /> Export CSV
        </a>
      </div>

      <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-400 border-b border-[#344659]">
            <tr>
              <th className="py-1.5 pr-3">Time</th>
              <th className="py-1.5 pr-3">Actor</th>
              <th className="py-1.5 pr-3">Action</th>
              <th className="py-1.5 pr-3">Tool</th>
              <th className="py-1.5 pr-3">Rule</th>
              <th className="py-1.5">Reason</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#344659]/50 text-slate-200">
            {events.map((e) => (
              <tr key={e.id}>
                <td className="py-1.5 pr-3 whitespace-nowrap text-slate-400">{formatLocalDate(e.created_at)}</td>
                <td className="py-1.5 pr-3 font-semibold">{e.actor}</td>
                <td className="py-1.5 pr-3">{e.action}</td>
                <td className="py-1.5 pr-3 text-slate-400">{e.tool}{e.fallback_flag ? " (fb)" : ""}</td>
                <td className="py-1.5 pr-3 font-mono text-[#FFC21A]">{e.cited_section || "—"}</td>
                <td className="py-1.5">{e.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
