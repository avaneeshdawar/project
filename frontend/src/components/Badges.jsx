import React from "react";
import { useTranslation } from "react-i18next";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Droplets,
  HelpCircle,
  LightbulbOff,
  Trash2,
  Waves,
  Construction,
  Ban,
} from "lucide-react";

export const PRIORITY_STYLES = {
  Critical: "bg-[#D7373F] text-white border-[#B92830]",
  High: "bg-[#E8710A] text-white border-[#C45D06]",
  Medium: "bg-[#FFC21A] text-[#1B2632] border-[#D9A40D]",
  Low: "bg-[#64748B] text-white border-[#4D5B6E]",
};

export const PRIORITY_HEX = {
  Critical: "#D7373F",
  High: "#E8710A",
  Medium: "#FFC21A",
  Low: "#64748B",
};

export function PriorityBadge({ priority }) {
  const { t } = useTranslation();
  const cls = PRIORITY_STYLES[priority] || PRIORITY_STYLES.Medium;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      {priority === "Critical" && <AlertTriangle className="h-3 w-3" aria-hidden="true" />}
      {t(`priority.${priority}`, priority)}
    </span>
  );
}

export function StatusBadge({ status, dark = false }) {
  const { t } = useTranslation();
  const isClosed = status === "Closed";
  const isEsc = status === "Escalated" || status === "Reopened";
  const isReview = status === "Needs review" || status === "Waiting for your answer";
  let cls = dark
    ? "bg-slate-700 text-slate-100 border-slate-600"
    : "bg-slate-100 text-[#1B2632] border-slate-300";
  if (isClosed) cls = "bg-[#1E8A5A] text-white border-[#176E47]";
  else if (isEsc) cls = "bg-[#D7373F]/15 text-[#B92830] border-[#D7373F]/40";
  else if (isReview) cls = "bg-[#FFC21A]/25 text-[#1B2632] border-[#D9A40D]/60";
  if (isEsc && dark) cls = "bg-[#D7373F]/25 text-red-200 border-[#D7373F]/50";
  if (isReview && dark) cls = "bg-[#FFC21A]/20 text-amber-200 border-[#FFC21A]/50";
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      {isClosed ? <CheckCircle2 className="h-3 w-3" /> : isEsc ? <AlertTriangle className="h-3 w-3" /> : <Clock className="h-3 w-3" />}
      {t(`status.${status}`, status)}
    </span>
  );
}

export function CategoryIcon({ category, className = "h-4 w-4" }) {
  switch (category) {
    case "pothole":
    case "road_damage":
      return <Construction className={className} aria-hidden="true" />;
    case "garbage":
      return <Trash2 className={className} aria-hidden="true" />;
    case "illegal_dumping":
      return <Ban className={className} aria-hidden="true" />;
    case "streetlight":
      return <LightbulbOff className={className} aria-hidden="true" />;
    case "drainage":
      return <Waves className={className} aria-hidden="true" />;
    case "water_supply":
      return <Droplets className={className} aria-hidden="true" />;
    default:
      return <HelpCircle className={className} aria-hidden="true" />;
  }
}

export function formatLocalDate(iso, lang = "en") {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso.slice(0, 16);
  }
}
