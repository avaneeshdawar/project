"""Authentication, password hashing (bcrypt directly), cookies, and security helpers."""
from __future__ import annotations

import secrets
from typing import Any

import bcrypt
from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import settings

STAFF_COOKIE_NAME = "civicdesk_staff"
DEVICE_COOKIE_NAME = "civicdesk_device"
STAFF_MAX_AGE = 60 * 60 * 12  # 12 hours
DEVICE_MAX_AGE = 60 * 60 * 24 * 365  # 1 year

# Unambiguous uppercase alphanumeric alphabet (no 0/O/1/I)
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    if not password or not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed.encode("utf-8"))
    except ValueError:
        return False


def generate_tracking_code(length: int = 10) -> str:
    """Generate a random 10-character tracking code (never sequential IDs)."""
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def generate_device_id() -> str:
    return f"dev_{secrets.token_urlsafe(24)}"


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.SECRET_KEY, salt=salt)


def set_staff_cookie(response: Response, payload: dict[str, Any]) -> None:
    token = _serializer("staff-session").dumps(payload)
    response.set_cookie(
        key=STAFF_COOKIE_NAME,
        value=token,
        max_age=STAFF_MAX_AGE,
        httponly=True,
        samesite="strict",
        secure=settings.COOKIE_SECURE,
        path="/",
    )


def clear_staff_cookie(response: Response) -> None:
    response.delete_cookie(key=STAFF_COOKIE_NAME, path="/", samesite="strict")


def read_staff_session(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(STAFF_COOKIE_NAME)
    if not token:
        return None
    try:
        data = _serializer("staff-session").loads(token, max_age=STAFF_MAX_AGE)
        if isinstance(data, dict) and "user_id" in data and "role" in data:
            return data
    except (BadSignature, SignatureExpired):
        return None
    return None


def require_staff(request: Request) -> dict[str, Any]:
    session = read_staff_session(request)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff sign-in required.",
        )
    return session


def require_admin(request: Request) -> dict[str, Any]:
    session = require_staff(request)
    if session.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required.",
        )
    return session


def get_or_create_device_id(request: Request, response: Response) -> str:
    existing = request.cookies.get(DEVICE_COOKIE_NAME)
    if existing:
        try:
            val = _serializer("citizen-device").loads(existing, max_age=DEVICE_MAX_AGE)
            if isinstance(val, str) and val.startswith("dev_"):
                return val
        except (BadSignature, SignatureExpired):
            pass
    new_id = generate_device_id()
    token = _serializer("citizen-device").dumps(new_id)
    response.set_cookie(
        key=DEVICE_COOKIE_NAME,
        value=token,
        max_age=DEVICE_MAX_AGE,
        httponly=True,
        samesite="strict",
        secure=settings.COOKIE_SECURE,
        path="/",
    )
    return new_id


def read_device_id(request: Request) -> str | None:
    existing = request.cookies.get(DEVICE_COOKIE_NAME)
    if not existing:
        return None
    try:
        val = _serializer("citizen-device").loads(existing, max_age=DEVICE_MAX_AGE)
        if isinstance(val, str) and val.startswith("dev_"):
            return val
    except (BadSignature, SignatureExpired):
        return None
    return None


def csv_safe_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection for exported CSV cells."""
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s
