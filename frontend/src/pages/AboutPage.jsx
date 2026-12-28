import React from "react";
import { useTranslation } from "react-i18next";
import { ShieldCheck, Cpu, AlertTriangle } from "lucide-react";

export default function AboutPage() {
  const { t } = useTranslation();
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 space-y-6">
      <h1 className="font-display text-3xl font-extrabold text-[#1B2632]">{t("about.title")}</h1>

      <div className="rounded-xl bg-[#D7373F] p-4 text-sm font-semibold text-white flex items-start gap-2">
        <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
        <span>{t("emergencyBanner")}</span>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2">
        <h2 className="font-display text-xl font-bold">{t("about.problemTitle")}</h2>
        <p className="text-sm text-slate-700 leading-relaxed">{t("about.problemBody")}</p>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
        <h2 className="font-display text-xl font-bold inline-flex items-center gap-2"><Cpu className="h-5 w-5 text-[#1859C9]" /> {t("about.agentsTitle")}</h2>
        <ul className="list-disc pl-5 space-y-1.5 text-sm text-slate-700">
          <li><strong>Privacy guard:</strong> Masks Aadhaar-like numbers (including Indic digits), PAN, phones, emails, and medical terms before saving or calling AI.</li>
          <li><strong>Coordinator:</strong> Builds a validated workflow plan; mandatory steps are always enforced in code.</li>
          <li><strong>Intake agent:</strong> Classifies text/photos in English and Hindi, checks for ID documents or faces, detects hazards, and asks one follow-up if needed.</li>
          <li><strong>Duplicate detector:</strong> Compares open cases within 200 m using embeddings or word overlap. Never auto-merges without an exact map pin.</li>
          <li><strong>Routing &amp; Priority (RAG):</strong> Cites verified SAMPLE policy sections; target hours come from code tables, never from an AI model.</li>
          <li><strong>Resolution agent:</strong> Compares before/after proof photos (advice only) and escalates overdue or reopened cases.</li>
        </ul>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
        <h2 className="font-display text-xl font-bold inline-flex items-center gap-2"><ShieldCheck className="h-5 w-5 text-[#1E8A5A]" /> {t("about.privacyTitle")}</h2>
        <p className="text-sm text-slate-700">
          Public maps round coordinates to 3 decimals (~100 m) and hide descriptions, photos, and profiles. Staff see only your optional profile name and a masked contact. Uploaded images are re-encoded with Pillow to strip EXIF metadata.
        </p>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2">
        <h2 className="font-display text-xl font-bold">{t("about.limitsTitle")}</h2>
        <p className="text-sm text-slate-700">
          This is a student prototype with made-up sample data and sample departments. It does not dispatch help, does not send OTPs, and translations are machine-assisted until reviewed by a fluent speaker. Free-tier Gemini API requests may be used by Google to improve services, so use made-up test data only.
        </p>
        <p className="text-xs text-slate-500 pt-2">{t("about.credits")}</p>
      </section>
    </div>
  );
}
