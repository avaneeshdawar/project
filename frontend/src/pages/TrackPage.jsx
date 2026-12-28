import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Search } from "lucide-react";

export default function TrackPage() {
  const { t } = useTranslation();
  const [code, setCode] = useState("");
  const navigate = useNavigate();

  function submit(e) {
    e.preventDefault();
    const clean = code.trim().toUpperCase();
    if (clean) navigate(`/case/${clean}`);
  }

  return (
    <div className="mx-auto max-w-xl px-4 py-14">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm">
        <h1 className="font-display text-3xl font-extrabold text-[#1B2632]">{t("track.title")}</h1>
        <p className="mt-2 text-sm text-slate-600">{t("track.subtitle")}</p>
        <form onSubmit={submit} className="mt-6 flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            maxLength={16}
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            placeholder={t("track.placeholder")}
            required
            className="flex-1 rounded-xl border border-slate-300 px-4 py-3 font-mono text-base tracking-wider uppercase"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#1859C9] px-5 py-3 text-sm font-semibold text-white hover:bg-[#1348A6] cursor-pointer"
          >
            <Search className="h-4 w-4" /> {t("track.checkBtn")}
          </button>
        </form>
      </div>
    </div>
  );
}
