import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { AlertTriangle, CheckCircle2, MessageCircle, Globe, Clock, FileText } from "lucide-react";
import { api } from "../api/client";
import RoadTimeline from "../components/RoadTimeline";
import CityMap from "../components/CityMap";
import BeforeAfterSlider from "../components/BeforeAfterSlider";
import { PriorityBadge, StatusBadge, formatLocalDate } from "../components/Badges";

export default function CaseStatusPage({ onAskAbout }) {
  const { code } = useParams();
  const { t, i18n } = useTranslation();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [answer, setAnswer] = useState("");
  const [reopenNote, setReopenNote] = useState("");
  const [translatedReason, setTranslatedReason] = useState(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    setError("");
    try {
      const res = await api.get(`/api/cases/${code}`);
      setData(res);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code]);

  async function submitAnswer(e) {
    e.preventDefault();
    if (!answer.trim()) return;
    setBusy(true);
    try {
      await api.post(`/api/cases/${code}/answer`, { answer: answer.trim() });
      setAnswer("");
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm(fixed) {
    setBusy(true);
    try {
      const updated = await api.post(`/api/cases/${code}/confirm`, { fixed, note: fixed ? null : reopenNote });
      setData(updated);
      setReopenNote("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleTranslate() {
    try {
      const res = await api.post(`/api/cases/${code}/translate-reason?lang=hi`);
      setTranslatedReason(res);
    } catch {}
  }

  if (error && !data) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12">
        <div className="rounded-2xl border border-red-200 bg-white p-6 text-center">
          <p className="font-semibold text-red-700">{t("track.notFound")}</p>
          <Link to="/track" className="mt-4 inline-block text-sm font-semibold text-[#1859C9] hover:underline">
            {t("nav.track")}
          </Link>
        </div>
      </div>
    );
  }

  if (!data) return <div className="mx-auto max-w-4xl px-4 py-12 text-sm text-slate-600">{t("common.loading")}</div>;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-mono font-semibold text-slate-500">{data.tracking_code}</p>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#1B2632]">
            {t(`category.${data.category}`, data.category)}
          </h1>
          <div className="mt-2 flex flex-wrap gap-2 items-center">
            <StatusBadge status={data.status} />
            <PriorityBadge priority={data.priority} />
            {data.is_overdue && (
              <span className="rounded-full bg-[#FFC21A] px-2.5 py-0.5 text-xs font-bold text-[#1B2632]">
                {t("common.overdue")}
              </span>
            )}
            {data.closed_unconfirmed && (
              <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
                {t("case.unconfirmedBadge")}
              </span>
            )}
          </div>
        </div>
        <button
          type="button"
          onClick={() => onAskAbout?.(data.tracking_code)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#1859C9] bg-white px-3 py-2 text-xs font-semibold text-[#1859C9] hover:bg-blue-50 cursor-pointer"
        >
          <MessageCircle className="h-4 w-4" /> {t("case.askAboutBtn")}
        </button>
      </div>

      {/* Warnings */}
      {data.is_hazard && (
        <div className="rounded-xl bg-[#D7373F] p-4 text-sm font-semibold text-white flex items-start gap-2">
          <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{t("emergencyBanner")}</span>
        </div>
      )}
      {data.merged && (
        <div className="rounded-xl border border-blue-300 bg-blue-50 p-3 text-xs text-blue-900">
          {t("case.mergedNotice")}: <strong>{data.merged.parent_tracking_code}</strong> ({data.merged.report_count} {t("common.reports")})
        </div>
      )}
      {data.is_stale && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-900 flex items-center gap-2">
          <Clock className="h-4 w-4 shrink-0" />
          <span>{t("case.staleWarning", { date: formatLocalDate(data.updated_at, i18n.language) })}</span>
        </div>
      )}
      {data.stale_policy_warning && (
        <div className="rounded-xl border border-amber-400 bg-amber-50 p-3 text-xs font-medium text-amber-900 flex items-center gap-2">
          <FileText className="h-4 w-4 shrink-0" />
          <span>{t("case.outdatedRuleWarning")}</span>
        </div>
      )}
      {data.fallback_used && (
        <div className="rounded-xl border border-slate-300 bg-white p-3 text-xs text-slate-700">
          {t("case.fallbackWarning")}
        </div>
      )}

      {/* Signature Road Timeline */}
      <RoadTimeline status={data.status} />

      {/* Follow-up question */}
      {data.pending_question && (
        <form onSubmit={submitAnswer} className="rounded-2xl border border-[#D9A40D] bg-amber-50 p-5 space-y-3">
          <h2 className="font-display text-base font-bold text-[#1B2632]">{t("case.questionTitle")}</h2>
          <p className="text-sm text-[#1B2632]">{data.pending_question}</p>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              required
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            />
            <button disabled={busy} type="submit" className="rounded-lg bg-[#1859C9] px-4 py-2 text-sm font-semibold text-white cursor-pointer">
              {t("report.sendAnswer")}
            </button>
          </div>
        </form>
      )}

      {/* Proof of Fix slider & confirmation buttons */}
      {data.proof_photo_url && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4 shadow-sm">
          <h2 className="font-display text-lg font-bold text-[#1B2632]">{t("case.proofTitle")}</h2>
          <BeforeAfterSlider
            beforeUrl={data.photo_url}
            afterUrl={data.proof_photo_url}
            beforeLabel={t("case.beforeLabel")}
            afterLabel={t("case.afterLabel")}
          />
          {data.proof_ai_verdict && (
            <div className="rounded-xl bg-[#EEF1F4] p-3 text-xs text-[#1B2632]">
              <p className="font-semibold">{t("case.aiAdviceLabel")}</p>
              <p className="mt-1">{data.proof_ai_verdict.advice}</p>
            </div>
          )}
          {data.status === "Awaiting confirmation" && (
            <div className="space-y-3 pt-2 border-t border-slate-200">
              <input
                type="text"
                maxLength={300}
                value={reopenNote}
                onChange={(e) => setReopenNote(e.target.value)}
                placeholder={t("case.reopenNotePlaceholder")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex flex-wrap gap-3">
                <button
                  disabled={busy}
                  onClick={() => handleConfirm(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#1E8A5A] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#176E47] cursor-pointer"
                >
                  <CheckCircle2 className="h-4 w-4" /> {t("case.confirmYes")}
                </button>
                <button
                  disabled={busy}
                  onClick={() => handleConfirm(false)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#D7373F] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#B92830] cursor-pointer"
                >
                  <AlertTriangle className="h-4 w-4" /> {t("case.confirmNo")}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Details + small map */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-sm">
          <div className="flex justify-between gap-2 border-b border-slate-100 pb-2">
            <span className="text-slate-500">{t("case.department")}</span>
            <span className="font-semibold text-right">{data.department}</span>
          </div>
          <div className="flex justify-between gap-2 border-b border-slate-100 pb-2">
            <span className="text-slate-500">{t("case.targetDate")}</span>
            <span className="font-semibold">{formatLocalDate(data.target_date, i18n.language)}</span>
          </div>
          <div className="flex justify-between gap-2 border-b border-slate-100 pb-2">
            <span className="text-slate-500">{t("case.lastUpdated")}</span>
            <span className="font-semibold">{formatLocalDate(data.updated_at, i18n.language)}</span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-slate-500">{t("case.reportCount")}</span>
            <span className="font-semibold">{data.report_count}</span>
          </div>
          {data.close_reason && (
            <div className="rounded-lg bg-slate-100 p-2.5 text-xs text-slate-700">{data.close_reason}</div>
          )}
        </div>

        <CityMap
          issues={data.lat != null ? [{ id: 1, lat: data.lat, lng: data.lng, priority: data.priority, status: data.status, is_overdue: data.is_overdue, category: data.category }] : []}
          center={data.lat != null ? [data.lng, data.lat] : [77.209, 28.6139]}
          zoom={14.5}
          heightClass="h-[240px]"
        />
      </div>

      {/* Why this decision? */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold text-[#1B2632]">{t("case.whyDecision")}</h2>
          {i18n.language === "hi" && (
            <button
              type="button"
              onClick={handleTranslate}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 cursor-pointer"
            >
              <Globe className="h-3.5 w-3.5" /> {t("case.translateReason")}
            </button>
          )}
        </div>
        <p className="text-sm text-slate-700">
          {translatedReason ? translatedReason.text : data.decision_reason || data.english_summary}
        </p>
        {translatedReason && !translatedReason.translated && (
          <p className="text-xs text-amber-700">{t("case.translatedFallback")}</p>
        )}

        {data.cited_sections?.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-slate-500">{t("case.citedRule")}</p>
            {data.cited_sections.map((s) => (
              <div key={s.section_id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                <span className="font-mono font-bold text-[#1859C9]">{s.section_id}</span> · <span className="font-semibold">{s.title}</span>
                <span className="ml-2 text-slate-500">(reviewed {s.last_reviewed})</span>
                {s.is_outdated && <span className="ml-2 rounded bg-amber-200 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">Outdated</span>}
              </div>
            ))}
          </div>
        )}

        {data.events?.length > 0 && (
          <div className="space-y-1.5 pt-2 border-t border-slate-200">
            {data.events.map((ev) => (
              <div key={ev.id} className="flex flex-col sm:flex-row sm:justify-between gap-1 text-xs text-slate-600 py-1 border-b border-slate-100 last:border-0">
                <span><strong className="text-[#1B2632]">{ev.actor}</strong> · {ev.action} — {ev.reason}</span>
                <span className="text-slate-400 shrink-0">{ev.tool}{ev.fallback_flag ? " (fallback)" : ""}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
