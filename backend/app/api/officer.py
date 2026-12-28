"""Staff / Officer control room API routes (RBAC enforced strictly on server)."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.agents.duplicate import haversine_meters
from app.agents.priority import bump_priority_for_reports, compute_target_date
from app.agents.resolution import can_close_unconfirmed, escalate_case, run_overdue_check
from app.api.serializers import is_overdue, serialize_case_for_staff
from app.clock import now_utc
from app.config import DEPARTMENTS, PRIORITIES, UPLOAD_DIR
from app.db import get_db
from app.graphs.resolution_graph import run_resolution_proof_graph
from app.models import Case, Event
from app.privacy import delete_upload_if_exists, image_hashes_match, sanitize_and_save_upload
from app.schemas import OfficerActionRequest
from app.security import require_staff

router = APIRouter(prefix="/api/officer", tags=["officer"])


def _check_case_access(session: dict, case: Case) -> None:
    if session.get("role") == "admin":
        return
    dept = session.get("department")
    if dept and case.department != dept:
        raise HTTPException(status_code=403, detail="You can only access cases assigned to your department.")


@router.get("/cases")
def list_officer_cases(
    request: Request,
    tab: str = Query(default="all"),
    department: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    area: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    session = require_staff(request)
    q = db.query(Case).filter(Case.parent_case_id.is_(None))
    if session.get("role") != "admin" and session.get("department"):
        q = q.filter(Case.department == session["department"])
    if department:
        q = q.filter(Case.department == department)
    if priority:
        q = q.filter(Case.priority == priority)
    if area:
        q = q.filter(Case.area_slug == area)

    all_cases = q.order_by(Case.impact_score.desc(), Case.updated_at.desc()).all()
    now = now_utc(db)

    needs_review_count = sum(1 for c in all_cases if c.status == "Needs review")
    overdue_count = sum(1 for c in all_cases if is_overdue(c, now))
    open_count = sum(1 for c in all_cases if c.status != "Closed")
    critical_count = sum(1 for c in all_cases if c.priority == "Critical" and c.status != "Closed")

    if tab == "needs_review":
        filtered = [c for c in all_cases if c.status == "Needs review"]
    elif tab == "overdue":
        filtered = [c for c in all_cases if is_overdue(c, now)]
    else:
        filtered = all_cases

    return {
        "metrics": {
            "total": len(all_cases),
            "open": open_count,
            "needs_review": needs_review_count,
            "overdue": overdue_count,
            "critical": critical_count,
            "as_of": now.isoformat(),
        },
        "cases": [serialize_case_for_staff(c, db) for c in filtered],
    }


@router.get("/cases/{case_id}")
def get_officer_case(case_id: int, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    data = serialize_case_for_staff(case, db, include_events=True)
    allowed_unconf, waited_h = can_close_unconfirmed(case, db)
    data["can_close_unconfirmed"] = allowed_unconf
    data["awaiting_hours"] = waited_h

    # Nearby matched reports within 200 m (for mini map circle)
    nearby = []
    if case.lat is not None and case.lng is not None:
        others = (
            db.query(Case)
            .filter(Case.id != case.id, Case.lat.is_not(None), Case.lng.is_not(None))
            .all()
        )
        for o in others:
            d = haversine_meters(float(case.lat), float(case.lng), float(o.lat), float(o.lng))
            if d <= 200.0:
                nearby.append({
                    "id": o.id,
                    "tracking_code": o.tracking_code,
                    "category": o.category,
                    "status": o.status,
                    "lat": o.lat,
                    "lng": o.lng,
                    "distance_m": round(d, 1),
                    "merged_into_this": o.parent_case_id == case.id,
                })
    data["nearby_reports"] = nearby
    return data


def _log_staff_event(db: Session, case: Case, session: dict, action: str, result: str, reason: str, cited: str | None = None):
    db.add(Event(
        case_id=case.id,
        actor=session["username"],
        action=action,
        tool="staff:control_room",
        result=result,
        reason=reason,
        cited_section=cited,
        created_at=now_utc(db),
    ))


@router.post("/cases/{case_id}/approve")
def approve_case(case_id: int, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    case.status = "Assigned"
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "approve_triage", "Assigned", "Officer approved AI/rule triage and assigned case.")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/department")
def change_department(case_id: int, body: OfficerActionRequest, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    if not body.department or body.department not in DEPARTMENTS:
        raise HTTPException(status_code=400, detail="Select a valid sample department.")
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    old = case.department
    case.department = body.department
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "change_department", f"{old} -> {body.department}", body.reason or "Manual department update.")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/priority")
def change_priority(case_id: int, body: OfficerActionRequest, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    if not body.priority or body.priority not in PRIORITIES:
        raise HTTPException(status_code=400, detail="Select a valid priority.")
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    old = case.priority
    case.priority = body.priority
    case.target_date = compute_target_date(body.priority, base_time=case.created_at, db=db)
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "change_priority", f"{old} -> {body.priority}", body.reason or "Manual priority update.")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/start-work")
def start_work(case_id: int, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    if case.status == "Closed":
        raise HTTPException(status_code=400, detail="Cannot start work on a closed case.")
    case.status = "In progress"
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "start_work", "In progress", "Officer started repair work.")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/proof")
async def upload_proof_photo(
    case_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Proof-of-fix signature rule: reject if image hash matches the 'before' photo."""
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    if case.status == "Closed":
        raise HTTPException(status_code=400, detail="Case is already closed.")

    data = await photo.read()
    try:
        filename, phash = sanitize_and_save_upload(data, UPLOAD_DIR)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Reject if proof photo matches the 'before' photo!
    if case.photo_hash and image_hashes_match(case.photo_hash, phash):
        delete_upload_if_exists(filename, UPLOAD_DIR)
        _log_staff_event(
            db, case, session,
            action="proof_rejected_same_photo",
            result="rejected",
            reason="Uploaded 'after' photo matches the 'before' photo hash.",
            cited="ESC-1.3",
        )
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Rejected: this 'after' photo matches the original 'before' photo. Upload a new photo showing the repair.",
        )

    case.proof_photo_filename = filename
    case.proof_photo_hash = phash
    case.status = "Awaiting confirmation"
    case.awaiting_confirmation_since = now_utc(db)
    case.proof_ai_verdict = {"advice": "Comparing photos...", "fallback": False}
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "upload_proof", "Awaiting confirmation", "Officer uploaded proof-of-fix photo.", "ESC-1.3")
    db.commit()

    background_tasks.add_task(run_resolution_proof_graph, case.id)
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/merge")
def merge_case(case_id: int, body: OfficerActionRequest, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case or not body.target_case_id:
        raise HTTPException(status_code=400, detail="Valid case and target_case_id required.")
    _check_case_access(session, case)
    parent = db.get(Case, body.target_case_id)
    if not parent or parent.id == case.id:
        raise HTTPException(status_code=400, detail="Invalid target parent case.")
    case.parent_case_id = parent.id
    parent.report_count = int(parent.report_count or 1) + int(case.report_count or 1)
    new_p, new_s = bump_priority_for_reports(parent.priority, int(parent.impact_score or 45), parent.report_count)
    parent.priority = new_p
    parent.impact_score = new_s
    parent.updated_at = now_utc(db)
    case.updated_at = now_utc(db)
    _log_staff_event(db, parent, session, "manual_merge", f"merged {case.tracking_code}", body.reason or "Officer confirmed duplicate.", "SLA-2.4")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/not-duplicate")
def dismiss_duplicate(case_id: int, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    case.duplicate_candidates = []
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "not_duplicate", "candidates_cleared", "Officer marked report as distinct.")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/escalate")
def manual_escalate(case_id: int, body: OfficerActionRequest, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    escalate_case(db, case, reason=body.reason or "Escalated manually by officer.", actor=session["username"])
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/cases/{case_id}/close-unconfirmed")
def close_unconfirmed(case_id: int, body: OfficerActionRequest, request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    _check_case_access(session, case)
    allowed, waited_h = can_close_unconfirmed(case, db)
    if not allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot close yet. Case must wait 72 hours in 'Awaiting confirmation' (currently {waited_h}h).",
        )
    reason = (body.reason or "").strip()
    if len(reason) < 8:
        raise HTTPException(status_code=400, detail="A written reason (min 8 chars) is required for unconfirmed closure.")
    case.status = "Closed"
    case.closed_unconfirmed = True
    case.close_reason = reason
    case.updated_at = now_utc(db)
    _log_staff_event(db, case, session, "close_unconfirmed", "Closed (unconfirmed)", reason, "ESC-1.4")
    db.commit()
    return serialize_case_for_staff(case, db, include_events=True)


@router.post("/run-overdue-check")
def trigger_overdue_check(request: Request, db: Session = Depends(get_db)):
    session = require_staff(request)
    return run_overdue_check(db, actor=session["username"])
