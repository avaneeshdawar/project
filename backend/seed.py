"""Seed 40 realistic made-up sample cases around Delhi + demo citizen profile + placeholder photos."""
from __future__ import annotations

import io
import random
import sys
from datetime import timedelta
from pathlib import Path

from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.clock import now_utc
from app.config import CATEGORY_TO_DEFAULT_DEPT, ROOT_DIR, SAMPLE_AREAS, SLA_HOURS, UPLOAD_DIR, settings
from app.db import SessionLocal, init_db
from app.models import Area, Case, Citizen, Event, Follow, PolicySection, User
from app.privacy import sanitize_and_save_upload
from app.rag import index_policy_files
from app.security import generate_tracking_code, hash_password


def _make_placeholder_photo(label: str, color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (640, 400), color)
    draw = ImageDraw.Draw(img)
    # Draw subtle road/street lines so placeholders look clearly municipal
    draw.rectangle([0, 260, 640, 400], fill=(45, 55, 65))
    for x in range(20, 640, 80):
        draw.rectangle([x, 325, x + 42, 336], fill=(255, 194, 26))
    draw.rectangle([28, 28, 612, 110], fill=(27, 38, 50))
    draw.text((48, 52), f"SAMPLE PHOTO - {label}", fill=(255, 255, 255))
    draw.text((48, 80), "CivicDesk student prototype placeholder", fill=(210, 220, 230))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return buf.getvalue()


SAMPLE_SPECS = [
    # Hotspot cluster in Connaught Place (potholes / road damage)
    ("pothole", "en", "connaught-place", "Deep pothole near Inner Circle outer exit causing vehicles to swerve.", "Block A Exit", 0.001, 0.001, "Assigned", "High", 2),
    ("pothole", "en", "connaught-place", "Same pothole cluster near Inner Circle Block A exit, widening after rain.", "Block A Exit", 0.0013, 0.0012, "Assigned", "High", 1),  # duplicate pair
    ("road_damage", "en", "connaught-place", "Broken pavement tiles along the pedestrian crossing.", "Radial Road 3", -0.002, 0.001, "In progress", "Medium", 1),
    ("streetlight", "hi", "connaught-place", "पार्क के पास तीन स्ट्रीटलाइट बंद हैं, शाम को बहुत अंधेरा रहता है।", "सेंट्रल पार्क गेट", 0.002, -0.002, "Assigned", "Medium", 1),
    ("garbage", "en", "connaught-place", "Overflowing public bin behind market arcade.", "Lane C", -0.001, -0.003, "Closed", "Medium", 2),

    # Hotspot cluster in Karol Bagh (electrical & garbage)
    ("streetlight", "en", "karol-bagh", "Flickering lamp post outside market gate creating a dark stretch.", "Gate 1", 0.001, 0.001, "In progress", "Medium", 1),
    ("streetlight", "en", "karol-bagh", "Exposed sparking junction box near bus shelter — hazard!", "Main Bus Stop", 0.002, -0.001, "Needs review", "Critical", 1),
    ("garbage", "hi", "karol-bagh", "सुबह से कूड़ा गाड़ी नहीं आई, सड़क किनारे कचरा जमा है।", "मेन मार्केट रोड", -0.002, 0.002, "Escalated", "High", 3),  # overdue/escalated
    ("drainage", "en", "karol-bagh", "Blocked roadside drain causing slow runoff after evening shower.", "Block 4 Corner", 0.003, 0.002, "Reopened", "High", 2),  # reopened
    ("illegal_dumping", "en", "karol-bagh", "Construction rubble dumped beside empty corner plot.", "Plot 12 Lane", -0.001, -0.002, "Assigned", "Medium", 1),

    # Chandni Chowk
    ("drainage", "hi", "chandni-chowk", "बाज़ार के मोड़ पर नाली जाम है और गंदा पानी सड़क पर फैल रहा है।", "चौक मोड़", 0.001, 0.001, "Assigned", "High", 2),
    ("streetlight", "en", "chandni-chowk", "Two streetlights out in narrow side lane near entrance.", "North Lane", -0.001, 0.002, "Closed", "Low", 1),
    ("garbage", "en", "chandni-chowk", "Uncollected market waste piling up past noon.", "East Arcade", 0.002, -0.001, "In progress", "Medium", 2),
    ("water_supply", "hi", "chandni-chowk", "सुबह से पानी की सप्लाई का प्रेशर बहुत कम है।", "गली नंबर 4", -0.002, -0.001, "Assigned", "Medium", 1),

    # Lajpat Nagar
    ("pothole", "en", "lajpat-nagar", "Wide pothole at market turning slowing traffic.", "Central Turn", 0.001, -0.001, "In progress", "High", 3),
    ("garbage", "en", "lajpat-nagar", "Overflowing garbage bin beside walkway bench.", "Park Corner", 0.002, 0.002, "Awaiting confirmation", "Medium", 1),
    ("illegal_dumping", "hi", "lajpat-nagar", "सड़क किनारे अवैध रूप से पुराना मलबा फेंक दिया गया है।", "रिंग रोड सर्विस लेन", -0.002, 0.001, "Assigned", "Medium", 1),
    ("road_damage", "en", "lajpat-nagar", "Cracked speed breaker edge damaging two-wheelers.", "School Approach", 0.0005, 0.003, "Closed", "High", 2),

    # Saket
    ("water_supply", "en", "saket", "Steady pipeline leak wasting clean water along pavement.", "Block J Road", 0.001, 0.002, "Assigned", "High", 2),
    ("drainage", "en", "saket", "Waterlogging near bus stop after heavy rain.", "Bus Bay", -0.001, -0.002, "Needs review", "Medium", 1),
    ("pothole", "hi", "saket", "मुख्य सड़क पर बड़ा गड्ढा है जिससे गाड़ियां अटक रही हैं।", "मॉल रोड", 0.002, -0.001, "In progress", "High", 2),
    ("streetlight", "en", "saket", "Dark stretch between two park exits every night.", "Park Exit 2", -0.002, 0.002, "Closed", "Medium", 1),

    # Rohini Sector 7
    ("garbage", "hi", "rohini-sec-7", "पार्क के कोने पर कूड़ेदान भरकर बाहर गिर रहा है।", "पार्क गेट", 0.001, 0.001, "Assigned", "Medium", 1),
    ("pothole", "en", "rohini-sec-7", "Series of shallow potholes on internal colony road.", "Road 7B", 0.002, 0.002, "Closed", "Low", 1),
    ("drainage", "en", "rohini-sec-7", "Open drain slab missing near pedestrian corner — hazard!", "Sector Crossing", -0.001, 0.002, "Needs review", "Critical", 2),
    ("water_supply", "en", "rohini-sec-7", "Discoloured tap water reported in morning supply.", "Pocket D", -0.002, -0.001, "In progress", "High", 2),

    # Dwarka Sector 10
    ("road_damage", "en", "dwarka-sec-10", "Sunk asphalt patch near signal crossing.", "Sector Signal", 0.001, 0.001, "Assigned", "Medium", 1),
    ("streetlight", "hi", "dwarka-sec-10", "क्रॉसिंग पर एक स्ट्रीटलाइट लगातार झपक रही है।", "मेट्रो मार्ग", -0.001, 0.002, "Closed", "Low", 1),
    ("illegal_dumping", "en", "dwarka-sec-10", "Garden waste and broken tiles dumped on roadside.", "Service Road", 0.002, -0.002, "Assigned", "Low", 1),
    ("pothole", "en", "dwarka-sec-10", "Large pothole near roundabout entry.", "Roundabout East", -0.002, -0.001, "Awaiting confirmation", "High", 2),

    # Vasant Kunj
    ("water_supply", "en", "vasant-kunj", "No water supply in the lane since morning.", "Sector C Gate", 0.001, -0.001, "In progress", "High", 3),
    ("garbage", "en", "vasant-kunj", "Litter accumulating around corner notice board.", "Walkway B", -0.001, 0.001, "Closed", "Low", 1),
    ("drainage", "hi", "vasant-kunj", "बरसाती नाली में प्लास्टिक फंसा होने से जलभराव हो गया है।", "मार्केट रोड", 0.002, 0.002, "Assigned", "Medium", 1),

    # Mayur Vihar Phase 1
    ("pothole", "hi", "mayur-vihar-1", "स्कूल मोड़ के पास गहरा गड्ढा है।", "स्कूल मोड़", 0.001, 0.001, "Assigned", "High", 2),
    ("streetlight", "en", "mayur-vihar-1", "Pole light out outside community park.", "Park North", -0.002, 0.001, "In progress", "Medium", 1),
    ("garbage", "en", "mayur-vihar-1", "Missed garbage pickup for two mornings.", "Pocket 3", 0.001, -0.002, "Assigned", "Medium", 1),
    ("road_damage", "en", "mayur-vihar-1", "Broken curb edge along bus bay.", "Main Avenue", -0.001, -0.002, "Closed", "Low", 1),

    # Janakpuri
    ("drainage", "en", "janakpuri", "Storm drain cover cracked and shifting under traffic.", "District Crossing", 0.001, 0.001, "In progress", "High", 2),
    ("illegal_dumping", "en", "janakpuri", "Old furniture and rubble left on service lane.", "Lane 9", -0.001, 0.002, "Assigned", "Medium", 1),
    ("other", "en", "janakpuri", "Damaged public notice signboard leaning over footpath.", "Park Entrance", 0.002, -0.001, "Waiting for your answer", "Low", 1),
]


def seed_sample_data(db: Session) -> dict[str, int]:
    """Idempotently seed areas, staff users, policy index, demo citizen, and 40 sample cases."""
    now = now_utc(db)

    # Areas
    area_map: dict[str, Area] = {}
    for a in SAMPLE_AREAS:
        row = db.query(Area).filter(Area.slug == a["slug"]).first()
        if not row:
            row = Area(slug=a["slug"], name=a["name"], name_hi=a["name_hi"], lat=a["lat"], lng=a["lng"])
            db.add(row)
            db.commit()
            db.refresh(row)
        area_map[row.slug] = row

    # Default staff accounts from .env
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
            department=None,
            full_name="Demo Duty Officer (Sample)",
            active=True,
        ))
    db.commit()

    # Policies
    if db.query(PolicySection).count() == 0:
        index_policy_files(db, compute_embeddings=False)

    # Demo citizen profile
    demo_cit = db.query(Citizen).filter(Citizen.is_demo.is_(True)).first()
    if not demo_cit:
        demo_cit = Citizen(
            device_id="demo_seed_device",
            name="Aarav Demo (Sample)",
            phone="9800000001",
            email="demo.citizen@example.invalid",
            locality_slug="connaught-place",
            language="en",
            is_demo=True,
            created_at=now - timedelta(days=20),
            updated_at=now - timedelta(days=1),
        )
        db.add(demo_cit)
        db.commit()
        db.refresh(demo_cit)

    # Avoid duplicating sample cases if already loaded
    existing_sample = db.query(Case).filter(Case.is_sample.is_(True)).count()
    if existing_sample >= 30:
        return {"cases_added": 0, "existing_sample": existing_sample}

    # Check optional demo_photos/before.jpg & after.jpg
    demo_before = ROOT_DIR / "demo_photos" / "before.jpg"
    demo_after = ROOT_DIR / "demo_photos" / "after.jpg"
    before_bytes = demo_before.read_bytes() if demo_before.exists() else _make_placeholder_photo("BEFORE REPAIR", (120, 140, 165))
    after_bytes = demo_after.read_bytes() if demo_after.exists() else _make_placeholder_photo("AFTER REPAIR", (46, 138, 90))

    created_cases: list[Case] = []
    rng = random.Random(42)
    for idx, (cat, lang, slug, desc, landmark, dlat, dlng, status, prio, reports) in enumerate(SAMPLE_SPECS):
        area = area_map[slug]
        created_at = now - timedelta(hours=rng.randint(12, 168))
        # Make the Escalated case and one Assigned case clearly overdue
        if status == "Escalated" or idx == 0:
            created_at = now - timedelta(hours=SLA_HOURS[prio] + 18)
        updated_at = created_at + timedelta(hours=2)
        if status == "Waiting for your answer":
            updated_at = now - timedelta(hours=80)  # triggers stale 3-day warning too!

        photo_fn, photo_h = (None, None)
        proof_fn, proof_h = (None, None)
        if idx in (0, 2, 6, 8, 15, 29) or status in ("Awaiting confirmation", "Closed", "Reopened"):
            if idx % 3 == 0:
                photo_fn, photo_h = sanitize_and_save_upload(before_bytes, UPLOAD_DIR)
            if status in ("Awaiting confirmation", "Closed"):
                proof_fn, proof_h = sanitize_and_save_upload(after_bytes, UPLOAD_DIR)

        dept = CATEGORY_TO_DEFAULT_DEPT.get(cat, "Civic Review Desk (Sample)")
        cited_dept_id = {
            "Roads & Pavements (Sample)": "DEPT-1.1",
            "Sanitation & Waste (Sample)": "DEPT-1.2",
            "Street Lighting & Electrical (Sample)": "DEPT-1.3",
            "Stormwater & Drainage (Sample)": "DEPT-1.4",
            "Water Supply (Sample)": "DEPT-1.5",
        }.get(dept, "DEPT-1.6")
        cited_sla_id = {"Critical": "SLA-1.1", "High": "SLA-1.2", "Medium": "SLA-2.1", "Low": "SLA-2.2"}[prio]
        if cat == "drainage" and idx == 10:
            cited_sla_id = "SLA-2.3"  # demonstrates >12 months outdated rule warning!

        is_haz = prio == "Critical"
        c = Case(
            tracking_code=generate_tracking_code(10),
            reporter_citizen_id=demo_cit.id if idx < 5 else None,
            description_clean=desc,
            redacted_types=[],
            language=lang,
            english_summary=f"{cat.replace('_', ' ').title()} reported in {area.name} near {landmark}." if lang == "en" else f"Hindi report: {cat.replace('_', ' ').title()} issue in {area.name}.",
            photo_filename=photo_fn,
            photo_hash=photo_h,
            proof_photo_filename=proof_fn,
            proof_photo_hash=proof_h,
            proof_ai_verdict={"same_place": True, "problem_gone": True, "confidence": 0.86, "advice": "Sample placeholder check: area looks clear. Please confirm.", "fallback": False} if proof_fn else None,
            area_slug=slug,
            landmark=landmark,
            lat=round(area.lat + dlat, 5),
            lng=round(area.lng + dlng, 5),
            has_exact_pin=True,
            category=cat,
            department=dept,
            priority=prio,
            impact_score=min(100, {"Critical": 96, "High": 74, "Medium": 52, "Low": 30}[prio] + (reports - 1) * 10),
            target_date=created_at + timedelta(hours=SLA_HOURS[prio]),
            status=status,
            escalation_level=1 if status in ("Escalated", "Reopened") else 0,
            is_hazard=is_haz,
            confidence=0.88 if not is_haz else 0.91,
            pending_question="Please add a clearer landmark or photo detail so staff can locate this sign." if status == "Waiting for your answer" else None,
            pending_question_key="need_location" if status == "Waiting for your answer" else None,
            awaiting_confirmation_since=(now - timedelta(hours=80)) if status == "Awaiting confirmation" and idx == 15 else ((now - timedelta(hours=10)) if status == "Awaiting confirmation" else None),
            closed_unconfirmed=False,
            cited_sections=[
                {"section_id": cited_dept_id, "source_file": "departments.md", "title": f"Sample routing for {cat}", "last_reviewed": "2026-10-01", "is_outdated": False},
                {"section_id": cited_sla_id, "source_file": "sla_policy.md", "title": f"Sample SLA ({prio})", "last_reviewed": "2025-06-15" if cited_sla_id == "SLA-2.3" else "2026-10-15", "is_outdated": cited_sla_id == "SLA-2.3"},
            ],
            stale_policy_warning=(cited_sla_id == "SLA-2.3"),
            fallback_used=(idx % 9 == 0),
            decision_reason=f"Routed via {cited_dept_id} to {dept}. Priority {prio} via {cited_sla_id} (Sample data).",
            report_count=reports,
            is_sample=True,
            created_at=created_at,
            updated_at=updated_at,
        )
        db.add(c)
        db.commit()
        db.refresh(c)
        created_cases.append(c)

        if idx < 5:
            db.add(Follow(citizen_id=demo_cit.id, case_id=c.id, kind="reported", created_at=created_at))

        db.add(Event(
            case_id=c.id,
            actor="intake",
            action="classify_and_screen",
            tool="sample:seed",
            result=f"category={cat}, priority={prio}",
            reason=c.decision_reason,
            cited_section=cited_dept_id,
            duration_ms=rng.randint(35, 190),
            fallback_flag=c.fallback_used,
            created_at=created_at,
        ))
        if status == "Reopened":
            db.add(Event(
                case_id=c.id,
                actor="citizen",
                action="rejected_fix",
                tool="ui:reopen",
                result="Reopened & escalated",
                reason="Drain still overflows after rain (sample reopened case).",
                cited_section="ESC-1.2",
                created_at=updated_at,
            ))
        db.commit()

    # Mark second Connaught Place pothole as candidate duplicate hint of first
    if len(created_cases) >= 2:
        created_cases[1].duplicate_candidates = [{
            "case_id": created_cases[0].id,
            "tracking_code": created_cases[0].tracking_code,
            "category": "pothole",
            "status": created_cases[0].status,
            "distance_m": 42.0,
            "similarity": 0.89,
            "method": "sample",
            "auto_match": True,
            "summary": created_cases[0].english_summary,
        }]
        db.commit()

    return {"cases_added": len(created_cases)}


if __name__ == "__main__":
    init_db()
    with SessionLocal() as session:
        res = seed_sample_data(session)
        print("Seed completed:", res)
