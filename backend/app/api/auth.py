"""Authentication routes: staff login (bcrypt + HttpOnly cookie) and passwordless citizen profile."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.clock import now_utc
from app.config import settings
from app.db import get_db
from app.models import Area, Citizen, Event, Follow, User
from app.schemas import CitizenProfileUpdate, CitizenSignInRequest, LoginRequest
from app.security import (
    clear_staff_cookie,
    get_or_create_device_id,
    read_device_id,
    read_staff_session,
    set_staff_cookie,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _normalize_identifier(raw: str) -> tuple[str | None, str | None]:
    s = raw.strip()
    if "@" in s:
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", s):
            raise HTTPException(status_code=400, detail="Enter a valid email address or phone number.")
        return None, s.lower()
    digits = re.sub(r"\D", "", s)
    if len(digits) < 7 or len(digits) > 15:
        raise HTTPException(status_code=400, detail="Enter a valid phone number or email address.")
    return digits, None


@router.post("/login")
def staff_login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username.strip()).first()
    if not user or not user.active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")
    payload = {
        "user_id": user.id,
        "username": user.username,
        "role": user.role,
        "department": user.department,
        "full_name": user.full_name,
    }
    set_staff_cookie(response, payload)
    db.add(Event(
        case_id=None,
        actor=user.username,
        action="staff_login",
        tool="auth:bcrypt",
        result=f"role={user.role}",
        reason="Staff signed in.",
        created_at=now_utc(db),
    ))
    db.commit()
    return {"user": payload}


@router.post("/logout")
def staff_logout(response: Response):
    clear_staff_cookie(response)
    return {"ok": True}


@router.get("/me")
def staff_me(request: Request):
    session = read_staff_session(request)
    return {"user": session}


# ---------------------------------------------------------------------------
# Citizen passwordless profile (bound strictly to device cookie + contact)
# ---------------------------------------------------------------------------

def get_current_citizen(request: Request, db: Session) -> Citizen | None:
    device_id = read_device_id(request)
    if not device_id:
        return None
    return (
        db.query(Citizen)
        .filter(Citizen.device_id == device_id)
        .order_by(Citizen.updated_at.desc())
        .first()
    )


def _serialize_citizen(c: Citizen) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "phone": c.phone,
        "email": c.email,
        "locality_slug": c.locality_slug,
        "language": c.language,
        "is_demo": bool(c.is_demo),
    }


@router.get("/citizen/me")
def citizen_me(request: Request, db: Session = Depends(get_db)):
    cit = get_current_citizen(request, db)
    if not cit:
        return {"citizen": None}
    return {"citizen": _serialize_citizen(cit)}


@router.post("/citizen/signin")
def citizen_signin(body: CitizenSignInRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    phone, email = _normalize_identifier(body.identifier)
    device_id = get_or_create_device_id(request, response)

    # IMPORTANT privacy rule: look up ONLY within this device_id!
    # Typing someone else's number on another device NEVER returns their profile.
    q = db.query(Citizen).filter(Citizen.device_id == device_id)
    if phone:
        cit = q.filter(Citizen.phone == phone).first()
    else:
        cit = q.filter(Citizen.email == email).first()

    if cit:
        return {"citizen": _serialize_citizen(cit), "is_new": False}

    # Not yet created on this device -> return needs_profile so UI asks name/locality/language
    return {
        "citizen": None,
        "is_new": True,
        "prefill": {"phone": phone, "email": email},
    }


@router.post("/citizen/profile")
def citizen_save_profile(body: CitizenProfileUpdate, request: Request, response: Response, db: Session = Depends(get_db)):
    phone = re.sub(r"\D", "", body.phone) if body.phone else None
    email = body.email.strip().lower() if body.email else None
    if not phone and not email:
        raise HTTPException(status_code=400, detail="Provide at least a phone number or email address.")

    valid_area = db.query(Area).filter(Area.slug == body.locality_slug).first()
    locality = valid_area.slug if valid_area else "connaught-place"
    lang = body.language if body.language in settings.supported_languages else "en"

    device_id = get_or_create_device_id(request, response)
    cit = (
        db.query(Citizen)
        .filter(Citizen.device_id == device_id)
        .order_by(Citizen.updated_at.desc())
        .first()
    )
    if cit:
        cit.name = body.name.strip()[:120]
        cit.phone = phone
        cit.email = email
        cit.locality_slug = locality
        cit.language = lang
        cit.updated_at = now_utc(db)
    else:
        cit = Citizen(
            device_id=device_id,
            name=body.name.strip()[:120],
            phone=phone,
            email=email,
            locality_slug=locality,
            language=lang,
            is_demo=False,
            created_at=now_utc(db),
            updated_at=now_utc(db),
        )
        db.add(cit)
    db.commit()
    db.refresh(cit)
    return {"citizen": _serialize_citizen(cit)}


@router.post("/citizen/demo")
def citizen_demo_signin(request: Request, response: Response, db: Session = Depends(get_db)):
    """DEMO_MODE only: open a seeded demo citizen profile bound to this device."""
    if not settings.DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo profile is disabled.")
    device_id = get_or_create_device_id(request, response)
    demo = db.query(Citizen).filter(Citizen.is_demo.is_(True)).order_by(Citizen.id.asc()).first()
    if not demo:
        raise HTTPException(status_code=404, detail="No demo profile found. Load sample data first.")
    # Clone demo profile link ONLY onto this device if different, or bind device_id on the demo row for first click
    if demo.device_id == "demo_seed_device" or demo.device_id == device_id:
        demo.device_id = device_id
        demo.updated_at = now_utc(db)
        db.commit()
        return {"citizen": _serialize_citizen(demo)}
    # Create a separate device-bound copy with same made-up display details (never leaking another user's live reports)
    existing = db.query(Citizen).filter(Citizen.device_id == device_id).first()
    if existing:
        return {"citizen": _serialize_citizen(existing)}
    clone = Citizen(
        device_id=device_id,
        name=demo.name,
        phone=demo.phone,
        email=demo.email,
        locality_slug=demo.locality_slug,
        language=demo.language,
        is_demo=True,
        created_at=now_utc(db),
        updated_at=now_utc(db),
    )
    db.add(clone)
    db.commit()
    db.refresh(clone)
    return {"citizen": _serialize_citizen(clone)}


@router.post("/citizen/signout")
def citizen_signout(response: Response):
    # Clear device cookie only (reports stay accessible by tracking code)
    response.delete_cookie(key="civicdesk_device", path="/", samesite="strict")
    return {"ok": True}


@router.delete("/citizen/profile")
def citizen_delete_profile(request: Request, response: Response, db: Session = Depends(get_db)):
    cit = get_current_citizen(request, db)
    if cit:
        db.query(Follow).filter(Follow.citizen_id == cit.id).delete()
        from app.models import Case
        db.query(Case).filter(Case.reporter_citizen_id == cit.id).update({"reporter_citizen_id": None})
        db.delete(cit)
        db.commit()
    response.delete_cookie(key="civicdesk_device", path="/", samesite="strict")
    return {"ok": True}
