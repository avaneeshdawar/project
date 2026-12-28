"""Shared API serializers enforcing strict privacy boundaries."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.clock import ensure_utc, now_utc
from app.config import STALE_UPDATE_HOURS
from app.models import Case, Citizen, Event
from app.privacy import mask_contact


def _round_coord(val: float | None) -> float | None:
    if val is None:
        return None
    return round(float(val), 3)  # ~100 m rounding for public privacy


def is_overdue(case: Case, now: datetime) -> bool:
    if case.status in ("Closed", "Awaiting confirmation"):
        return False
    td = ensure_utc(case.target_date)
    return bool(td is not None and td < now)


def is_stale(case: Case, now: datetime) -> bool:
    if case.status == "Closed":
        return False
    upd = ensure_utc(case.updated_at)
    if upd is None:
        return False
    return ((now - upd).total_seconds() / 3600.0) >= STALE_UPDATE_HOURS


def serialize_public_map_item(case: Case, db: Session) -> dict[str, Any]:
    """Public nearby issue view: ONLY rounded location, category, report count, priority, status."""
    now = now_utc(db)
    return {
        "id": case.id,
        "area_slug": case.area_slug,
        "category": case.category,
        "priority": case.priority,
        "status": case.status,
        "report_count": int(case.report_count or 1),
        "lat": _round_coord(case.lat),
        "lng": _round_coord(case.lng),
        "is_overdue": is_overdue(case, now),
        "is_hazard": bool(case.is_hazard),
        "updated_at": ensure_utc(case.updated_at).isoformat() if case.updated_at else None,
    }


def serialize_event(ev: Event) -> dict[str, Any]:
    return {
        "id": ev.id,
        "case_id": ev.case_id,
        "actor": ev.actor,
        "action": ev.action,
        "tool": ev.tool,
        "result": ev.result,
        "reason": ev.reason,
        "cited_section": ev.cited_section,
        "duration_ms": ev.duration_ms,
        "fallback_flag": bool(ev.fallback_flag),
        "created_at": ensure_utc(ev.created_at).isoformat() if ev.created_at else None,
    }


def serialize_case_for_tracker(case: Case, db: Session) -> dict[str, Any]:
    """Full status view for the holder of the exact 10-character tracking code."""
    now = now_utc(db)
    display = case
    merged_notice = None
    if case.parent_case_id:
        parent = db.get(Case, case.parent_case_id)
        if parent:
            display = parent
            merged_notice = {
                "parent_tracking_code": parent.tracking_code,
                "report_count": parent.report_count,
            }

    events = (
        db.query(Event)
        .filter(Event.case_id.in_([case.id, display.id]))
        .order_by(Event.created_at.asc())
        .all()
    )

    return {
        "tracking_code": case.tracking_code,
        "merged": merged_notice,
        "description_clean": case.description_clean,
        "redacted_types": case.redacted_types or [],
        "language": case.language,
        "english_summary": display.english_summary,
        "area_slug": display.area_slug,
        "landmark": display.landmark,
        "lat": display.lat,
        "lng": display.lng,
        "has_exact_pin": bool(display.has_exact_pin),
        "category": display.category,
        "department": display.department,
        "priority": display.priority,
        "impact_score": display.impact_score,
        "status": display.status,
        "escalation_level": display.escalation_level,
        "is_hazard": bool(display.is_hazard),
        "confidence": display.confidence,
        "target_date": ensure_utc(display.target_date).isoformat() if display.target_date else None,
        "pending_question": display.pending_question,
        "pending_question_key": display.pending_question_key,
        "photo_url": f"/api/uploads/{display.photo_filename}" if display.photo_filename else None,
        "proof_photo_url": f"/api/uploads/{display.proof_photo_filename}" if display.proof_photo_filename else None,
        "proof_ai_verdict": display.proof_ai_verdict,
        "awaiting_confirmation_since": ensure_utc(display.awaiting_confirmation_since).isoformat() if display.awaiting_confirmation_since else None,
        "closed_unconfirmed": bool(display.closed_unconfirmed),
        "close_reason": display.close_reason,
        "cited_sections": display.cited_sections or [],
        "stale_policy_warning": bool(display.stale_policy_warning),
        "fallback_used": bool(display.fallback_used),
        "decision_reason": display.decision_reason,
        "report_count": int(display.report_count or 1),
        "is_overdue": is_overdue(display, now),
        "is_stale": is_stale(display, now),
        "is_sample": bool(display.is_sample),
        "created_at": ensure_utc(case.created_at).isoformat() if case.created_at else None,
        "updated_at": ensure_utc(display.updated_at).isoformat() if display.updated_at else None,
        "events": [serialize_event(e) for e in events],
    }


def serialize_case_for_staff(case: Case, db: Session, include_events: bool = False) -> dict[str, Any]:
    """Staff control-room view (reporter shown ONLY as name + masked contact)."""
    now = now_utc(db)
    reporter_info = None
    if case.reporter_citizen_id:
        cit = db.get(Citizen, case.reporter_citizen_id)
        if cit:
            reporter_info = {
                "name": cit.name or "Citizen",
                "masked_contact": mask_contact(cit.phone or cit.email),
            }
    out = {
        "id": case.id,
        "tracking_code": case.tracking_code,
        "description_clean": case.description_clean,
        "redacted_types": case.redacted_types or [],
        "language": case.language,
        "english_summary": case.english_summary,
        "area_slug": case.area_slug,
        "landmark": case.landmark,
        "lat": case.lat,
        "lng": case.lng,
        "has_exact_pin": bool(case.has_exact_pin),
        "category": case.category,
        "department": case.department,
        "priority": case.priority,
        "impact_score": case.impact_score,
        "status": case.status,
        "escalation_level": case.escalation_level,
        "is_hazard": bool(case.is_hazard),
        "confidence": case.confidence,
        "target_date": ensure_utc(case.target_date).isoformat() if case.target_date else None,
        "photo_url": f"/api/uploads/{case.photo_filename}" if case.photo_filename else None,
        "proof_photo_url": f"/api/uploads/{case.proof_photo_filename}" if case.proof_photo_filename else None,
        "proof_ai_verdict": case.proof_ai_verdict,
        "awaiting_confirmation_since": ensure_utc(case.awaiting_confirmation_since).isoformat() if case.awaiting_confirmation_since else None,
        "closed_unconfirmed": bool(case.closed_unconfirmed),
        "close_reason": case.close_reason,
        "cited_sections": case.cited_sections or [],
        "stale_policy_warning": bool(case.stale_policy_warning),
        "fallback_used": bool(case.fallback_used),
        "decision_reason": case.decision_reason,
        "parent_case_id": case.parent_case_id,
        "duplicate_candidates": case.duplicate_candidates or [],
        "report_count": int(case.report_count or 1),
        "is_overdue": is_overdue(case, now),
        "is_stale": is_stale(case, now),
        "is_sample": bool(case.is_sample),
        "reporter": reporter_info,
        "created_at": ensure_utc(case.created_at).isoformat() if case.created_at else None,
        "updated_at": ensure_utc(case.updated_at).isoformat() if case.updated_at else None,
    }
    if include_events:
        evs = db.query(Event).filter(Event.case_id == case.id).order_by(Event.created_at.asc()).all()
        out["events"] = [serialize_event(e) for e in evs]
    return out
