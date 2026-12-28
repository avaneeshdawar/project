"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import date, datetime
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Auth & staff
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class StaffUserOut(BaseModel):
    id: int
    username: str
    role: str
    department: str | None
    full_name: str
    active: bool


class CreateOfficerRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    department: str | None = Field(default=None, max_length=120)
    full_name: str = Field(default="", max_length=120)


class ResetPasswordRequest(BaseModel):
    password: str = Field(min_length=8, max_length=128)


# ---------------------------------------------------------------------------
# Citizen profile (passwordless, bound to device cookie)
# ---------------------------------------------------------------------------

class CitizenSignInRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=160)


class CitizenProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=160)
    locality_slug: str = Field(default="connaught-place", max_length=80)
    language: str = Field(default="en", max_length=16)


# ---------------------------------------------------------------------------
# Cases & citizen actions
# ---------------------------------------------------------------------------

class AnswerRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=500)


class ConfirmFixRequest(BaseModel):
    fixed: bool
    note: str | None = Field(default=None, max_length=300)


class OfficerActionRequest(BaseModel):
    department: str | None = Field(default=None, max_length=120)
    priority: str | None = Field(default=None, max_length=24)
    reason: str | None = Field(default=None, max_length=500)
    target_case_id: int | None = None


class PolicyUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content: str = Field(min_length=1, max_length=8000)
    last_reviewed: date | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    language: str = Field(default="en", max_length=16)
    tracking_code: str | None = Field(default=None, max_length=24)


class AdminLabRequest(BaseModel):
    description: str = Field(min_length=1, max_length=2000)
    language: str = Field(default="en", max_length=16)
    area_slug: str = Field(default="connaught-place", max_length=80)
    landmark: str = Field(default="", max_length=200)
    lat: float | None = None
    lng: float | None = None


class ResetDemoRequest(BaseModel):
    confirmation: str


# ---------------------------------------------------------------------------
# LLM structured outputs (validated strictly with Pydantic)
# ---------------------------------------------------------------------------

class CoordinatorPlan(BaseModel):
    steps: list[str]
    rationale: str


class IntakeOutput(BaseModel):
    category: str
    english_summary: str
    is_hazard: bool
    hazard_reason: str = ""
    confidence: float = Field(ge=0.0, le=1.0)
    missing_info_key: str = ""  # "", "need_location", "need_description", "need_photo_detail"
    missing_info_question: str = ""
    contains_id_or_face: bool = False
    photo_rejection_reason: str = ""
    detected_language: str = "en"


class RoutingOutput(BaseModel):
    department: str
    cited_section: str
    reason: str


class PriorityOutput(BaseModel):
    priority: str
    impact_score: int = Field(ge=1, le=100)
    cited_section: str
    reason: str


class ProofComparisonOutput(BaseModel):
    same_place: bool
    problem_gone: bool
    confidence: float = Field(ge=0.0, le=1.0)
    advice: str


class ChatIntentOutput(BaseModel):
    intent: str  # how_to | status | emergency | off_topic
    tracking_code: str = ""


class TranslationOutput(BaseModel):
    translated_text: str
