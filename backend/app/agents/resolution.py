"""Resolution agent: proof-of-fix visual comparison (advice only) and overdue/reopen escalation."""
from __future__ import annotations

import time
from typing import Any

from sqlalchemy.orm import Session

from app.clock import ensure_utc, now_utc
from app.config import UNCONFIRMED_CLOSE_WAIT_HOURS
from app.llm import generate_structured
from app.models import Case, Event
from app.rag import retrieve_policy_sections
from app.schemas import ProofComparisonOutput


def compare_proof_photos(
    db: Session,
    *,
    category: str,
    english_summary: str,
    before_bytes: bytes | None,
    before_mime: str | None,
    after_bytes: bytes,
    after_mime: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compare before/after photos (or after photo with description).

    Uses Section 6A chain: gemini-3.8-flash -> gemini-3.5-flash-lite -> human advice.
    Its verdict is ADVICE ONLY — never auto-closes a case.
    """
    t0 = time.perf_counter()
    if before_bytes and before_mime:
        prompt = (
            "You are reviewing proof of repair for a municipal civic complaint.\n"
            f"Category: {category}\nSummary: {english_summary}\n"
            "First image is BEFORE repair. Second image is AFTER repair.\n"
            "Judge honestly: (1) Do both photos appear to show the same place? "
            "(2) Does the reported problem appear fixed/gone? "
            "Your verdict is advice only for humans."
        )
        images = [(before_bytes, before_mime), (after_bytes, after_mime)]
    else:
        prompt = (
            "You are reviewing an AFTER-repair photo for a municipal civic complaint that had no BEFORE photo.\n"
            f"Category: {category}\nSummary: {english_summary}\n"
            "Judge honestly whether the image plausibly shows the area free of the reported issue. "
            "Set same_place=true only if consistent with the description. Advice only."
        )
        images = [(after_bytes, after_mime)]

    out, model_used, used_fallback = generate_structured(
        prompt, ProofComparisonOutput, db=db, images=images, prefer_strong=True, timeout_s=24.0
    )

    if out is None:
        verdict = {
            "same_place": None,
            "problem_gone": None,
            "confidence": 0.0,
            "advice": "AI photo comparison unavailable right now. Please inspect the before/after photos manually.",
            "model": "human_review_required",
            "fallback": True,
        }
        tool_name = "rules:manual_photo_review"
        reason = "Vision models unavailable; deferred proof check to citizen/officer."
    else:
        verdict = {
            "same_place": bool(out.same_place),
            "problem_gone": bool(out.problem_gone),
            "confidence": round(float(out.confidence), 3),
            "advice": out.advice[:400],
            "model": model_used,
            "fallback": used_fallback,
        }
        tool_name = model_used
        reason = f"Advice only: same_place={out.same_place}, problem_gone={out.problem_gone}."

    trace = {
        "actor": "resolution",
        "action": "compare_proof_photos",
        "tool": tool_name,
        "result": str(verdict["advice"])[:160],
        "reason": reason,
        "cited_section": "ESC-1.3",
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "fallback_flag": bool(verdict["fallback"]),
    }
    return verdict, trace


def can_close_unconfirmed(case: Case, db: Session) -> tuple[bool, float]:
    """Return (allowed, hours_elapsed) for unconfirmed closure after 3 days of no reply."""
    if case.status != "Awaiting confirmation" or case.awaiting_confirmation_since is None:
        return False, 0.0
    since = ensure_utc(case.awaiting_confirmation_since)
    elapsed_h = (now_utc(db) - since).total_seconds() / 3600.0
    return elapsed_h >= UNCONFIRMED_CLOSE_WAIT_HOURS, round(elapsed_h, 1)


def escalate_case(db: Session, case: Case, reason: str, actor: str = "resolution") -> Event:
    """Increase escalation level by 1, set status Escalated (unless already Reopened), log event."""
    t0 = time.perf_counter()
    secs, fallback = retrieve_policy_sections(db, "overdue reopened escalation level", top_k=2, source_files=["escalation.md"])
    cited_id = secs[0]["section_id"] if secs else "ESC-1.1"
    if "reopen" in reason.lower():
        for s in secs:
            if s["section_id"] == "ESC-1.2":
                cited_id = "ESC-1.2"
                break

    case.escalation_level = min(5, int(case.escalation_level or 0) + 1)
    if case.status != "Reopened":
        case.status = "Escalated"
    case.updated_at = now_utc(db)

    ev = Event(
        case_id=case.id,
        actor=actor,
        action="escalate",
        tool="rules:escalation",
        result=f"level={case.escalation_level}, status={case.status}",
        reason=reason,
        cited_section=cited_id,
        duration_ms=int((time.perf_counter() - t0) * 1000),
        fallback_flag=fallback,
        created_at=now_utc(db),
    )
    db.add(ev)
    return ev


def run_overdue_check(db: Session, actor: str = "overdue_check") -> dict[str, Any]:
    """Scan open cases whose target_date has passed on clock.now_utc(db) and escalate them."""
    now = now_utc(db)
    open_cases = (
        db.query(Case)
        .filter(
            Case.status.notin_(["Closed", "Awaiting confirmation", "Escalated"]),
            Case.parent_case_id.is_(None),
            Case.target_date.is_not(None),
        )
        .all()
    )
    escalated_codes: list[str] = []
    for c in open_cases:
        td = ensure_utc(c.target_date)
        if td is not None and td < now:
            hours_over = round((now - td).total_seconds() / 3600.0, 1)
            escalate_case(
                db,
                c,
                reason=f"Target date passed by {hours_over} hours without reaching Awaiting confirmation or Closed.",
                actor=actor,
            )
            escalated_codes.append(c.tracking_code)
    if escalated_codes:
        db.commit()
    return {"checked": len(open_cases), "escalated": len(escalated_codes), "codes": escalated_codes, "checked_at": now.isoformat()}
