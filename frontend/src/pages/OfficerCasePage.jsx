import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { ArrowLeft, Upload, AlertTriangle, CheckCircle2 } from "lucide-react";
import { api } from "../api/client";
import CityMap from "../components/CityMap";
import BeforeAfterSlider from "../components/BeforeAfterSlider";
import { PriorityBadge, StatusBadge, formatLocalDate } from "../components/Badges";

const DEPTS = [
  "Roads & Pavements (Sample)",
  "Sanitation & Waste (Sample)",
  "Street Lighting & Electrical (Sample)",
  "Stormwater & Drainage (Sample)",
  "Water Supply (Sample)",
  "Civic Review Desk (Sample)",
];

export default function OfficerCasePage() {
  const { id } = useParams();
  const [data, setData] = useState(null);
  const [dept, setDept] = useState("");
  const [prio, setPrio] = useState("");
  const [proofFile, setProofFile] = useState(null);
  const [closeReason, setCloseReason] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    const res = await api.get(`/api/officer/cases/${id}`);
    setData(res);
    setDept(res.department);
    setPrio(res.priority);
  }

  useEffect(() => {
    load().catch((e) => setErr(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  async function runAction(path, body, okMsg) {
    setErr(""); setMsg("");
    try {
      const updated = await api.post(path, body);
      setData((prev) => ({ ...prev, ...updated }));
      setMsg(okMsg);
      await load();
    } catch (e) {
      setErr(e.message);
    }
  }

  async function uploadProof(e) {
    e.preventDefault();
    if (!proofFile) return;
    setErr(""); setMsg("");
    try {
      const fd = new FormData();
      fd.append("photo", proofFile);
      await api.upload(`/api/officer/cases/${id}/proof`, fd);
      setProofFile(null);
      setMsg("Proof photo uploaded. Waiting for citizen confirmation.");
      await load();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  if (!data) return <p className="text-sm text-slate-300">{err || "Loading..."}</p>;

  return (
    <div className="space-y-6">
      <Link to="/officer" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-300 hover:underline">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to queue
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-mono text-xs text-slate-400">{data.tracking_code}</p>
          <h2 className="font-display text-2xl font-bold capitalize text-white">{data.category.replace("_", " ")}</h2>
          <div className="mt-2 flex flex-wrap gap-2">
            <StatusBadge status={data.status} dark />
            <PriorityBadge priority={data.priority} />
            <span className="rounded bg-[#243241] border border-[#344659] px-2 py-0.5 text-xs text-slate-200">
              Impact {data.impact_score} · {data.report_count} reports · Esc lvl {data.escalation_level}
            </span>
          </div>
        </div>
      </div>

      {err && <div className="rounded-lg bg-red-900/50 border border-red-500/50 p-3 text-xs text-red-100">{err}</div>}
      {msg && <div className="rounded-lg bg-emerald-900/40 border border-emerald-500/50 p-3 text-xs text-emerald-100 flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4" />{msg}</div>}
      {data.is_hazard && (
        <div className="rounded-lg bg-[#D7373F] p-3 text-xs font-semibold text-white flex items-center gap-2">
          <AlertTriangle className="h-4 w-4" /> Safety hazard flagged — human oversight required.
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Details + Actions */}
        <div className="space-y-4">
          <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2 text-xs">
            <p className="font-semibold text-slate-200">English summary</p>
            <p className="text-slate-300">{data.english_summary || "—"}</p>
            <p className="font-semibold text-slate-200 pt-2">Cleaned original ({data.language})</p>
            <p className="text-slate-300">{data.description_clean}</p>
            {data.reporter && (
              <p className="text-slate-400 pt-2">Reporter: {data.reporter.name} ({data.reporter.masked_contact})</p>
            )}
            <p className="text-slate-400">Target date: {formatLocalDate(data.target_date)} · Last updated: {formatLocalDate(data.updated_at)}</p>
          </div>

          <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-3">
            <h3 className="font-display text-sm font-bold text-white">Staff actions</h3>
            <div className="flex flex-wrap gap-2">
              <button onClick={() => runAction(`/api/officer/cases/${id}/approve`, {}, "Approved and assigned.")} className="rounded-lg bg-[#1E8A5A] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer">Approve</button>
              <button onClick={() => runAction(`/api/officer/cases/${id}/start-work`, {}, "Marked In progress.")} className="rounded-lg bg-[#1859C9] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer">Start work</button>
              <button onClick={() => runAction(`/api/officer/cases/${id}/escalate`, { reason: "Escalated from control room." }, "Escalated by 1 level.")} className="rounded-lg bg-[#E8710A] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer">Escalate</button>
            </div>

            <div className="grid gap-2 sm:grid-cols-2">
              <div className="flex gap-1.5">
                <select value={dept} onChange={(e) => setDept(e.target.value)} className="flex-1 rounded border border-[#344659] bg-[#1B2632] px-2 py-1.5 text-xs text-white">
                  {DEPTS.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
                <button onClick={() => runAction(`/api/officer/cases/${id}/department`, { department: dept }, "Department updated.")} className="rounded bg-slate-600 px-2.5 py-1.5 text-xs font-semibold text-white cursor-pointer">Change department</button>
              </div>
              <div className="flex gap-1.5">
                <select value={prio} onChange={(e) => setPrio(e.target.value)} className="flex-1 rounded border border-[#344659] bg-[#1B2632] px-2 py-1.5 text-xs text-white">
                  {["Critical", "High", "Medium", "Low"].map((p) => <option key={p} value={p}>{p}</option>)}
                </select>
                <button onClick={() => runAction(`/api/officer/cases/${id}/priority`, { priority: prio }, "Priority updated.")} className="rounded bg-slate-600 px-2.5 py-1.5 text-xs font-semibold text-white cursor-pointer">Change priority</button>
              </div>
            </div>

            {/* Proof of fix upload */}
            <form onSubmit={uploadProof} className="border-t border-[#344659] pt-3 space-y-2">
              <p className="text-xs font-semibold text-[#FFC21A]">Upload proof ("after" photo required before closure)</p>
              <div className="flex flex-wrap gap-2 items-center">
                <label className="inline-flex items-center gap-1.5 rounded border border-dashed border-slate-500 px-3 py-1.5 text-xs text-slate-200 cursor-pointer">
                  <Upload className="h-3.5 w-3.5" /> {proofFile ? proofFile.name : "Choose JPG/PNG"}
                  <input type="file" accept="image/jpeg,image/png" className="hidden" onChange={(e) => setProofFile(e.target.files?.[0] || null)} />
                </label>
                <button disabled={!proofFile} type="submit" className="rounded-lg bg-[#FFC21A] px-3 py-1.5 text-xs font-bold text-[#1B2632] disabled:opacity-50 cursor-pointer">Upload proof</button>
              </div>
            </form>

            {/* Close without confirmation (ONLY after 72h wait) */}
            {data.can_close_unconfirmed && (
              <div className="border-t border-[#344659] pt-3 space-y-2">
                <p className="text-xs text-amber-200">No reply for {data.awaiting_hours}h. You may close as unconfirmed with a written reason.</p>
                <input value={closeReason} onChange={(e) => setCloseReason(e.target.value)} placeholder="Written reason (min 8 chars)" className="w-full rounded border border-[#344659] bg-[#1B2632] px-2.5 py-1.5 text-xs text-white" />
                <button onClick={() => runAction(`/api/officer/cases/${id}/close-unconfirmed`, { reason: closeReason }, "Closed as unconfirmed.")} className="rounded-lg bg-[#D7373F] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer">
                  Close without confirmation
                </button>
              </div>
            )}
          </div>

          {/* Duplicate candidates */}
          {data.duplicate_candidates?.length > 0 && (
            <div className="rounded-xl border border-amber-500/40 bg-[#243241] p-4 space-y-2">
              <div className="flex justify-between items-center">
                <h3 className="text-xs font-bold text-[#FFC21A]">Potential duplicates (within 200 m)</h3>
                <button onClick={() => runAction(`/api/officer/cases/${id}/not-duplicate`, {}, "Marked distinct.")} className="text-[11px] text-slate-300 underline cursor-pointer">Not a duplicate</button>
              </div>
              {data.duplicate_candidates.map((cand) => (
                <div key={cand.case_id} className="flex items-center justify-between gap-2 rounded bg-[#1B2632] p-2 text-xs">
                  <span>{cand.tracking_code} · {cand.distance_m} m · sim {cand.similarity}</span>
                  <button onClick={() => runAction(`/api/officer/cases/${id}/merge`, { target_case_id: cand.case_id }, "Merged into parent.")} className="rounded bg-[#1859C9] px-2 py-1 text-[11px] font-semibold text-white cursor-pointer">Merge</button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Mini map + 200m circle + before/after slider */}
        <div className="space-y-4">
          <CityMap
            dark
            issues={[data, ...(data.nearby_reports || [])]}
            center={data.lat != null ? [data.lng, data.lat] : [77.209, 28.6139]}
            zoom={15.5}
            circleCenter={data.lat != null ? { lat: data.lat, lng: data.lng } : null}
            circleRadiusMeters={200}
            heightClass="h-[280px]"
          />
          {data.photo_url || data.proof_photo_url ? (
            <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
              <h3 className="text-xs font-bold text-white">Photos / Proof slider</h3>
              {data.proof_photo_url ? (
                <BeforeAfterSlider beforeUrl={data.photo_url} afterUrl={data.proof_photo_url} />
              ) : (
                <img src={data.photo_url} alt="Reported issue" className="w-full max-h-72 object-cover rounded-lg" />
              )}
              {data.proof_ai_verdict && (
                <p className="text-xs text-slate-300">AI advice: {data.proof_ai_verdict.advice}</p>
              )}
            </div>
          ) : null}
        </div>
      </div>

      {/* Agent trace */}
      <div className="rounded-xl border border-[#344659] bg-[#243241] p-4 space-y-2">
        <h3 className="font-display text-sm font-bold text-white">Immutable agent &amp; audit trace</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-[#344659]">
              <tr>
                <th className="py-1.5 pr-3">Actor</th>
                <th className="py-1.5 pr-3">Action</th>
                <th className="py-1.5 pr-3">Tool</th>
                <th className="py-1.5 pr-3">Rule</th>
                <th className="py-1.5 pr-3">Reason</th>
                <th className="py-1.5">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#344659]/60 text-slate-200">
              {(data.events || []).map((ev) => (
                <tr key={ev.id}>
                  <td className="py-1.5 pr-3 font-semibold">{ev.actor}</td>
                  <td className="py-1.5 pr-3">{ev.action}</td>
                  <td className="py-1.5 pr-3 text-slate-400">{ev.tool}{ev.fallback_flag ? " (fb)" : ""}</td>
                  <td className="py-1.5 pr-3 font-mono text-[#FFC21A]">{ev.cited_section || "—"}</td>
                  <td className="py-1.5 pr-3">{ev.reason}</td>
                  <td className="py-1.5 text-slate-400 whitespace-nowrap">{ev.duration_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
