"""Public citizen API routes: report, track, nearby issues, citizen dashboard, chatbot, uploads."""
from __future__ import annotations

import math
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.duplicate import haversine_meters
from app.agents.help_assistant import run_help_chat
from app.agents.priority import bump_priority_for_reports, compute_target_date
from app.agents.resolution import escalate_case
from app.api.auth import get_current_citizen
from app.api.serializers import is_overdue, serialize_case_for_tracker, serialize_public_map_item
from app.clock import ensure_utc, now_utc
from app.config import (
    CITY_CENTER,
    DUPLICATE_RADIUS_METERS,
    MAX_DESCRIPTION_LEN,
    UPLOAD_DIR,
    settings,
)
from app.db import get_db
from app.graphs.intake_graph import run_intake_graph_for_case
from app.llm import is_ai_enabled, translate_cached
from app.models import Area, Case, Event, Follow
from app.privacy import mask_sensitive_text, sanitize_and_save_upload
from app.schemas import AnswerRequest, ChatRequest, ConfirmFixRequest
from app.security import generate_tracking_code, get_or_create_device_id

router = APIRouter(prefix="/api", tags=["public"])

# In-memory sliding-window guard for chatbot wrong tracking codes (5 wrong / 10 min)
_WRONG_CODE_ATTEMPTS: dict[str, list[float]] = defaultdict(list)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _nearest_area_slug(db: Session, lat: float | None, lng: float | None) -> str:
    areas = db.query(Area).all()
    if not areas:
        return "connaught-place"
    if lat is None or lng is None:
        return areas[0].slug
    best = min(areas, key=lambda a: haversine_meters(lat, lng, a.lat, a.lng))
    return best.slug


@router.get("/config")
def public_config(db: Session = Depends(get_db)):
    areas = db.query(Area).order_by(Area.name.asc()).all()
    return {
        "city": CITY_CENTER,
        "languages": settings.supported_languages,
        "demo_mode": settings.DEMO_MODE,
        "ai_enabled": is_ai_enabled(db),
        "now": now_utc(db).isoformat(),
        "areas": [
            {"slug": a.slug, "name": a.name, "name_hi": a.name_hi, "lat": a.lat, "lng": a.lng}
            for a in areas
        ],
    }


@router.get("/public/stats")
def public_stats(db: Session = Depends(get_db)):
    cases = db.query(Case).filter(Case.parent_case_id.is_(None)).all()
    open_count = sum(1 for c in cases if c.status != "Closed")
    fixed_count = sum(1 for c in cases if c.status == "Closed")
    return {
        "open_count": open_count,
        "fixed_count": fixed_count,
        "total_count": len(cases),
        "as_of": now_utc(db).isoformat(),
    }


@router.get("/public/issues")
def list_public_issues(
    category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    area: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Case).filter(Case.parent_case_id.is_(None))
    if category:
        q = q.filter(Case.category == category)
    if status == "open":
        q = q.filter(Case.status != "Closed")
    elif status:
        q = q.filter(Case.status == status)
    if area:
        q = q.filter(Case.area_slug == area)
    items = q.order_by(Case.updated_at.desc()).limit(250).all()
    return {"issues": [serialize_public_map_item(c, db) for c in items]}


@router.get("/public/nearby-similar")
def nearby_similar(
    lat: float = Query(...),
    lng: float = Query(...),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Suggest 'I'm affected too' for open issues within 200 m (public-safe rounded coords)."""
    open_cases = (
        db.query(Case)
        .filter(
            Case.status != "Closed",
            Case.parent_case_id.is_(None),
            Case.lat.is_not(None),
            Case.lng.is_not(None),
        )
        .all()
    )
    matches = []
    for c in open_cases:
        if category and c.category != category:
            continue
        d = haversine_meters(lat, lng, float(c.lat), float(c.lng))
        if d <= DUPLICATE_RADIUS_METERS:
            item = serialize_public_map_item(c, db)
            item["distance_m"] = round(d, 1)
            matches.append(item)
    matches.sort(key=lambda x: x["distance_m"])
    return {"matches": matches[:5]}


@router.post("/cases")
async def create_case(
    request: Request,
    background_tasks: BackgroundTasks,
    description: str = Form(...),
    language: str = Form("en"),
    area_slug: str = Form(""),
    landmark: str = Form(""),
    lat: float | None = Form(None),
    lng: float | None = Form(None),
    photo: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    desc = (description or "").strip()
    if len(desc) < 2 or len(desc) > MAX_DESCRIPTION_LEN:
        raise HTTPException(status_code=400, detail=f"Description must be between 2 and {MAX_DESCRIPTION_LEN} characters.")

    # Privacy guard BEFORE saving or logging anything
    masked = mask_sensitive_text(desc)
    clean_landmark = mask_sensitive_text(landmark[:200]).cleaned_text if landmark else ""

    photo_filename = None
    photo_hash = None
    if photo is not None and photo.filename:
        data = await photo.read()
        try:
            photo_filename, photo_hash = sanitize_and_save_upload(data, UPLOAD_DIR)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    has_exact_pin = lat is not None and lng is not None
    if has_exact_pin:
        if not (-90 <= float(lat) <= 90 and -180 <= float(lng) <= 180):
            raise HTTPException(status_code=400, detail="Invalid coordinates.")
    resolved_area = area_slug.strip() if area_slug.strip() else _nearest_area_slug(db, lat, lng)
    area_row = db.query(Area).filter(Area.slug == resolved_area).first()
    if not area_row:
        area_row = db.query(Area).first()
        resolved_area = area_row.slug if area_row else "connaught-place"
    if not has_exact_pin and area_row:
        lat = area_row.lat
        lng = area_row.lng

    code = generate_tracking_code(10)
    while db.query(Case).filter(Case.tracking_code == code).first():
        code = generate_tracking_code(10)

    citizen = get_current_citizen(request, db)
    now = now_utc(db)
    case = Case(
        tracking_code=code,
        reporter_citizen_id=citizen.id if citizen else None,
        description_clean=masked.cleaned_text,
        redacted_types=masked.redacted_types,
        language=language if language in settings.supported_languages else "en",
        english_summary="",
        photo_filename=photo_filename,
        photo_hash=photo_hash,
        area_slug=resolved_area,
        landmark=clean_landmark,
        lat=float(lat) if lat is not None else None,
        lng=float(lng) if lng is not None else None,
        has_exact_pin=has_exact_pin,
        status="Received",
        created_at=now,
        updated_at=now,
    )
    db.add(case)
    db.commit()
    db.refresh(case)

    if citizen:
        db.add(Follow(citizen_id=citizen.id, case_id=case.id, kind="reported", created_at=now))
        db.commit()

    # Run LangGraph intake in the background so UI shows live progress
    background_tasks.add_task(run_intake_graph_for_case, case.id)

    return {
        "tracking_code": case.tracking_code,
        "redacted_types": masked.redacted_types,
        "ai_enabled": is_ai_enabled(db),
        "status": case.status,
    }


@router.get("/cases/{code}")
def get_case_by_code(code: str, db: Session = Depends(get_db)):
    clean_code = code.strip().upper()
    case = db.query(Case).filter(Case.tracking_code == clean_code).first()
    if not case:
        raise HTTPException(status_code=404, detail="No report found with that tracking code.")
    return serialize_case_for_tracker(case, db)


@router.post("/cases/{code}/answer")
def submit_citizen_answer(
    code: str,
    body: AnswerRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    case = db.query(Case).filter(Case.tracking_code == code.strip().upper()).first()
    if not case:
        raise HTTPException(status_code=404, detail="Report not found.")
    if case.status != "Waiting for your answer":
        raise HTTPException(status_code=400, detail="This report is not waiting for an answer.")

    masked = mask_sensitive_text(body.answer.strip())
    if case.pending_question_key == "need_location":
        case.landmark = (f"{case.landmark} {masked.cleaned_text}").strip()[:200]
    else:
        case.description_clean = (f"{case.description_clean} — Follow-up: {masked.cleaned_text}").strip()[:MAX_DESCRIPTION_LEN]
    if masked.redacted_types:
        case.redacted_types = sorted(set((case.redacted_types or []) + masked.redacted_types))
    case.pending_question = None
    case.pending_question_key = None
    case.status = "Received"
    case.updated_at = now_utc(db)
    db.add(Event(
        case_id=case.id,
        actor="citizen",
        action="provided_answer",
        tool="form:answer",
        result=masked.cleaned_text[:200],
        reason="Citizen answered follow-up question; restarting intake workflow.",
        created_at=now_utc(db),
    ))
    db.commit()

    background_tasks.add_task(run_intake_graph_for_case, case.id)
    return {"ok": True, "redacted_types": masked.redacted_types}


@router.post("/cases/{code}/confirm")
def confirm_fix(code: str, body: ConfirmFixRequest, db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.tracking_code == code.strip().upper()).first()
    if not case:
        raise HTTPException(status_code=404, detail="Report not found.")
    target = db.get(Case, case.parent_case_id) if case.parent_case_id else case
    if not target or target.status != "Awaiting confirmation":
        raise HTTPException(status_code=400, detail="This report is not awaiting confirmation.")

    now = now_utc(db)
    if body.fixed:
        target.status = "Closed"
        target.closed_unconfirmed = False
        target.close_reason = "Confirmed fixed by citizen."
        target.updated_at = now
        db.add(Event(
            case_id=target.id,
            actor="citizen",
            action="confirmed_fixed",
            tool="ui:confirm",
            result="Closed",
            reason="Citizen clicked 'Yes, it's fixed'.",
            cited_section="ESC-1.3",
            created_at=now,
        ))
    else:
        note = mask_sensitive_text(body.note or "").cleaned_text if body.note else "Citizen reports the problem is still broken."
        target.status = "Reopened"
        target.awaiting_confirmation_since = None
        target.updated_at = now
        db.add(Event(
            case_id=target.id,
            actor="citizen",
            action="rejected_fix",
            tool="ui:reopen",
            result="Reopened",
            reason=note,
            cited_section="ESC-1.2",
            created_at=now,
        ))
        escalate_case(db, target, reason="Reopened because citizen clicked 'No, still broken'.", actor="resolution")
    db.commit()
    return serialize_case_for_tracker(case, db)


@router.post("/cases/{code}/translate-reason")
def translate_decision_reason(code: str, lang: str = Query("hi"), db: Session = Depends(get_db)):
    case = db.query(Case).filter(Case.tracking_code == code.strip().upper()).first()
    if not case:
        raise HTTPException(status_code=404, detail="Report not found.")
    text = case.decision_reason or case.english_summary or ""
    translated, ok = translate_cached(text, lang, db)
    return {"text": translated, "translated": ok, "language": lang if ok else "en"}


@router.post("/public/issues/{case_id}/affected")
def mark_affected(case_id: int, request: Request, response=Depends(lambda: None), db: Session = Depends(get_db)):
    """Increment 'I'm affected too' count (once per citizen profile)."""
    case = db.get(Case, case_id)
    if not case or case.parent_case_id is not None:
        raise HTTPException(status_code=404, detail="Issue not found.")
    if case.status == "Closed":
        raise HTTPException(status_code=400, detail="Issue is already closed.")

    citizen = get_current_citizen(request, db)
    if citizen:
        existing = (
            db.query(Follow)
            .filter(Follow.citizen_id == citizen.id, Follow.case_id == case.id)
            .first()
        )
        if existing:
            return {"ok": True, "already_counted": True, "report_count": case.report_count, "priority": case.priority}
        db.add(Follow(citizen_id=citizen.id, case_id=case.id, kind="affected", created_at=now_utc(db)))

    case.report_count = int(case.report_count or 1) + 1
    new_p, new_score = bump_priority_for_reports(case.priority, int(case.impact_score or 45), case.report_count)
    if new_p != case.priority:
        case.priority = new_p
        case.target_date = compute_target_date(new_p, base_time=case.created_at, db=db)
    case.impact_score = new_score
    case.updated_at = now_utc(db)
    db.add(Event(
        case_id=case.id,
        actor="citizen",
        action="im_affected_too",
        tool="ui:affected",
        result=f"report_count={case.report_count}, priority={case.priority}",
        reason="Another citizen reported being affected by this issue.",
        cited_section="SLA-2.4",
        created_at=now_utc(db),
    ))
    db.commit()
    return {"ok": True, "already_counted": False, "report_count": case.report_count, "priority": case.priority}


@router.get("/citizen/dashboard")
def citizen_dashboard(request: Request, db: Session = Depends(get_db)):
    """Signed-in citizen's locality summary and complaint history (strictly owner-scoped)."""
    cit = get_current_citizen(request, db)
    if not cit:
        raise HTTPException(status_code=401, detail="Sign in on this device to view your dashboard.")

    now = now_utc(db)
    # Locality stats
    local_cases = (
        db.query(Case)
        .filter(Case.area_slug == cit.locality_slug, Case.parent_case_id.is_(None))
        .all()
    )
    open_c = sum(1 for c in local_cases if c.status != "Closed")
    fixed_c = sum(1 for c in local_cases if c.status == "Closed")
    overdue_c = sum(1 for c in local_cases if is_overdue(c, now))
    by_category: dict[str, int] = defaultdict(int)
    for c in local_cases:
        by_category[c.category] += 1

    # Citizen history: reported OR followed
    follows = db.query(Follow).filter(Follow.citizen_id == cit.id).all()
    followed_ids = {f.case_id: f.kind for f in follows}
    owned_cases = db.query(Case).filter(
        (Case.reporter_citizen_id == cit.id) | (Case.id.in_(list(followed_ids.keys()) or [-1]))
    ).order_by(Case.created_at.desc()).all()

    history = []
    for c in owned_cases:
        display = db.get(Case, c.parent_case_id) if c.parent_case_id else c
        history.append({
            "tracking_code": c.tracking_code,
            "kind": followed_ids.get(c.id, "reported"),
            "category": display.category if display else c.category,
            "status": display.status if display else c.status,
            "priority": display.priority if display else c.priority,
            "area_slug": c.area_slug,
            "merged_into": display.tracking_code if c.parent_case_id and display else None,
            "created_at": ensure_utc(c.created_at).isoformat() if c.created_at else None,
            "updated_at": ensure_utc((display or c).updated_at).isoformat() if (display or c).updated_at else None,
        })

    return {
        "citizen": {
            "name": cit.name,
            "locality_slug": cit.locality_slug,
            "language": cit.language,
            "is_demo": bool(cit.is_demo),
        },
        "locality": {
            "area_slug": cit.locality_slug,
            "open_count": open_c,
            "overdue_count": overdue_c,
            "fixed_count": fixed_c,
            "by_category": [{"category": k, "count": v} for k, v in sorted(by_category.items())],
            "issues": [serialize_public_map_item(c, db) for c in local_cases],
        },
        "history": history,
    }


@router.post("/chat")
def help_chat(body: ChatRequest, request: Request, db: Session = Depends(get_db)):
    """Help chatbot endpoint with 5-wrong-codes-in-10-min lockout."""
    key = _client_key(request)
    now_ts = time.time()
    recent_wrong = [t for t in _WRONG_CODE_ATTEMPTS[key] if (now_ts - t) < 600]
    _WRONG_CODE_ATTEMPTS[key] = recent_wrong
    if len(recent_wrong) >= 5:
        raise HTTPException(
            status_code=429,
            detail="Too many wrong tracking codes. Please wait 10 minutes before trying again.",
        )

    res = run_help_chat(
        db=db,
        message=body.message[:500],
        language=body.language if body.language in settings.supported_languages else "en",
        explicit_code=body.tracking_code,
    )
    if res.get("wrong_code"):
        _WRONG_CODE_ATTEMPTS[key].append(now_ts)
    return res


@router.get("/uploads/{filename}")
def serve_upload(filename: str):
    """Serve sanitized image uploads safely (preventing path traversal)."""
    safe_name = Path(filename).name
    path = UPLOAD_DIR / safe_name
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")
    media = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media)
