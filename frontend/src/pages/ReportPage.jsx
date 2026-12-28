import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  Crosshair,
  Upload,
  CheckCircle2,
  Copy,
  AlertTriangle,
  ArrowRight,
  ThumbsUp,
  ShieldAlert,
} from "lucide-react";
import { api } from "../api/client";
import CityMap from "../components/CityMap";
import { PriorityBadge, StatusBadge } from "../components/Badges";

export default function ReportPage({ citizen }) {
  const { t, i18n } = useTranslation();
  const [areas, setAreas] = useState([]);
  const [areaSlug, setAreaSlug] = useState("connaught-place");
  const [landmark, setLandmark] = useState("");
  const [description, setDescription] = useState("");
  const [photo, setPhoto] = useState(null);
  const [picked, setPicked] = useState(null);
  const [similar, setSimilar] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null);
  const [liveCase, setLiveCase] = useState(null);
  const [copied, setCopied] = useState(false);
  const [answer, setAnswer] = useState("");
  const [affectedMsg, setAffectedMsg] = useState("");

  useEffect(() => {
    api.get("/api/config").then((cfg) => {
      setAreas(cfg.areas || []);
      if (cfg.areas?.length) setAreaSlug(cfg.areas[0].slug);
    }).catch(() => {});
  }, []);

  // Check for similar open issues within 200 m when pin moves
  useEffect(() => {
    if (!picked) {
      setSimilar([]);
      return;
    }
    api.get(`/api/public/nearby-similar?lat=${picked.lat}&lng=${picked.lng}`)
      .then((r) => setSimilar(r.matches || []))
      .catch(() => setSimilar([]));
  }, [picked]);

  // Poll live agent trace after submission
  useEffect(() => {
    if (!created?.tracking_code) return;
    let tries = 0;
    const id = setInterval(async () => {
      tries += 1;
      try {
        const data = await api.get(`/api/cases/${created.tracking_code}`);
        setLiveCase(data);
        if (data.status !== "Received" || tries >= 15) {
          clearInterval(id);
        }
      } catch {}
    }, 1000);
    return () => clearInterval(id);
  }, [created]);

  function useMyLocation() {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported in this browser. Pick an area instead.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => setPicked({ lat: Number(pos.coords.latitude.toFixed(5)), lng: Number(pos.coords.longitude.toFixed(5)) }),
      () => setError("Could not read location. Tap the map or pick an area below.")
    );
  }

  async function handleAffected(issueId) {
    try {
      const r = await api.post(`/api/public/issues/${issueId}/affected`);
      setAffectedMsg(r.already_counted ? "Already counted on your profile." : t("report.affectedDone"));
      setSimilar((prev) => prev.map((x) => (x.id === issueId ? { ...x, report_count: r.report_count } : x)));
    } catch (err) {
      setError(err.message);
    }
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (description.trim().length < 2) {
      setError("Please describe the problem.");
      return;
    }
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("description", description.trim());
      fd.append("language", i18n.language === "hi" ? "hi" : "en");
      fd.append("area_slug", areaSlug);
      fd.append("landmark", landmark.trim());
      if (picked) {
        fd.append("lat", String(picked.lat));
        fd.append("lng", String(picked.lng));
      }
      if (photo) fd.append("photo", photo);
      const res = await api.upload("/api/cases", fd);
      setCreated(res);
      setLiveCase(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function sendAnswer(e) {
    e.preventDefault();
    if (!answer.trim() || !created) return;
    try {
      await api.post(`/api/cases/${created.tracking_code}/answer`, { answer: answer.trim() });
      setAnswer("");
      const data = await api.get(`/api/cases/${created.tracking_code}`);
      setLiveCase(data);
    } catch (err) {
      setError(err.message);
    }
  }

  function copyTracking() {
    if (!created) return;
    navigator.clipboard?.writeText(created.tracking_code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  const areaCenter = areas.find((a) => a.slug === areaSlug);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <h1 className="font-display text-3xl font-extrabold text-[#1B2632]">{t("report.title")}</h1>
      <p className="mt-1 text-sm text-slate-600">{t("report.subtitle")}</p>

      {created ? (
        <div className="mt-6 max-w-2xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
          {liveCase?.is_hazard && (
            <div className="rounded-xl bg-[#D7373F] p-4 text-white text-sm font-semibold flex items-start gap-2">
              <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
              <span>{t("emergencyBanner")}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#EEF1F4] p-4">
            <div>
              <p className="text-xs font-medium text-slate-600">{t("report.trackingLabel")}</p>
              <p className="font-display text-2xl font-extrabold tracking-wider text-[#1859C9]">{created.tracking_code}</p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={copyTracking}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold hover:bg-slate-50 cursor-pointer"
              >
                <Copy className="h-3.5 w-3.5" /> {copied ? t("report.copied") : t("report.copyCode")}
              </button>
              <Link
                to={`/case/${created.tracking_code}`}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#1859C9] px-3 py-2 text-xs font-semibold text-white hover:bg-[#1348A6]"
              >
                {t("report.viewStatus")} <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          {created.redacted_types?.length > 0 && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 flex items-start gap-2">
              <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{t("report.redactedNotice")} <strong>{created.redacted_types.join(", ")}</strong></span>
            </div>
          )}

          {!created.ai_enabled && (
            <div className="rounded-xl border border-slate-300 bg-slate-50 p-3 text-xs text-slate-700">
              {t("report.aiOffNotice")}
            </div>
          )}

          {!citizen && (
            <p className="text-xs text-slate-600">
              <Link to="/signin" className="font-semibold text-[#1859C9] hover:underline">{t("nav.signIn")}</Link> — {t("report.signInPrompt")}
            </p>
          )}

          {/* Live agent steps */}
          <div>
            <h2 className="font-display text-base font-bold text-[#1B2632] mb-2">{t("report.progressTitle")}</h2>
            {!liveCase || liveCase.events?.length === 0 ? (
              <p className="text-sm text-slate-500">{t("common.loading")}</p>
            ) : (
              <div className="space-y-2">
                <div className="flex flex-wrap gap-2 items-center mb-2">
                  <StatusBadge status={liveCase.status} />
                  <PriorityBadge priority={liveCase.priority} />
                  <span className="text-xs text-slate-600">{liveCase.department}</span>
                </div>
                {liveCase.events.map((ev) => (
                  <div key={ev.id} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
                    <div className="flex justify-between gap-2">
                      <span className="font-semibold text-[#1B2632]">{ev.actor} · {ev.action}</span>
                      <span className="text-slate-500">{ev.duration_ms} ms {ev.fallback_flag ? "· fallback" : ""}</span>
                    </div>
                    <p className="text-slate-600 mt-0.5">{ev.reason}</p>
                    {ev.cited_section && <p className="text-[#1859C9] font-medium mt-0.5">Rule: {ev.cited_section}</p>}
                  </div>
                ))}
              </div>
            )}
          </div>

          {liveCase?.pending_question && (
            <form onSubmit={sendAnswer} className="rounded-xl border border-[#D9A40D] bg-amber-50 p-4 space-y-2">
              <p className="text-sm font-semibold text-[#1B2632]">{liveCase.pending_question}</p>
              <input
                type="text"
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
              <button type="submit" className="rounded-lg bg-[#1859C9] px-4 py-2 text-xs font-semibold text-white cursor-pointer">
                {t("report.sendAnswer")}
              </button>
            </form>
          )}
        </div>
      ) : (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          {/* Form */}
          <form onSubmit={submit} className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-4">
            {error && (
              <div className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
                {error}
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">{t("report.areaLabel")}</label>
                <select
                  value={areaSlug}
                  onChange={(e) => setAreaSlug(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {areas.map((a) => (
                    <option key={a.slug} value={a.slug}>
                      {i18n.language === "hi" && a.name_hi ? a.name_hi : a.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">{t("report.landmarkLabel")}</label>
                <input
                  type="text"
                  maxLength={200}
                  value={landmark}
                  onChange={(e) => setLandmark(e.target.value)}
                  placeholder={t("report.landmarkPlaceholder")}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("report.descLabel")}</label>
              <textarea
                rows={4}
                maxLength={2000}
                required
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder={t("report.descPlaceholder")}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <p className="mt-1 text-[11px] text-slate-500">{t("report.privacyHint")}</p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t("report.photoLabel")}</label>
              <label className="flex items-center gap-2 rounded-lg border border-dashed border-slate-400 bg-slate-50 px-3 py-3 text-xs text-slate-700 cursor-pointer hover:bg-slate-100">
                <Upload className="h-4 w-4 text-[#1859C9]" />
                <span>{photo ? photo.name : t("report.photoHint")}</span>
                <input
                  type="file"
                  accept="image/jpeg,image/png"
                  onChange={(e) => setPhoto(e.target.files?.[0] || null)}
                  className="hidden"
                />
              </label>
            </div>

            {similar.length > 0 && (
              <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 space-y-2">
                <p className="text-xs font-semibold text-[#1B2632]">{t("report.similarFound")}</p>
                {affectedMsg && <p className="text-xs font-medium text-[#1E8A5A]">{affectedMsg}</p>}
                {similar.map((s) => (
                  <div key={s.id} className="flex items-center justify-between gap-2 rounded-lg bg-white p-2 border border-amber-200 text-xs">
                    <div>
                      <span className="font-semibold">{t(`category.${s.category}`, s.category)}</span>
                      <span className="text-slate-500"> · {s.distance_m} m · {s.report_count} {t("common.reports")}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleAffected(s.id)}
                      className="inline-flex items-center gap-1 rounded bg-[#1859C9] px-2.5 py-1 font-semibold text-white cursor-pointer"
                    >
                      <ThumbsUp className="h-3 w-3" /> {t("report.affectedBtn")}
                    </button>
                  </div>
                ))}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-[#1859C9] px-4 py-3 text-sm font-semibold text-white hover:bg-[#1348A6] disabled:opacity-60 cursor-pointer"
            >
              {submitting ? t("report.sending") : t("report.sendBtn")}
            </button>
          </form>

          {/* Map picker */}
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-medium text-slate-600">{t("report.locationHint")}</p>
              <button
                type="button"
                onClick={useMyLocation}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#1B2632] hover:bg-slate-50 cursor-pointer"
              >
                <Crosshair className="h-3.5 w-3.5 text-[#1859C9]" /> {t("report.useLocation")}
              </button>
            </div>
            <CityMap
              pickMode
              pickedLocation={picked}
              onPickLocation={setPicked}
              center={areaCenter ? [areaCenter.lng, areaCenter.lat] : [77.209, 28.6139]}
              flyTo={areaCenter ? { lat: areaCenter.lat, lng: areaCenter.lng, zoom: 13.5 } : null}
              heightClass="h-[380px] sm:h-[460px]"
            />
            {picked && (
              <p className="text-xs text-slate-600 inline-flex items-center gap-1">
                <CheckCircle2 className="h-3.5 w-3.5 text-[#1E8A5A]" /> Pin set: {picked.lat}, {picked.lng}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
