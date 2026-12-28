import React from "react";
import { useTranslation } from "react-i18next";
import { CheckCircle2, AlertTriangle } from "lucide-react";

const MAIN_STEPS = [
  "Received",
  "Assigned",
  "In progress",
  "Awaiting confirmation",
  "Closed",
];

/**
 * Signature visual element: the complaint journey drawn as an asphalt road
 * with a dashed yellow lane marking and stops for each status.
 */
export default function RoadTimeline({ status }) {
  const { t } = useTranslation();

  let activeIdx = MAIN_STEPS.indexOf(status);
  let branchNote = null;
  if (status === "Waiting for your answer" || status === "Needs review") {
    activeIdx = 0;
    branchNote = status;
  } else if (status === "Reopened" || status === "Escalated") {
    activeIdx = 2;
    branchNote = status;
  } else if (activeIdx === -1) {
    activeIdx = 0;
  }

  const pct = Math.min(100, Math.max(0, (activeIdx / (MAIN_STEPS.length - 1)) * 100));

  return (
    <div className="w-full rounded-xl bg-[#1B2632] p-4 sm:p-6 text-white shadow-sm">
      <div className="relative overflow-x-auto pb-2">
        <div className="min-w-[460px]">
          {/* Asphalt road track */}
          <div className="relative h-10 rounded-full bg-[#2B3B4C] flex items-center px-4">
            {/* Dashed yellow lane marking */}
            <div className="road-dash absolute left-6 right-6 top-1/2 h-[3px] -translate-y-1/2 opacity-70" />
            {/* Progress fill */}
            <div
              className="absolute left-4 top-1/2 h-2 -translate-y-1/2 rounded-full bg-[#1E8A5A] transition-all duration-500"
              style={{ width: `calc(${pct}% - 8px)` }}
            />
            {/* Stops */}
            <div className="relative z-10 flex w-full justify-between items-center">
              {MAIN_STEPS.map((step, idx) => {
                const done = idx < activeIdx || (status === "Closed" && idx === 4);
                const current = idx === activeIdx && status !== "Closed";
                return (
                  <div key={step} className="flex flex-col items-center">
                    <div
                      className={`h-6 w-6 rounded-full flex items-center justify-center border-2 transition-colors ${
                        done
                          ? "bg-[#1E8A5A] border-white text-white"
                          : current
                          ? "bg-[#FFC21A] border-white text-[#1B2632]"
                          : "bg-[#1B2632] border-slate-500 text-slate-400"
                      }`}
                    >
                      {done ? <CheckCircle2 className="h-3.5 w-3.5" /> : <span className="h-2 w-2 rounded-full bg-current" />}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Labels */}
          <div className="mt-2.5 flex justify-between px-1 text-center">
            {MAIN_STEPS.map((step, idx) => (
              <span
                key={step}
                className={`w-24 text-[11px] sm:text-xs font-medium leading-tight ${
                  idx === activeIdx ? "text-[#FFC21A]" : idx < activeIdx ? "text-emerald-300" : "text-slate-300"
                }`}
              >
                {t(`status.${step}`, step)}
              </span>
            ))}
          </div>
        </div>
      </div>

      {branchNote && (
        <div className="mt-3 inline-flex items-center gap-2 rounded-lg bg-[#D7373F]/20 border border-[#D7373F]/50 px-3 py-1.5 text-xs font-semibold text-amber-100">
          <AlertTriangle className="h-4 w-4 text-[#FFC21A]" />
          <span>{t(`status.${branchNote}`, branchNote)}</span>
        </div>
      )}
    </div>
  );
}
