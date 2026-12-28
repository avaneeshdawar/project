"""SQLAlchemy ORM models for CivicDesk.

Embeddings are stored as JSON float arrays directly in PostgreSQL and compared
in Python — no separate vector database needed.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Staff accounts (admin or officer)."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="officer")  # admin | officer
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)  # None = sees all
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Area(Base):
    """Sample localities with centre coordinates."""
    __tablename__ = "areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_hi: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)


class Citizen(Base):
    """Passwordless citizen profile bound to BOTH a device cookie and contact info."""
    __tablename__ = "citizens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    email: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    locality_slug: Mapped[str] = mapped_column(String(80), nullable=False, default="connaught-place")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class Case(Base):
    """Citizen grievance case."""
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    reporter_citizen_id: Mapped[int | None] = mapped_column(ForeignKey("citizens.id", ondelete="SET NULL"), nullable=True)

    # Content (privacy-cleaned only; raw text is never stored)
    description_clean: Mapped[str] = mapped_column(Text, nullable=False, default="")
    redacted_types: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    english_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Photos (sanitised, EXIF-stripped random filenames)
    photo_filename: Mapped[str | None] = mapped_column(String(128), nullable=True)
    photo_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    proof_photo_filename: Mapped[str | None] = mapped_column(String(128), nullable=True)
    proof_photo_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    proof_ai_verdict: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Location
    area_slug: Mapped[str] = mapped_column(String(80), nullable=False, default="connaught-place", index=True)
    landmark: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_exact_pin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Classification & routing
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="other", index=True)
    department: Mapped[str] = mapped_column(String(120), nullable=False, default="Civic Review Desk (Sample)", index=True)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="Medium", index=True)
    impact_score: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    target_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Received", index=True)
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Safety / oversight / explainability
    is_hazard: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pending_question: Mapped[str | None] = mapped_column(Text, nullable=True)
    pending_question_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    awaiting_confirmation_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_unconfirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    close_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cited_sections: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    stale_policy_warning: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fallback_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Duplicate tracking
    parent_case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), nullable=True)
    duplicate_candidates: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Vector embedding stored in PostgreSQL as JSON float list
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # Metadata
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    events: Mapped[list[Event]] = relationship("Event", back_populates="case", order_by="Event.created_at")


class Follow(Base):
    """Links citizens to cases they reported or clicked 'I'm affected too' on (once per profile)."""
    __tablename__ = "follows"
    __table_args__ = (UniqueConstraint("citizen_id", "case_id", name="uq_follow_citizen_case"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    citizen_id: Mapped[int] = mapped_column(ForeignKey("citizens.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False, default="affected")  # reported | affected | following
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Event(Base):
    """Immutable agent trace and audit log. Never edited or deleted by agents."""
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    tool: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    result: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cited_section: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fallback_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    case: Mapped[Case | None] = relationship("Case", back_populates="events")


class PolicySection(Base):
    """Indexed policy sections for RAG (from backend/knowledge/*.md and uploaded charters)."""
    __tablename__ = "policy_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    source_file: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    last_reviewed: Mapped[date] = mapped_column(Date, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class Setting(Base):
    """Key-value settings (ai_enabled, demo_clock_offset_hours, model call counters, eval cache)."""
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
