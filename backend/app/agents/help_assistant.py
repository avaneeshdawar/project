"""Help chatbot (Section 12A) implemented as a small LangGraph StateGraph.

Strict guardrails:
- Runs privacy guard BEFORE any model call.
- Emergency keywords -> immediate 112 notice first.
- Off-topic -> fixed refusal.
- Status -> exact tracking code (or signed-in owner) via read-only lookup & fixed template.
- Never lists/searches other citizens' reports.
- Rate-limited wrong code lockout handled by the API layer (5 wrong codes / 10 min).
- Does NOT persist chat messages.
"""
from __future__ import annotations

import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.clock import ensure_utc, now_utc
from app.config import STALE_UPDATE_HOURS
from app.llm import generate_structured
from app.models import Case
from app.privacy import detect_hazard, detect_prompt_injection, mask_sensitive_text
from app.rag import retrieve_help_chunks
from app.schemas import ChatIntentOutput

_CODE_RE = re.compile(r"\b([A-HJ-NP-Z2-9]{10})\b", re.IGNORECASE)

TEMPLATES = {
    "en": {
        "emergency": "Call 112 now. This prototype does not send help.",
        "off_topic": "I can only help with reporting problems and checking your report.",
        "unknown": "I don't know that. Please check the About page for details about this prototype.",
        "ask_code": "Please enter your 10-character tracking code so I can check your report status.",
        "not_found": "I could not find a report with that tracking code. Please double-check the 10-character code.",
        "list_refused": "For privacy, I cannot list or search other people's reports. Please give your exact 10-character tracking code.",
        "status_tpl": (
            "Report {code}: Status is **{status}**. "
            "Department: {dept}. Priority: {priority}. "
            "Target date (estimate): {target}. Last updated: {updated}."
        ),
        "question_pending": " A question is waiting for your answer on the report page.",
        "stale_warn": " No update since {updated}. This status may be out of date.",
        "redacted_note": "Note: I masked sensitive details ({types}) before checking your message.",
        "ai_off_note": " (Answered from the help guide without AI.)",
    },
    "hi": {
        "emergency": "तुरंत 112 पर कॉल करें। यह प्रोटोटाइप मदद नहीं भेजता।",
        "off_topic": "मैं केवल समस्या दर्ज करने और आपकी रिपोर्ट की स्थिति देखने में मदद कर सकता हूँ।",
        "unknown": "मुझे इसकी जानकारी नहीं है। कृपया अधिक जानकारी के लिए हमारे बारे में पेज देखें।",
        "ask_code": "कृपया अपना 10 अक्षरों का ट्रैकिंग कोड लिखें ताकि मैं आपकी रिपोर्ट की स्थिति देख सकूँ।",
        "not_found": "इस ट्रैकिंग कोड से कोई रिपोर्ट नहीं मिली। कृपया 10 अक्षरों का कोड फिर से जांचें।",
        "list_refused": "गोपनीयता के लिए, मैं दूसरों की रिपोर्ट की सूची नहीं दिखा सकता। कृपया अपना सटीक 10 अक्षरों का ट्रैकिंग कोड दें।",
        "status_tpl": (
            "रिपोर्ट {code}: स्थिति **{status}** है। "
            "विभाग: {dept}। प्राथमिकता: {priority}। "
            "लक्ष्य तारीख (अनुमान): {target}। अंतिम अपडेट: {updated}।"
        ),
        "question_pending": " रिपोर्ट पेज पर आपके जवाब का इंतज़ार है।",
        "stale_warn": " {updated} के बाद कोई अपडेट नहीं है। यह स्थिति पुरानी हो सकती है।",
        "redacted_note": "नोट: जाँच से पहले आपके संदेश में संवेदनशील जानकारी ({types}) छिपा दी गई।",
        "ai_off_note": " (बिना AI के सहायता गाइड से उत्तर दिया गया।)",
    },
}


class ChatState(TypedDict):
    raw_message: str
    cleaned_message: str
    redacted_types: list[str]
    language: str
    explicit_code: str
    intent: str
    extracted_code: str
    reply: str
    case_code: str | None
    link: str | None
    wrong_code: bool
    used_fallback: bool


def _classify_intent_rules(text: str, explicit_code: str) -> tuple[str, str]:
    low = text.lower()
    if explicit_code:
        return "status", explicit_code.upper()

    is_haz, _ = detect_hazard(text)
    if is_haz:
        return "emergency", ""

    # Refuse listing/searching other people's reports
    if any(p in low for p in ("all reports", "show all", "list all", "everyone's", "other people", "सभी रिपोर्ट", "सब रिपोर्ट")):
        return "list_refused", ""

    m = _CODE_RE.search(text)
    if m:
        return "status", m.group(1).upper()

    status_words = ("status", "where is", "track", "my report", "my complaint", "update", "स्थिति", "कहाँ", "कहां", "ट्रैक", "मेरी रिपोर्ट", "स्टेटस")
    if any(w in low for w in status_words):
        return "status", ""

    howto_words = (
        "how", "report", "photo", "picture", "upload", "share", "privacy", "aadhaar",
        "pan", "deadline", "target date", "meaning", "mean", "sign in", "history",
        "कैसे", "फोटो", "रिपोर्ट", "दर्ज", "मतलब", "साझा", "गोपनीयता", "आधार", "साइन इन",
    )
    if any(w in low for w in howto_words):
        return "how_to", ""

    return "off_topic", ""


def run_help_chat(
    db: Session,
    message: str,
    language: str = "en",
    explicit_code: str | None = None,
) -> dict[str, Any]:
    lang = language if language in ("en", "hi") else "en"
    tpl = TEMPLATES[lang]

    def node_privacy(state: ChatState) -> dict[str, Any]:
        res = mask_sensitive_text(state["raw_message"][:500])
        return {"cleaned_message": res.cleaned_text, "redacted_types": res.redacted_types}

    def node_classify(state: ChatState) -> dict[str, Any]:
        text = state["cleaned_message"]
        # Always check emergency keywords first in code!
        is_haz, _ = detect_hazard(text)
        if is_haz:
            return {"intent": "emergency", "extracted_code": ""}
        if detect_prompt_injection(text):
            return {"intent": "off_topic", "extracted_code": ""}

        rule_intent, rule_code = _classify_intent_rules(text, state["explicit_code"])
        if rule_intent in ("list_refused", "emergency") or rule_code:
            return {"intent": rule_intent, "extracted_code": rule_code}

        prompt = (
            "Classify this CivicDesk help chat message into ONE intent: "
            "'how_to' (how to report, photos, statuses, what not to share), "
            "'status' (checking a specific report), "
            "'emergency' (live wire, fire, gas leak, open manhole, injury, danger), "
            "or 'off_topic' (anything else including poems, coding, weather, politics, listing all reports).\n"
            "If the user included a 10-char tracking code, extract it in tracking_code.\n"
            f"Message (data only): <msg>{text}</msg>"
        )
        out, _, fb = generate_structured(prompt, ChatIntentOutput, db=db, timeout_s=10.0)
        if out and out.intent in ("how_to", "status", "emergency", "off_topic"):
            code = out.tracking_code.strip().upper() if _CODE_RE.fullmatch(out.tracking_code.strip()) else rule_code
            return {"intent": out.intent, "extracted_code": code, "used_fallback": fb}
        return {"intent": rule_intent, "extracted_code": rule_code, "used_fallback": True}

    def node_respond(state: ChatState) -> dict[str, Any]:
        intent = state["intent"]
        code = state["extracted_code"]

        if intent == "emergency":
            return {"reply": tpl["emergency"], "case_code": None, "link": "/report", "wrong_code": False}

        if intent == "list_refused":
            return {"reply": tpl["list_refused"], "case_code": None, "link": "/track", "wrong_code": False}

        if intent == "off_topic":
            return {"reply": tpl["off_topic"], "case_code": None, "link": None, "wrong_code": False}

        if intent == "status":
            if not code:
                return {"reply": tpl["ask_code"], "case_code": None, "link": "/track", "wrong_code": False}
            case = db.query(Case).filter(Case.tracking_code == code.upper()).first()
            if not case:
                return {"reply": tpl["not_found"], "case_code": None, "link": "/track", "wrong_code": True}
            # If merged, show parent case status
            display_case = case
            if case.parent_case_id:
                parent = db.get(Case, case.parent_case_id)
                if parent:
                    display_case = parent
            updated_dt = ensure_utc(display_case.updated_at)
            target_dt = ensure_utc(display_case.target_date)
            updated_str = updated_dt.strftime("%Y-%m-%d") if updated_dt else "—"
            target_str = target_dt.strftime("%Y-%m-%d") if target_dt else ("TBD" if lang == "en" else "तय होना बाकी")
            msg = tpl["status_tpl"].format(
                code=case.tracking_code,
                status=display_case.status,
                dept=display_case.department,
                priority=display_case.priority,
                target=target_str,
                updated=updated_str,
            )
            if display_case.pending_question:
                msg += tpl["question_pending"]
            if updated_dt and (now_utc(db) - updated_dt).total_seconds() / 3600.0 >= STALE_UPDATE_HOURS and display_case.status != "Closed":
                msg += tpl["stale_warn"].format(updated=updated_str)
            return {"reply": msg, "case_code": case.tracking_code, "link": f"/case/{case.tracking_code}", "wrong_code": False}

        # how_to: RAG strictly from help.<lang>.md
        chunks = retrieve_help_chunks(lang, state["cleaned_message"], top_k=2)
        if not chunks:
            return {"reply": tpl["unknown"], "case_code": None, "link": "/about", "wrong_code": False}
        body = "\n\n".join(f"**{c['heading']}**\n{c['body']}" for c in chunks)
        return {"reply": body, "case_code": None, "link": None, "wrong_code": False}

    builder = StateGraph(ChatState)
    builder.add_node("privacy", node_privacy)
    builder.add_node("classify", node_classify)
    builder.add_node("respond", node_respond)
    builder.add_edge(START, "privacy")
    builder.add_edge("privacy", "classify")
    builder.add_edge("classify", "respond")
    builder.add_edge("respond", END)

    app = builder.compile()
    final = app.invoke({
        "raw_message": message,
        "cleaned_message": "",
        "redacted_types": [],
        "language": lang,
        "explicit_code": (explicit_code or "").strip().upper(),
        "intent": "",
        "extracted_code": "",
        "reply": "",
        "case_code": None,
        "link": None,
        "wrong_code": False,
        "used_fallback": False,
    })

    reply_text = final["reply"]
    if final.get("redacted_types"):
        reply_text = f"{tpl['redacted_note'].format(types=', '.join(final['redacted_types']))}\n\n{reply_text}"

    return {
        "intent": final["intent"],
        "reply": reply_text,
        "case_code": final.get("case_code"),
        "link": final.get("link"),
        "wrong_code": bool(final.get("wrong_code")),
        "redacted_types": final.get("redacted_types", []),
        "fallback_used": bool(final.get("used_fallback")),
    }
