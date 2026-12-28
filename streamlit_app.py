"""CivicDesk — Streamlit Community Cloud deployment entrypoint.

Note: The primary full-stack React + FastAPI app lives in `frontend/` and `backend/`.
Because Streamlit Community Cloud runs Python apps directly (no Node/Vite build),
this entrypoint exposes the complete CivicDesk workflow — privacy guard, LangGraph
agents, RAG policy citations, proof-of-fix verification, guarded help chatbot,
EN/HI language switch, Officer Control Room, and Admin Demo Tools — by calling
the exact same `backend/app/*` modules directly.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

# ---------------------------------------------------------------------------
# 1. Bootstrap paths & Streamlit Secrets BEFORE importing backend config/db
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    for key in (
        "DATABASE_URL",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "GEMINI_STRONG_MODEL",
        "GEMINI_EMBED_MODEL",
        "SECRET_KEY",
        "ADMIN_PASSWORD",
        "OFFICER_PASSWORD",
        "DEMO_MODE",
        "MY_CITY",
        "LANGUAGES",
    ):
        if key in st.secrets and key not in os.environ:
            os.environ[key] = str(st.secrets[key])
except Exception:
    pass

# Default to a local SQLite database if DATABASE_URL isn't configured (e.g. fresh Streamlit Cloud deploy)
_configured_db = os.environ.get("DATABASE_URL", "")
if not _configured_db or "YOUR_PASSWORD" in _configured_db:
    _local_db = ROOT_DIR / "civicdesk_streamlit.db"
    os.environ["DATABASE_URL_OVERRIDE"] = f"sqlite:///{_local_db.as_posix()}"

# Safe fallback passwords only for local/unconfigured Streamlit preview
if not os.environ.get("ADMIN_PASSWORD"):
    os.environ.setdefault("ADMIN_PASSWORD", "civicdesk-admin")
if not os.environ.get("OFFICER_PASSWORD"):
    os.environ.setdefault("OFFICER_PASSWORD", "civicdesk-officer")

from app.agents.duplicate import haversine_meters
from app.agents.help_assistant import run_help_chat
from app.agents.priority import bump_priority_for_reports, compute_target_date
from app.agents.resolution import can_close_unconfirmed, escalate_case, run_overdue_check
from app.api.serializers import is_overdue, is_stale
from app.clock import advance_hours, ensure_utc, get_offset_hours, now_utc
from app.config import (
    CATEGORIES,
    CITY_CENTER,
    DEPARTMENTS,
    DUPLICATE_RADIUS_METERS,
    PRIORITIES,
    SAMPLE_AREAS,
    UPLOAD_DIR,
    settings,
)
from app.db import SessionLocal, init_db
from app.graphs.intake_graph import run_intake_graph_dry_run, run_intake_graph_for_case
from app.graphs.resolution_graph import run_resolution_proof_graph
from app.llm import get_model_call_stats, is_ai_enabled, set_ai_enabled
from app.models import Area, Case, Event, PolicySection, User
from app.privacy import delete_upload_if_exists, image_hashes_match, mask_contact, mask_sensitive_text, sanitize_and_save_upload
from app.rag import is_section_outdated
from app.security import csv_safe_cell, generate_tracking_code, hash_password, verify_password
from seed import seed_sample_data

# Ensure DB + 40 Delhi sample cases are initialized once per process
@st.cache_resource
def _bootstrap() -> bool:
    init_db()
    with SessionLocal() as db:
        seed_sample_data(db)
        # Ensure staff demo accounts exist in the Streamlit DB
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
    return True


_bootstrap()

# ---------------------------------------------------------------------------
# 2. Page Config, Styling & Lightweight EN/HI Text Table
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CivicDesk — Municipal Grievance Operations (Sample Prototype)",
    page_icon="🛣️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .stApp { background-color: #EEF1F4; color: #1B2632; }
      .cd-banner {
        background: #1B2632; color: #FFFFFF; padding: 14px 18px;
        border-radius: 12px; border-left: 6px solid #FFC21A; margin-bottom: 14px;
      }
      .cd-badge {
        display: inline-block; background: #FFC21A; color: #1B2632;
        font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 6px;
        margin-left: 8px;
      }
      .cd-emergency {
        background: #D7373F; color: #FFFFFF; padding: 10px 14px;
        border-radius: 10px; font-weight: 600; font-size: 13px; margin: 8px 0;
      }
      .cd-road {
        background: #1B2632; color: #FFFFFF; padding: 14px 18px;
        border-radius: 12px; margin: 10px 0;
        font-size: 13px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
      }
      .cd-stop { padding: 4px 10px; border-radius: 999px; background: #2B3B4C; color: #CBD5E1; }
      .cd-stop-done { background: #1E8A5A; color: #FFFFFF; font-weight: 700; }
      .cd-stop-now { background: #FFC21A; color: #1B2632; font-weight: 700; }
      .cd-footer {
        margin-top: 28px; padding: 12px 16px; border-radius: 10px;
        background: #1B2632; color: #E2E8F0; font-size: 12px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

TXT = {
    "en": {
        "tagline": "Report city problems in seconds. Track every step until they are actually fixed.",
        "emergency": "If anyone is in danger, call 112 now. This prototype does not send help.",
        "footer": "Student prototype. Not a government service and not approved by any government body. In an emergency, call 112. Map credits: OpenFreeMap / OpenStreetMap / Carto.",
        "nav_home": "🏠 Home Map",
        "nav_report": "📝 Report Problem",
        "nav_track": "🔎 Track & Confirm",
        "nav_chat": "💬 Help Assistant",
        "nav_staff": "🛡️ Officer & Admin",
        "open": "Open issues",
        "fixed": "Fixed",
        "overdue": "Overdue",
        "hazard": "Hazard alerts",
    },
    "hi": {
        "tagline": "कुछ ही सेकंड में शहर की समस्याएं दर्ज करें। ठीक होने की पुष्टि तक हर कदम ट्रैक करें।",
        "emergency": "यदि कोई खतरे में है, तो तुरंत 112 पर कॉल करें। यह प्रोटोटाइप मदद नहीं भेजता।",
        "footer": "छात्र प्रोटोटाइप। यह कोई सरकारी सेवा नहीं है और किसी सरकारी निकाय द्वारा अनुमोदित नहीं है। आपात स्थिति में 112 पर कॉल करें।",
        "nav_home": "🏠 होम मैप",
        "nav_report": "📝 समस्या दर्ज करें",
        "nav_track": "🔎 ट्रैक और पुष्टि",
        "nav_chat": "💬 सहायता चैटबॉट",
        "nav_staff": "🛡️ ऑफिसर और एडमिन",
        "open": "खुली शिकायतें",
        "fixed": "ठीक हुईं",
        "overdue": "विलंबित",
        "hazard": "खतरा अलर्ट",
    },
}

PRIORITY_RGBA = {
    "Critical": [215, 55, 63, 230],
    "High": [232, 113, 10, 220],
    "Medium": [255, 194, 26, 220],
    "Low": [100, 116, 139, 210],
}


def render_road_timeline(status: str) -> None:
    steps = ["Received", "Assigned", "In progress", "Awaiting confirmation", "Closed"]
    active = steps.index(status) if status in steps else (2 if status in ("Reopened", "Escalated") else 0)
    chips = []
    for i, s in enumerate(steps):
        cls = "cd-stop-done" if (i < active or status == "Closed") else ("cd-stop-now" if i == active else "cd-stop")
        chips.append(f'<span class="cd-stop {cls}">{"✓ " if i < active else ""}{s}</span>')
    extra = f'<span class="cd-stop" style="background:#D7373F;color:#fff;font-weight:700;">⚠ {status}</span>' if status in ("Needs review", "Waiting for your answer", "Reopened", "Escalated") else ""
    st.markdown(f'<div class="cd-road">{" <span style=color:#FFC21A>⇢</span> ".join(chips)} {extra}</div>', unsafe_allow_html=True)


def render_delhi_map(cases: list[Case], round_coords: bool = True) -> None:
    rows = []
    for c in cases:
        if c.lat is None or c.lng is None:
            continue
        lat = round(float(c.lat), 3) if round_coords else float(c.lat)
        lng = round(float(c.lng), 3) if round_coords else float(c.lng)
        color = [30, 138, 90, 220] if c.status == "Closed" else PRIORITY_RGBA.get(c.priority, [100, 116, 139, 210])
        rows.append({
            "lat": lat,
            "lng": lng,
            "category": c.category.replace("_", " ").title(),
            "priority": c.priority,
            "status": c.status,
            "area": c.area_slug,
            "reports": int(c.report_count or 1),
            "color": color,
            "radius": 110 + min(220, int(c.report_count or 1) * 45),
        })
    if not rows:
        st.info("No mapped issues match the selected filters.")
        return
    df = pd.DataFrame(rows)
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lng, lat]",
        get_color="color",
        get_radius="radius",
        pickable=True,
        stroked=True,
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1.5,
    )
    view = pdk.ViewState(latitude=CITY_CENTER["lat"], longitude=CITY_CENTER["lng"], zoom=10.8, pitch=0)
    st.pydeck_chart(
        pdk.Deck(
            layers=[layer],
            initial_view_state=view,
            map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
            tooltip={"text": "{category}\nPriority: {priority}\nStatus: {status}\nReports: {reports}\nArea: {area}"},
        ),
        width="stretch",
    )


# ---------------------------------------------------------------------------
# 3. Sidebar Navigation & Language Switcher
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🛣️ CivicDesk")
    lang = st.radio("Language / भाषा", ["en", "hi"], format_func=lambda x: "English" if x == "en" else "हिंदी (Hindi)", horizontal=True)
    T = TXT[lang]
    page = st.radio(
        "Navigate",
        [T["nav_home"], T["nav_report"], T["nav_track"], T["nav_chat"], T["nav_staff"]],
        label_visibility="collapsed",
    )
    with SessionLocal() as _db:
        ai_on = is_ai_enabled(_db)
        offset_h = get_offset_hours(_db)
    st.divider()
    st.caption(f"City: **{CITY_CENTER['name']}** (Sample data)")
    st.caption(f"AI Status: **{'ON (Gemini)' if ai_on else 'Fallback Rules'}**")
    if offset_h > 0:
        st.caption(f"Demo clock offset: **+{int(offset_h)}h**")
    if not settings.GEMINI_API_KEY:
        st.info("Running in **fallback rules mode** (add `GEMINI_API_KEY` in Streamlit Secrets to enable live Gemini).")

st.markdown(
    f'<div class="cd-banner"><strong style="font-size:20px;">CivicDesk</strong>'
    f'<span class="cd-badge">SAMPLE PROTOTYPE</span>'
    f'<div style="font-size:13px;color:#CBD5E1;margin-top:4px;">{T["tagline"]}</div></div>',
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 4. Page Views
# ---------------------------------------------------------------------------
if page == T["nav_home"]:
    with SessionLocal() as db:
        now = now_utc(db)
        all_cases = db.query(Case).filter(Case.parent_case_id.is_(None)).all()
        open_c = [c for c in all_cases if c.status != "Closed"]
        fixed_c = [c for c in all_cases if c.status == "Closed"]
        overdue_c = [c for c in open_c if is_overdue(c, now)]
        hazard_c = [c for c in open_c if c.is_hazard]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(T["open"], len(open_c))
    c2.metric(T["fixed"], len(fixed_c))
    c3.metric(T["overdue"], len(overdue_c))
    c4.metric(T["hazard"], len(hazard_c))

    f1, f2 = st.columns(2)
    cat_filter = f1.selectbox("Category filter", ["All"] + CATEGORIES)
    status_filter = f2.selectbox("Status filter", ["Open only", "All", "Closed", "Escalated", "Needs review"])

    shown = all_cases
    if cat_filter != "All":
        shown = [c for c in shown if c.category == cat_filter]
    if status_filter == "Open only":
        shown = [c for c in shown if c.status != "Closed"]
    elif status_filter != "All":
        shown = [c for c in shown if c.status == status_filter]

    render_delhi_map(shown, round_coords=True)
    st.caption("Public map locations are rounded to 3 decimals (~100 m) for privacy. Colours: Red=Critical, Orange=High, Yellow=Medium, Slate=Low, Green=Fixed.")

    with st.expander("How CivicDesk works (3 steps)", expanded=True):
        s1, s2, s3 = st.columns(3)
        s1.markdown("**1. You report**\n\nDrop a pin/area, write in English or Hindi, and attach a photo. Sensitive IDs, phones, emails, and medical terms are masked before saving.")
        s2.markdown("**2. Agents route it**\n\nA LangGraph workflow checks 200 m duplicates, cites sample policies (RAG), sets a code-table SLA target date, and flags hazards for human review.")
        s3.markdown("**3. You confirm the fix**\n\nOfficers cannot silently close a case. They upload an 'after' photo (checked by perceptual hash), and you confirm or reopen.")


elif page == T["nav_report"]:
    st.subheader("Report a civic problem" if lang == "en" else "नागरिक समस्या दर्ज करें")
    st.caption("Do NOT enter Aadhaar, PAN, home address, phone, email, or medical details. Automatic privacy masking runs before saving or calling AI.")

    area_options = {a["slug"]: (a["name_hi"] if lang == "hi" else a["name"]) for a in SAMPLE_AREAS}
    with st.form("report_form"):
        col1, col2 = st.columns(2)
        area_slug = col1.selectbox("Area (Sample)", list(area_options.keys()), format_func=lambda k: area_options[k])
        landmark = col2.text_input("Nearby landmark", placeholder="e.g., Outside metro gate 2")
        desc = st.text_area("Describe the problem (English, Hindi, or Hinglish)", height=110)
        area_obj = next(a for a in SAMPLE_AREAS if a["slug"] == area_slug)
        pin_col1, pin_col2 = st.columns(2)
        use_exact = st.checkbox("Include exact coordinates (enables automatic 200 m duplicate merging)", value=True)
        lat_val = pin_col1.number_input("Latitude", value=float(area_obj["lat"]), format="%.5f")
        lng_val = pin_col2.number_input("Longitude", value=float(area_obj["lng"]), format="%.5f")
        photo_file = st.file_uploader("Optional photo (JPG/PNG, max 5 MB — EXIF stripped)", type=["jpg", "jpeg", "png"])
        submitted = st.form_submit_button("Send report", type="primary")

    if submitted:
        if len(desc.strip()) < 3:
            st.error("Please enter a short description of the issue.")
        else:
            masked = mask_sensitive_text(desc.strip())
            clean_landmark = mask_sensitive_text(landmark.strip()[:200]).cleaned_text if landmark.strip() else ""
            photo_fn, photo_h = (None, None)
            if photo_file is not None:
                try:
                    photo_fn, photo_h = sanitize_and_save_upload(photo_file.getvalue(), UPLOAD_DIR)
                except ValueError as exc:
                    st.error(str(exc))
                    st.stop()

            with SessionLocal() as db:
                now = now_utc(db)
                code = generate_tracking_code(10)
                case = Case(
                    tracking_code=code,
                    description_clean=masked.cleaned_text,
                    redacted_types=masked.redacted_types,
                    language=lang,
                    photo_filename=photo_fn,
                    photo_hash=photo_h,
                    area_slug=area_slug,
                    landmark=clean_landmark,
                    lat=float(lat_val) if use_exact else float(area_obj["lat"]),
                    lng=float(lng_val) if use_exact else float(area_obj["lng"]),
                    has_exact_pin=use_exact,
                    status="Received",
                    created_at=now,
                    updated_at=now,
                )
                db.add(case)
                db.commit()
                db.refresh(case)
                case_id = case.id

            with st.spinner("Running LangGraph intake workflow..."):
                res = run_intake_graph_for_case(case_id)

            with SessionLocal() as db:
                case = db.get(Case, case_id)
                events = db.query(Event).filter(Event.case_id == case_id).order_by(Event.created_at.asc()).all()
                st.success(f"Report saved! Tracking code: **`{case.tracking_code}`**")
                if masked.redacted_types:
                    st.warning(f"Privacy guard masked before saving: **{', '.join(masked.redacted_types)}**")
                if case.is_hazard:
                    st.markdown(f'<div class="cd-emergency">⚠️ {T["emergency"]}</div>', unsafe_allow_html=True)
                if case.parent_case_id:
                    parent = db.get(Case, case.parent_case_id)
                    st.info(f"Duplicate detected within 200 m and merged into **`{parent.tracking_code}`** (report count now **{parent.report_count}**, priority **{parent.priority}**).")

                render_road_timeline(case.status)
                st.write(f"**Category:** `{case.category}` | **Department:** {case.department} | **Priority:** `{case.priority}` | **Impact:** `{case.impact_score}`")
                if case.pending_question:
                    st.warning(f"Follow-up question: {case.pending_question} (Answer on the Track page.)")
                st.markdown("**Live agent trace**")
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Actor": e.actor,
                            "Action": e.action,
                            "Tool": e.tool + (" (fallback)" if e.fallback_flag else ""),
                            "Rule": e.cited_section or "—",
                            "Reason": e.reason,
                            "ms": e.duration_ms,
                        }
                        for e in events
                    ]),
                    width="stretch",
                    hide_index=True,
                )


elif page == T["nav_track"]:
    st.subheader("Track complaint & confirm fix" if lang == "en" else "शिकायत ट्रैक करें और पुष्टि करें")
    code_input = st.text_input("Enter 10-character tracking code", max_chars=16).strip().upper()

    with SessionLocal() as db:
        sample_codes = [c.tracking_code for c in db.query(Case).filter(Case.parent_case_id.is_(None)).order_by(Case.created_at.desc()).limit(5).all()]
    st.caption("Sample codes to try: " + " · ".join(f"`{c}`" for c in sample_codes))

    if code_input:
        with SessionLocal() as db:
            case = db.query(Case).filter(Case.tracking_code == code_input).first()
            if not case:
                st.error("No report found with that tracking code.")
            else:
                display = db.get(Case, case.parent_case_id) if case.parent_case_id else case
                now = now_utc(db)
                if display.is_hazard:
                    st.markdown(f'<div class="cd-emergency">⚠️ {T["emergency"]}</div>', unsafe_allow_html=True)
                if case.parent_case_id:
                    st.info(f"Merged into shared issue **`{display.tracking_code}`** ({display.report_count} reports).")
                if is_stale(display, now):
                    st.warning(f"No update since {ensure_utc(display.updated_at).strftime('%Y-%m-%d')}. This status may be out of date.")
                if display.stale_policy_warning:
                    st.warning("This cited policy rule may be outdated (last reviewed over 12 months ago).")
                if display.closed_unconfirmed:
                    st.info(f"Closed (unconfirmed after 72h wait): {display.close_reason}")

                render_road_timeline(display.status)
                st.write(f"**Department:** {display.department}  \n**Priority:** {display.priority} (Impact {display.impact_score})  \n**Reports:** {display.report_count}  \n**Target date (estimate):** {ensure_utc(display.target_date).strftime('%Y-%m-%d %H:%M UTC') if display.target_date else 'TBD'}  \n**Last updated:** {ensure_utc(display.updated_at).strftime('%Y-%m-%d %H:%M UTC')}")

                # Before/after photos + citizen confirmation
                if display.photo_filename or display.proof_photo_filename:
                    pc1, pc2 = st.columns(2)
                    if display.photo_filename and (UPLOAD_DIR / display.photo_filename).exists():
                        pc1.image(str(UPLOAD_DIR / display.photo_filename), caption="Before")
                    if display.proof_photo_filename and (UPLOAD_DIR / display.proof_photo_filename).exists():
                        pc2.image(str(UPLOAD_DIR / display.proof_photo_filename), caption="After (Proof of fix)")
                if display.proof_ai_verdict:
                    st.caption(f"AI comparison (advice only): {display.proof_ai_verdict.get('advice', '')}")

                if display.status == "Awaiting confirmation":
                    b1, b2 = st.columns(2)
                    if b1.button("✅ Yes, it's fixed", type="primary"):
                        display.status = "Closed"
                        display.closed_unconfirmed = False
                        display.close_reason = "Confirmed fixed by citizen."
                        display.updated_at = now_utc(db)
                        db.add(Event(case_id=display.id, actor="citizen", action="confirmed_fixed", tool="streamlit", result="Closed", reason="Citizen confirmed fix.", cited_section="ESC-1.3", created_at=now_utc(db)))
                        db.commit()
                        st.rerun()
                    if b2.button("❌ No, still broken"):
                        display.status = "Reopened"
                        display.awaiting_confirmation_since = None
                        display.updated_at = now_utc(db)
                        db.add(Event(case_id=display.id, actor="citizen", action="rejected_fix", tool="streamlit", result="Reopened", reason="Citizen reported issue still broken.", cited_section="ESC-1.2", created_at=now_utc(db)))
                        escalate_case(db, display, reason="Reopened because citizen clicked 'No, still broken'.", actor="resolution")
                        db.commit()
                        st.rerun()

                if display.pending_question:
                    st.warning(f"Question waiting: **{display.pending_question}**")
                    ans = st.text_input("Your answer")
                    if st.button("Send answer") and ans.strip():
                        masked = mask_sensitive_text(ans.strip())
                        display.landmark = f"{display.landmark} {masked.cleaned_text}".strip()[:200]
                        display.pending_question = None
                        display.pending_question_key = None
                        display.status = "Received"
                        display.updated_at = now_utc(db)
                        db.commit()
                        run_intake_graph_for_case(display.id)
                        st.rerun()

                events = db.query(Event).filter(Event.case_id == display.id).order_by(Event.created_at.asc()).all()
                with st.expander("Why this decision? (Audit trace & cited rules)"):
                    st.write(display.decision_reason or display.english_summary)
                    if display.cited_sections:
                        st.json(display.cited_sections)
                    for e in events:
                        st.markdown(f"- **{e.actor}** · `{e.action}` (`{e.tool}`{', fallback' if e.fallback_flag else ''}) — {e.reason} {f'`[{e.cited_section}]`' if e.cited_section else ''}")


elif page == T["nav_chat"]:
    st.subheader("CivicDesk Help Assistant" if lang == "en" else "CivicDesk सहायता चैटबॉट")
    st.caption("Chats stay in this browser session only and are never saved. Ask how to report, what photo to add, or paste a 10-character tracking code.")

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    q1, q2, q3 = st.columns(3)
    quick = None
    if q1.button("How do I report?"):
        quick = "How do I report?"
    if q2.button("What photo should I add?"):
        quick = "What photo should I add?"
    if q3.button("Try emergency: live wire"):
        quick = "live wire"

    for role, text in st.session_state["chat_history"]:
        with st.chat_message(role):
            st.markdown(text)

    user_msg = st.chat_input("Ask how to report or paste your 10-char code...") or quick
    if user_msg:
        st.session_state["chat_history"].append(("user", user_msg))
        with SessionLocal() as db:
            res = run_help_chat(db, user_msg[:500], language=lang)
        st.session_state["chat_history"].append(("assistant", res["reply"]))
        st.rerun()


elif page == T["nav_staff"]:
    st.subheader("Officer Control Room & Admin Tools")
    if "staff_user" not in st.session_state:
        with st.form("staff_login"):
            u = st.text_input("Username (`admin` or `officer`)")
            p = st.text_input("Password", type="password")
            ok = st.form_submit_button("Log in", type="primary")
        st.caption("Use the `ADMIN_PASSWORD` / `OFFICER_PASSWORD` set in Streamlit Secrets (defaults to `civicdesk-admin` / `civicdesk-officer` if unset).")
        if ok:
            with SessionLocal() as db:
                user = db.query(User).filter(User.username == u.strip()).first()
                if user and user.active and verify_password(p, user.password_hash):
                    st.session_state["staff_user"] = {"username": user.username, "role": user.role, "department": user.department}
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
    else:
        staff = st.session_state["staff_user"]
        hdr1, hdr2 = st.columns([4, 1])
        hdr1.success(f"Signed in as **{staff['username']}** (`{staff['role']}`)")
        if hdr2.button("Log out"):
            del st.session_state["staff_user"]
            st.rerun()

        tab_names = ["Priority Queue", "Proof & Actions"]
        if staff["role"] == "admin":
            tab_names += ["Dashboard", "Demo Tools", "Agent Lab", "Audit Log"]
        tabs = st.tabs(tab_names)

        with tabs[0]:
            with SessionLocal() as db:
                now = now_utc(db)
                q = db.query(Case).filter(Case.parent_case_id.is_(None))
                if staff["role"] != "admin" and staff.get("department"):
                    q = q.filter(Case.department == staff["department"])
                cases = q.order_by(Case.impact_score.desc(), Case.updated_at.desc()).all()
                if st.button("Run overdue check"):
                    res = run_overdue_check(db, actor=staff["username"])
                    st.info(f"Checked {res['checked']} open cases · escalated {res['escalated']}.")
                    st.rerun()
                st.dataframe(
                    pd.DataFrame([
                        {
                            "ID": c.id,
                            "Code": c.tracking_code,
                            "Category": c.category,
                            "Dept": c.department,
                            "Priority": c.priority,
                            "Impact": c.impact_score,
                            "Status": c.status,
                            "Reports": c.report_count,
                            "Overdue": is_overdue(c, now),
                            "Hazard": c.is_hazard,
                        }
                        for c in cases
                    ]),
                    width="stretch",
                    hide_index=True,
                )
                render_delhi_map(cases, round_coords=False)

        with tabs[1]:
            with SessionLocal() as db:
                cases = db.query(Case).filter(Case.parent_case_id.is_(None)).order_by(Case.impact_score.desc()).all()
                sel = st.selectbox("Select case", cases, format_func=lambda c: f"{c.tracking_code} — {c.category} ({c.priority}, {c.status})")
                if sel:
                    st.write(f"**Summary:** {sel.english_summary or sel.description_clean}")
                    st.write(f"**Status:** `{sel.status}` | **Dept:** {sel.department} | **Esc Level:** {sel.escalation_level}")
                    a1, a2, a3 = st.columns(3)
                    if a1.button("Approve & Assign"):
                        sel.status = "Assigned"; sel.updated_at = now_utc(db)
                        db.add(Event(case_id=sel.id, actor=staff["username"], action="approve_triage", tool="streamlit", result="Assigned", reason="Approved by staff.", created_at=now_utc(db)))
                        db.commit(); st.rerun()
                    if a2.button("Start work"):
                        sel.status = "In progress"; sel.updated_at = now_utc(db)
                        db.add(Event(case_id=sel.id, actor=staff["username"], action="start_work", tool="streamlit", result="In progress", reason="Work started.", created_at=now_utc(db)))
                        db.commit(); st.rerun()
                    if a3.button("Escalate +1"):
                        escalate_case(db, sel, reason="Manual escalation from Streamlit control room.", actor=staff["username"])
                        db.commit(); st.rerun()

                    st.markdown("**Upload Proof of Fix ('after' photo)**")
                    proof = st.file_uploader("After photo (JPG/PNG — rejected if hash matches 'before')", type=["jpg", "jpeg", "png"], key="proof_up")
                    if proof and st.button("Upload proof"):
                        try:
                            fn, ph = sanitize_and_save_upload(proof.getvalue(), UPLOAD_DIR)
                        except ValueError as exc:
                            st.error(str(exc))
                        else:
                            if sel.photo_hash and image_hashes_match(sel.photo_hash, ph):
                                delete_upload_if_exists(fn, UPLOAD_DIR)
                                st.error("Rejected: this 'after' photo matches the original 'before' photo hash.")
                            else:
                                sel.proof_photo_filename = fn
                                sel.proof_photo_hash = ph
                                sel.status = "Awaiting confirmation"
                                sel.awaiting_confirmation_since = now_utc(db)
                                sel.updated_at = now_utc(db)
                                db.add(Event(case_id=sel.id, actor=staff["username"], action="upload_proof", tool="streamlit", result="Awaiting confirmation", reason="Proof photo uploaded.", cited_section="ESC-1.3", created_at=now_utc(db)))
                                db.commit()
                                run_resolution_proof_graph(sel.id)
                                st.success("Proof uploaded! Now awaiting citizen confirmation.")
                                st.rerun()

                    allowed_u, waited_h = can_close_unconfirmed(sel, db)
                    if allowed_u:
                        reason = st.text_input("Unconfirmed close reason (min 8 chars)")
                        if st.button("Close without confirmation") and len(reason.strip()) >= 8:
                            sel.status = "Closed"; sel.closed_unconfirmed = True; sel.close_reason = reason.strip()
                            sel.updated_at = now_utc(db)
                            db.commit(); st.rerun()

        if staff["role"] == "admin":
            with tabs[2]:
                with SessionLocal() as db:
                    cases = db.query(Case).filter(Case.parent_case_id.is_(None)).all()
                    st.bar_chart(pd.Series([c.category for c in cases]).value_counts(), height=260)
                    st.bar_chart(pd.Series([c.status for c in cases]).value_counts(), height=260)
                    stats = get_model_call_stats(db)
                    st.markdown("**Model calls counter**")
                    st.json(stats if stats else {"note": "No live model calls yet."})

            with tabs[3]:
                with SessionLocal() as db:
                    d1, d2, d3 = st.columns(3)
                    if d1.button("Skip ahead +24 hours"):
                        off = advance_hours(db, 24.0)
                        st.success(f"Demo clock offset now +{int(off)}h")
                    if d2.button("Toggle AI on/off"):
                        cur = is_ai_enabled(db)
                        set_ai_enabled(db, not cur)
                        st.info(f"AI toggled to {'ON' if not cur else 'OFF'}")
                        st.rerun()
                    if d3.button("Run overdue check", key="demo_oc"):
                        r = run_overdue_check(db, actor="admin_demo")
                        st.success(f"Escalated {r['escalated']} overdue cases.")

            with tabs[4]:
                lab_text = st.text_area("Dry-run complaint text (saves nothing)", "Live wire sparking near bus stop. My Aadhaar is 1234 5678 9012.")
                if st.button("Run agents (dry run)"):
                    out = run_intake_graph_dry_run(lab_text, language="en", landmark="Main Gate")
                    st.json({k: v for k, v in out.items() if k != "traces"})
                    st.dataframe(pd.DataFrame(out.get("traces", [])), width="stretch", hide_index=True)

            with tabs[5]:
                with SessionLocal() as db:
                    evs = db.query(Event).order_by(Event.created_at.desc()).limit(100).all()
                    df_ev = pd.DataFrame([
                        {
                            "Time": ensure_utc(e.created_at).strftime("%Y-%m-%d %H:%M") if e.created_at else "",
                            "Actor": csv_safe_cell(e.actor),
                            "Action": csv_safe_cell(e.action),
                            "Tool": csv_safe_cell(e.tool),
                            "Rule": csv_safe_cell(e.cited_section or "—"),
                            "Reason": csv_safe_cell(e.reason),
                        }
                        for e in evs
                    ])
                    st.dataframe(df_ev, width="stretch", hide_index=True)
                    st.download_button("Export CSV (formula-safe)", df_ev.to_csv(index=False).encode("utf-8"), "civicdesk_audit.csv", "text/csv")

st.markdown(f'<div class="cd-footer">{T["footer"]}</div>', unsafe_allow_html=True)
