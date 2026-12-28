"""Priority and SLA agent (RAG): picks priority & impact score; target hours come strictly from code."""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.clock import now_utc
from app.config import PRIORITIES, SLA_HOURS
from app.llm import generate_structured
from app.rag import retrieve_policy_sections, validate_citation
from app.schemas import PriorityOutput


def compute_target_date(priority: str, base_time: datetime | None = None, db: Session | None = None) -> datetime:
    """Target hours come strictly from the code table, never from an AI model."""
    hours = SLA_HOURS.get(priority, SLA_HOURS["Medium"])
    start = base_time or now_utc(db)
    return start + timedelta(hours=hours)


def bump_priority_for_reports(priority: str, impact_score: int, report_count: int) -> tuple[str, int]:
    """Raise impact score and priority tier when multiple citizens report the same issue."""
    new_score = min(100, impact_score + max(0, report_count - 1) * 12)
    new_prio = priority
    if report_count >= 5 and priority == "High":
        new_prio = "Critical"
    elif report_count >= 3 and priority == "Medium":
        new_prio = "High"
    elif report_count >= 2 and priority == "Low":
        new_prio = "Medium"
    return new_prio, new_score


def run_priority(
    db: Session,
    category: str,
    english_summary: str,
    cleaned_description: str,
    is_hazard: bool,
    report_count: int = 1,
) -> tuple[str, int, datetime, dict[str, Any] | None, bool, dict[str, Any]]:
    """Assign priority, impact score, and target date using RAG + fixed SLA table.

    Returns (priority, impact_score, target_date, cited_section, outdated_flag, trace).
    """
    t0 = time.perf_counter()

    query = f"priority SLA {category.replace('_', ' ')} {english_summary} {'hazard live wire open manhole' if is_hazard else ''}"
    retrieved, rag_fallback = retrieve_policy_sections(
        db, query, top_k=3, source_files=["sla_policy.md", "hazards.md"]
    )

    if is_hazard:
        cited = None
        for s in retrieved:
            if s["section_id"].startswith("HAZ-") or s["section_id"] == "SLA-1.1":
                cited = s
                break
        if cited is None and retrieved:
            cited = retrieved[0]
        score = min(100, 95 + max(0, report_count - 1) * 2)
        target = compute_target_date("Critical", db=db)
        trace = {
            "actor": "priority",
            "action": "assign_priority_sla",
            "tool": "rules:hazard_override",
            "result": f"Critical (score={score}, target_hours={SLA_HOURS['Critical']})",
            "reason": "Immediate safety hazard forces Critical priority and human review.",
            "cited_section": cited["section_id"] if cited else "SLA-1.1",
            "duration_ms": int((time.perf_counter() - t0) * 1000),
            "fallback_flag": rag_fallback,
        }
        return "Critical", score, target, cited, bool(cited and cited.get("is_outdated")), trace

    context_block = "\n\n".join(
        f"[{s['section_id']}] {s['title']} (Last reviewed: {s['last_reviewed']})\n{s['content']}"
        for s in retrieved
    )
    prompt = (
        "Assign a priority level and impact score (1-100) for this civic complaint using ONLY the policy sections below.\n"
        f"Allowed priorities ONLY: {PRIORITIES}.\n"
        "Cite ONE exact section ID from the retrieved policy sections.\n"
        "Do NOT invent target hours or promise dates.\n"
        f"Category: {category} | Report count: {report_count}\n"
        f"Summary: {english_summary}\n\n"
        f"RETRIEVED POLICY SECTIONS:\n{context_block}"
    )

    out, model_used, llm_fallback = generate_structured(prompt, PriorityOutput, db=db, timeout_s=15.0)
    used_fallback = rag_fallback or llm_fallback

    priority = None
    impact = 45
    cited = None
    reason = ""

    if out and out.priority in PRIORITIES and retrieved:
        cited = validate_citation(out.cited_section, retrieved)
        if cited is not None:
            priority = out.priority
            impact = int(out.impact_score)
            reason = out.reason[:260]
            tool_name = model_used
        else:
            used_fallback = True
            tool_name = "rules:citation_guard"
            reason = f"Model citation '{out.cited_section}' rejected; applied SLA table fallback."
    else:
        tool_name = "rules:priority"
        reason = "Assigned priority via SLA policy rules (fallback)."

    if priority is None:
        low = (english_summary + " " + cleaned_description).lower()
        if any(w in low for w in ("school", "hospital", "main road", "burst", "major", "monsoon", "waterlogging", "sewage overflow")):
            priority, impact = "High", 72
            target_id = "SLA-2.3" if "monsoon" in low or "waterlogging" in low else "SLA-1.2"
        elif category in ("pothole", "drainage", "water_supply", "streetlight"):
            priority, impact = "Medium", 52
            target_id = "SLA-2.1"
        else:
            priority, impact = "Low" if "minor" in low or "litter" in low else "Medium", 32 if "minor" in low else 48
            target_id = "SLA-2.2" if priority == "Low" else "SLA-2.1"

        for s in retrieved:
            if s["section_id"] == target_id:
                cited = s
                break
        if cited is None and retrieved:
            cited = retrieved[0]

    priority, impact = bump_priority_for_reports(priority, impact, report_count)
    target = compute_target_date(priority, db=db)

    trace = {
        "actor": "priority",
        "action": "assign_priority_sla",
        "tool": tool_name,
        "result": f"{priority} (score={impact}, target_hours={SLA_HOURS[priority]})",
        "reason": reason,
        "cited_section": cited["section_id"] if cited else None,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "fallback_flag": used_fallback,
    }
    return priority, impact, target, cited, bool(cited and cited.get("is_outdated")), trace
