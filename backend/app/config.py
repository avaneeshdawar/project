"""Application configuration and fixed domain constants.

All sample city settings, SLA target hours, and department/category lists live
here in code so AI models can never invent timelines or official departments.
"""
from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Paths
APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
ROOT_DIR = BACKEND_DIR.parent
KNOWLEDGE_DIR = BACKEND_DIR / "knowledge"
UPLOAD_DIR = BACKEND_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/civicdesk"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_STRONG_MODEL: str = "gemini-3.8-flash"
    GEMINI_EMBED_MODEL: str = "gemini-embedding-2"
    SECRET_KEY: str = "dev-insecure-change-me-in-env"
    ADMIN_PASSWORD: str = ""
    OFFICER_PASSWORD: str = ""
    DEMO_MODE: bool = True
    MY_CITY: str = "Delhi"
    LANGUAGES: str = "en,hi"
    COOKIE_SECURE: bool = False  # Set true behind HTTPS in production

    @property
    def supported_languages(self) -> list[str]:
        langs = [x.strip().lower() for x in self.LANGUAGES.split(",") if x.strip()]
        return langs or ["en", "hi"]


settings = Settings()

# ---------------------------------------------------------------------------
# Fixed domain enums / tables (never invented by LLM)
# ---------------------------------------------------------------------------

CATEGORIES: list[str] = [
    "pothole",
    "garbage",
    "streetlight",
    "drainage",
    "water_supply",
    "road_damage",
    "illegal_dumping",
    "other",
]

DEPARTMENTS: list[str] = [
    "Roads & Pavements (Sample)",
    "Sanitation & Waste (Sample)",
    "Street Lighting & Electrical (Sample)",
    "Stormwater & Drainage (Sample)",
    "Water Supply (Sample)",
    "Civic Review Desk (Sample)",
]

CATEGORY_TO_DEFAULT_DEPT: dict[str, str] = {
    "pothole": "Roads & Pavements (Sample)",
    "road_damage": "Roads & Pavements (Sample)",
    "garbage": "Sanitation & Waste (Sample)",
    "illegal_dumping": "Sanitation & Waste (Sample)",
    "streetlight": "Street Lighting & Electrical (Sample)",
    "drainage": "Stormwater & Drainage (Sample)",
    "water_supply": "Water Supply (Sample)",
    "other": "Civic Review Desk (Sample)",
}

PRIORITIES: list[str] = ["Critical", "High", "Medium", "Low"]

# SLA target hours strictly from code table (SLA-1.1 .. SLA-2.2)
SLA_HOURS: dict[str, int] = {
    "Critical": 24,
    "High": 48,
    "Medium": 96,
    "Low": 168,
}

STATUSES: list[str] = [
    "Received",
    "Waiting for your answer",
    "Needs review",
    "Assigned",
    "In progress",
    "Awaiting confirmation",
    "Reopened",
    "Escalated",
    "Closed",
]

ALLOWED_TRANSITIONS: set[str] = set(STATUSES)

DUPLICATE_RADIUS_METERS: float = 200.0
UNCONFIRMED_CLOSE_WAIT_HOURS: int = 72
STALE_UPDATE_HOURS: int = 72
STALE_POLICY_DAYS: int = 365
MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024
MAX_DESCRIPTION_LEN: int = 2000
MAX_CHAT_LEN: int = 500
CONFIDENCE_THRESHOLD: float = 0.7

# Sample areas for Delhi (all clearly labeled Sample)
CITY_CENTER = {"lat": 28.6139, "lng": 77.2090, "zoom": 11.2, "name": settings.MY_CITY}

SAMPLE_AREAS: list[dict] = [
    {"slug": "connaught-place", "name": "Connaught Place (Sample)", "name_hi": "कनॉट प्लेस (नमूना)", "lat": 28.6315, "lng": 77.2167},
    {"slug": "karol-bagh", "name": "Karol Bagh (Sample)", "name_hi": "करोल बाग (नमूना)", "lat": 28.6519, "lng": 77.1909},
    {"slug": "chandni-chowk", "name": "Chandni Chowk (Sample)", "name_hi": "चांदनी चौक (नमूना)", "lat": 28.6506, "lng": 77.2303},
    {"slug": "lajpat-nagar", "name": "Lajpat Nagar (Sample)", "name_hi": "लाजपत नगर (नमूना)", "lat": 28.5677, "lng": 77.2433},
    {"slug": "saket", "name": "Saket (Sample)", "name_hi": "साकेत (नमूना)", "lat": 28.5245, "lng": 77.2066},
    {"slug": "rohini-sec-7", "name": "Rohini Sector 7 (Sample)", "name_hi": "रोहिणी सेक्टर 7 (नमूना)", "lat": 28.7041, "lng": 77.1180},
    {"slug": "dwarka-sec-10", "name": "Dwarka Sector 10 (Sample)", "name_hi": "द्वारका सेक्टर 10 (नमूना)", "lat": 28.5823, "lng": 77.0500},
    {"slug": "vasant-kunj", "name": "Vasant Kunj (Sample)", "name_hi": "वसंत कुंज (नमूना)", "lat": 28.5293, "lng": 77.1536},
    {"slug": "mayur-vihar-1", "name": "Mayur Vihar Phase 1 (Sample)", "name_hi": "मयूर विहार फेज 1 (नमूना)", "lat": 28.6091, "lng": 77.2950},
    {"slug": "janakpuri", "name": "Janakpuri (Sample)", "name_hi": "जनकपुरी (नमूना)", "lat": 28.6219, "lng": 77.0878},
]

# Allowed coordinator plan steps
COORDINATOR_STEPS: list[str] = [
    "privacy_guard",
    "intake",
    "duplicate",
    "routing",
    "priority",
    "human_review",
]
MANDATORY_STEPS: list[str] = ["privacy_guard", "intake", "duplicate", "routing", "priority"]
