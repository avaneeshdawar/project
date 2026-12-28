import React, { useState } from "react";
import { MoveHorizontal } from "lucide-react";

/**
 * Draggable before/after comparison slider for proof-of-fix photos.
 */
export default function BeforeAfterSlider({ beforeUrl, afterUrl, beforeLabel = "Before", afterLabel = "After" }) {
  const [pct, setPct] = useState(50);

  if (!beforeUrl && afterUrl) {
    return (
      <div className="overflow-hidden rounded-xl border border-slate-300/60 bg-slate-900">
        <img src={afterUrl} alt={afterLabel} className="w-full max-h-96 object-cover" />
        <div className="bg-[#1B2632] px-3 py-1.5 text-xs text-white font-semibold">{afterLabel}</div>
      </div>
    );
  }
  if (!beforeUrl || !afterUrl) return null;

  return (
    <div className="space-y-2">
      <div className="relative overflow-hidden rounded-xl border border-slate-300 bg-slate-900 select-none aspect-[16/10]">
        {/* After (underneath full width) */}
        <img src={afterUrl} alt={afterLabel} className="absolute inset-0 h-full w-full object-cover" />
        {/* Before (clipped) */}
        <div className="absolute inset-0 overflow-hidden" style={{ width: `${pct}%` }}>
          <img src={beforeUrl} alt={beforeLabel} className="h-full w-full object-cover max-w-none" style={{ width: "100%" }} />
        </div>

        {/* Labels */}
        <span className="absolute left-3 top-3 rounded bg-[#1B2632]/85 px-2 py-0.5 text-xs font-semibold text-white">
          {beforeLabel}
        </span>
        <span className="absolute right-3 top-3 rounded bg-[#1E8A5A]/90 px-2 py-0.5 text-xs font-semibold text-white">
          {afterLabel}
        </span>

        {/* Divider line + handle */}
        <div
          className="pointer-events-none absolute bottom-0 top-0 w-0.5 bg-[#FFC21A]"
          style={{ left: `${pct}%` }}
        >
          <div className="absolute left-1/2 top-1/2 flex h-9 w-9 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-[#FFC21A] text-[#1B2632] shadow-md border-2 border-[#1B2632]">
            <MoveHorizontal className="h-4 w-4" />
          </div>
        </div>

        {/* Accessible range input */}
        <input
          type="range"
          min={5}
          max={95}
          value={pct}
          onChange={(e) => setPct(Number(e.target.value))}
          aria-label="Compare before and after photo"
          className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0"
        />
      </div>
    </div>
  );
}
