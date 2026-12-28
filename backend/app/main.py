"""CivicDesk FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api import admin, auth, officer, public
from app.config import SAMPLE_AREAS, settings
from app.db import SessionLocal, init_db
from app.models import Area, User
from app.rag import index_policy_files
from app.security import hash_password

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


def bootstrap_defaults() -> None:
    """Ensure sample areas, default staff accounts, and policy index exist."""
    db = SessionLocal()
    try:
        for a in SAMPLE_AREAS:
            if not db.query(Area).filter(Area.slug == a["slug"]).first():
                db.add(Area(slug=a["slug"], name=a["name"], name_hi=a["name_hi"], lat=a["lat"], lng=a["lng"]))
        db.commit()

        # Staff users from .env (never overwrite existing passwords)
        if settings.ADMIN_PASSWORD and not db.query(User).filter(User.username == "admin").first():
            db.add(User(
                username="admin",
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                role="admin",
                department=None,
                full_name="Operations Admin (Sample)",
                active=True,
            ))
        if settings.OFFICER_PASSWORD and not db.query(User).filter(User.username == "officer").first():
            db.add(User(
                username="officer",
                password_hash=hash_password(settings.OFFICER_PASSWORD),
                role="officer",
                department=None,  # Demo officer sees all departments
                full_name="Demo Duty Officer (Sample)",
                active=True,
            ))
        db.commit()

        # Index policy markdown files (without spamming embeddings on every restart if already present)
        from app.models import PolicySection
        if db.query(PolicySection).count() == 0:
            index_policy_files(db, compute_embeddings=False)
    except Exception as exc:
        print(f"[startup] bootstrap note: {exc}")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        init_db()
        bootstrap_defaults()
    except Exception as exc:
        print(f"[startup] DB not ready yet: {exc}")
    yield


app = FastAPI(
    title="CivicDesk API (Student Prototype)",
    version="1.0.0",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(auth.router)
app.include_router(public.router)
app.include_router(officer.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "prototype": True, "city": settings.MY_CITY}
