"""LangGraph intake workflow (StateGraph) with PostgreSQL checkpointing.

Graph flow (Section 6):
privacy_guard -> coordinator -> intake -> (missing info: pause & ask citizen)
              -> duplicate -> (auto-merge: merge, re-score, end)
              -> routing -> priority -> (hazard / low confidence / no rule: human review) -> end

State contains only plain JSON-serializable values so PostgresSaver checkpoints
every node cleanly to PostgreSQL.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.coordinator import run_coordinator
from app.agents.duplicate import compute_case_embedding, find_duplicates
from app.agents.intake import run_intake
from app.agents.priority import bump_priority_for_reports, compute_target_date, run_priority
from app.agents.routing import run_routing
from app.clock import now_utc
from app.config import CONFIDENCE_THRESHOLD, UPLOAD_DIR
from app.db import SessionLocal, get_database_url, is_postgres_url, psycopg_conn_string
from app.models import Case, Event
from app.privacy import delete_upload_if_exists, detect_hazard, mask_sensitive_text


class IntakeState(TypedDict, total=False):
    case_id: int
    dry_run: bool
    cleaned_description: str
    redacted_types: list[str]
    language: str
    area_slug: str
    landmark: str
    lat: float | None
    lng: float | None
    has_exact_pin: bool
    photo_filename: str | None
    plan: list[str]
    category: str
    english_summary: str
    is_hazard: bool
    hazard_reason: str
    confidence: float
    missing_info_key: str
    missing_info_question: str
    photo_rejected: bool
    photo_rejection_reason: str
    merged_into_case_id: int | None
    duplicate_candidates: list[dict[str, Any]]
    department: str
    routing_section: dict[str, Any] | None
    needs_review_no_rule: bool
    priority: str
    impact_score: int
    target_date_iso: str | None
    priority_section: dict[str, Any] | None
    stale_policy_warning: bool
    final_status: str
    fallback_used: bool
    traces: list[dict[str, Any]]


def _record_event(db: Session, case_id: int | None, trace: dict[str, Any]) -> None:
    if case_id is None:
        return
    ev = Event(
        case_id=case_id,
        actor=trace.get("actor", "agent"),
        action=trace.get("action", "step"),
        tool=trace.get("tool", ""),
        result=str(trace.get("result", ""))[:1000],
        reason=str(trace.get("reason", ""))[:1000],
        cited_section=trace.get("cited_section"),
        duration_ms=int(trace.get("duration_ms", 0)),
        fallback_flag=bool(trace.get("fallback_flag", False)),
        created_at=now_utc(db),
    )
    db.add(ev)
    db.commit()


def _load_photo_bytes(filename: str | None) -> tuple[bytes | None, str | None]:
    if not filename:
        return None, None
    path = UPLOAD_DIR / Path(filename).name
    if not path.exists():
        return None, None
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return path.read_bytes(), mime


def build_intake_graph(checkpointer=None):
    def node_privacy_guard(state: IntakeState) -> dict[str, Any]:
        t0 = time.perf_counter()
        res = mask_sensitive_text(state.get("cleaned_description", ""))
        trace = {
            "actor": "privacy_guard",
            "action": "mask_pii",
            "tool": "regex+indic_digits",
            "result": f"redacted={res.redacted_types or 'none'}",
            "reason": "Checked for Aadhaar/ID, PAN, phone, email, and medical terms before calling models.",
            "cited_section": "HAZ-1.4",
            "duration_ms": int((time.perf_counter() - t0) * 1000),
            "fallback_flag": False,
        }
        if not state.get("dry_run"):
            db = SessionLocal()
            try:
                c = db.get(Case, state["case_id"])
                if c:
                    c.description_clean = res.cleaned_text
                    if res.redacted_types:
                        merged = sorted(set((c.redacted_types or []) + res.redacted_types))
                        c.redacted_types = merged
                    c.updated_at = now_utc(db)
                    db.commit()
                _record_event(db, state["case_id"], trace)
            finally:
                db.close()
        return {
            "cleaned_description": res.cleaned_text,
            "redacted_types": list(set((state.get("redacted_types") or []) + res.redacted_types)),
            "traces": list(state.get("traces") or []) + [trace],
        }

    def node_coordinator(state: IntakeState) -> dict[str, Any]:
        haz_hint, _ = detect_hazard(state.get("cleaned_description", ""))
        db = SessionLocal()
        try:
            steps, trace = run_coordinator(
                state.get("cleaned_description", ""),
                has_photo=bool(state.get("photo_filename")),
                is_hazard_hint=haz_hint,
                db=db,
            )
            if not state.get("dry_run"):
                _record_event(db, state["case_id"], trace)
        finally:
            db.close()
        return {
            "plan": steps,
            "fallback_used": bool(state.get("fallback_used") or trace.get("fallback_flag")),
            "traces": list(state.get("traces") or []) + [trace],
        }

    def node_intake(state: IntakeState) -> dict[str, Any]:
        photo_bytes, photo_mime = _load_photo_bytes(state.get("photo_filename"))
        db = SessionLocal()
        try:
            out, new_traces = run_intake(
                cleaned_description=state.get("cleaned_description", ""),
                area_slug=state.get("area_slug", "connaught-place"),
                landmark=state.get("landmark", ""),
                has_exact_pin=bool(state.get("has_exact_pin")),
                language=state.get("language", "en"),
                photo_bytes=photo_bytes,
                photo_mime=photo_mime,
                db=db,
            )
            photo_rejected = False
            photo_reason = ""
            if out.contains_id_or_face and state.get("photo_filename"):
                photo_rejected = True
                photo_reason = out.photo_rejection_reason or "Photo appears to contain an ID document or close-up face."
                if not state.get("dry_run"):
                    delete_upload_if_exists(state.get("photo_filename"), UPLOAD_DIR)

            if not state.get("dry_run"):
                c = db.get(Case, state["case_id"])
                if c:
                    c.category = out.category
                    c.english_summary = out.english_summary
                    c.is_hazard = bool(out.is_hazard)
                    c.confidence = float(out.confidence)
                    c.language = out.detected_language if out.detected_language in ("en", "hi") else c.language
                    if photo_rejected:
                        c.photo_filename = None
                        c.photo_hash = None
                    if out.missing_info_key:
                        c.pending_question = out.missing_info_question
                        c.pending_question_key = out.missing_info_key
                        c.status = "Waiting for your answer"
                    else:
                        c.pending_question = None
                        c.pending_question_key = None
                    c.updated_at = now_utc(db)
                    db.commit()
                for tr in new_traces:
                    _record_event(db, state["case_id"], tr)
        finally:
            db.close()

        any_fb = any(t.get("fallback_flag") for t in new_traces)
        return {
            "category": out.category,
            "english_summary": out.english_summary,
            "is_hazard": bool(out.is_hazard),
            "hazard_reason": out.hazard_reason,
            "confidence": float(out.confidence),
            "language": out.detected_language if out.detected_language in ("en", "hi") else state.get("language", "en"),
            "missing_info_key": out.missing_info_key or "",
            "missing_info_question": out.missing_info_question or "",
            "photo_rejected": photo_rejected,
            "photo_rejection_reason": photo_reason,
            "fallback_used": bool(state.get("fallback_used") or any_fb),
            "traces": list(state.get("traces") or []) + new_traces,
        }

    def route_after_intake(state: IntakeState) -> str:
        if state.get("missing_info_key") and not state.get("dry_run"):
            return "pause_for_answer"
        return "duplicate"

    def node_pause(state: IntakeState) -> dict[str, Any]:
        return {"final_status": "Waiting for your answer"}

    def node_duplicate(state: IntakeState) -> dict[str, Any]:
        db = SessionLocal()
        try:
            embed_input = f"{state.get('category', '')} {state.get('english_summary', '')} {state.get('cleaned_description', '')}"
            emb, emb_fb = compute_case_embedding(embed_input, db)
            auto_parent_id, candidates, trace = find_duplicates(
                db,
                exclude_case_id=None if state.get("dry_run") else state.get("case_id"),
                category=state.get("category", "other"),
                english_summary=state.get("english_summary", ""),
                lat=state.get("lat"),
                lng=state.get("lng"),
                has_exact_pin=bool(state.get("has_exact_pin")),
                embedding=emb,
            )

            merged_id = None
            if not state.get("dry_run"):
                c = db.get(Case, state["case_id"])
                if c:
                    c.embedding = emb
                    c.duplicate_candidates = candidates
                    if auto_parent_id is not None:
                        parent = db.get(Case, auto_parent_id)
                        if parent:
                            merged_id = parent.id
                            c.parent_case_id = parent.id
                            c.department = parent.department
                            c.priority = parent.priority
                            c.target_date = parent.target_date
                            c.status = parent.status
                            parent.report_count = int(parent.report_count or 1) + 1
                            new_p, new_score = bump_priority_for_reports(
                                parent.priority, int(parent.impact_score or 45), parent.report_count
                            )
                            if new_p != parent.priority:
                                parent.priority = new_p
                                parent.target_date = compute_target_date(new_p, base_time=parent.created_at, db=db)
                            parent.impact_score = new_score
                            parent.updated_at = now_utc(db)
                            c.impact_score = new_score
                            c.priority = new_p
                            c.updated_at = now_utc(db)
                            db.add(Event(
                                case_id=parent.id,
                                actor="duplicate",
                                action="merged_duplicate_report",
                                tool=trace["tool"],
                                result=f"report_count={parent.report_count}, priority={parent.priority}, impact={parent.impact_score}",
                                reason=f"Merged duplicate report {c.tracking_code} within 200 m.",
                                cited_section="SLA-2.4",
                                duration_ms=trace["duration_ms"],
                                fallback_flag=bool(trace["fallback_flag"]),
                                created_at=now_utc(db),
                            ))
                    db.commit()
                _record_event(db, state["case_id"], trace)
        finally:
            db.close()

        return {
            "merged_into_case_id": merged_id,
            "duplicate_candidates": candidates,
            "fallback_used": bool(state.get("fallback_used") or emb_fb or trace.get("fallback_flag")),
            "traces": list(state.get("traces") or []) + [trace],
        }

    def route_after_duplicate(state: IntakeState) -> str:
        if state.get("merged_into_case_id") and not state.get("dry_run"):
            return "end_merged"
        return "routing"

    def node_routing(state: IntakeState) -> dict[str, Any]:
        db = SessionLocal()
        try:
            dept, cited, needs_review, trace = run_routing(
                db,
                category=state.get("category", "other"),
                english_summary=state.get("english_summary", ""),
                cleaned_description=state.get("cleaned_description", ""),
            )
            if not state.get("dry_run"):
                c = db.get(Case, state["case_id"])
                if c:
                    c.department = dept
                    sections = list(c.cited_sections or [])
                    if cited and not any(s.get("section_id") == cited["section_id"] for s in sections):
                        sections.append(cited)
                    c.cited_sections = sections
                    c.stale_policy_warning = bool(c.stale_policy_warning or (cited and cited.get("is_outdated")))
                    c.updated_at = now_utc(db)
                    db.commit()
                _record_event(db, state["case_id"], trace)
        finally:
            db.close()

        return {
            "department": dept,
            "routing_section": cited,
            "needs_review_no_rule": needs_review,
            "stale_policy_warning": bool(state.get("stale_policy_warning") or (cited and cited.get("is_outdated"))),
            "fallback_used": bool(state.get("fallback_used") or trace.get("fallback_flag")),
            "traces": list(state.get("traces") or []) + [trace],
        }

    def node_priority(state: IntakeState) -> dict[str, Any]:
        db = SessionLocal()
        try:
            prio, score, target, cited, outdated, trace = run_priority(
                db,
                category=state.get("category", "other"),
                english_summary=state.get("english_summary", ""),
                cleaned_description=state.get("cleaned_description", ""),
                is_hazard=bool(state.get("is_hazard")),
                report_count=1,
            )
            is_low_conf = float(state.get("confidence", 0.0)) < CONFIDENCE_THRESHOLD
            needs_human = (
                bool(state.get("is_hazard"))
                or is_low_conf
                or bool(state.get("needs_review_no_rule"))
                or cited is None
                or bool(state.get("photo_rejected"))
            )
            final_status = "Needs review" if needs_human else "Assigned"
            decision_reason = trace.get("reason", "")
            if state.get("routing_section"):
                decision_reason = f"Routed via {state['routing_section']['section_id']} to {state.get('department')}. " + decision_reason

            if not state.get("dry_run"):
                c = db.get(Case, state["case_id"])
                if c:
                    c.priority = prio
                    c.impact_score = score
                    c.target_date = target
                    c.status = final_status
                    c.fallback_used = bool(state.get("fallback_used") or trace.get("fallback_flag"))
                    c.decision_reason = decision_reason
                    sections = list(c.cited_sections or [])
                    if cited and not any(s.get("section_id") == cited["section_id"] for s in sections):
                        sections.append(cited)
                    c.cited_sections = sections
                    c.stale_policy_warning = bool(c.stale_policy_warning or outdated)
                    c.updated_at = now_utc(db)
                    db.commit()
                _record_event(db, state["case_id"], trace)
        finally:
            db.close()

        return {
            "priority": prio,
            "impact_score": score,
            "target_date_iso": target.isoformat() if target else None,
            "priority_section": cited,
            "stale_policy_warning": bool(state.get("stale_policy_warning") or outdated),
            "final_status": final_status,
            "fallback_used": bool(state.get("fallback_used") or trace.get("fallback_flag")),
            "traces": list(state.get("traces") or []) + [trace],
        }

    builder = StateGraph(IntakeState)
    builder.add_node("privacy_guard", node_privacy_guard)
    builder.add_node("coordinator", node_coordinator)
    builder.add_node("intake", node_intake)
    builder.add_node("pause_for_answer", node_pause)
    builder.add_node("duplicate", node_duplicate)
    builder.add_node("routing", node_routing)
    builder.add_node("priority", node_priority)

    builder.add_edge(START, "privacy_guard")
    builder.add_edge("privacy_guard", "coordinator")
    builder.add_edge("coordinator", "intake")
    builder.add_conditional_edges(
        "intake",
        route_after_intake,
        {"pause_for_answer": "pause_for_answer", "duplicate": "duplicate"},
    )
    builder.add_edge("pause_for_answer", END)
    builder.add_conditional_edges(
        "duplicate",
        route_after_duplicate,
        {"end_merged": END, "routing": "routing"},
    )
    builder.add_edge("routing", "priority")
    builder.add_edge("priority", END)

    return builder.compile(checkpointer=checkpointer)


def run_intake_graph_for_case(case_id: int) -> dict[str, Any]:
    """Execute the full intake graph for a persisted case (saving checkpoints to PostgreSQL)."""
    db = SessionLocal()
    try:
        case = db.get(Case, case_id)
        if not case:
            return {"error": "case_not_found"}
        initial: IntakeState = {
            "case_id": case.id,
            "dry_run": False,
            "cleaned_description": case.description_clean,
            "redacted_types": list(case.redacted_types or []),
            "language": case.language,
            "area_slug": case.area_slug,
            "landmark": case.landmark,
            "lat": case.lat,
            "lng": case.lng,
            "has_exact_pin": bool(case.has_exact_pin),
            "photo_filename": case.photo_filename,
            "fallback_used": False,
            "traces": [],
        }
        thread_id = f"intake-{case.tracking_code}-{int(time.time() * 1000)}"
    finally:
        db.close()

    url = get_database_url()
    if is_postgres_url(url):
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            with PostgresSaver.from_conn_string(psycopg_conn_string(url)) as cp:
                graph = build_intake_graph(checkpointer=cp)
                return graph.invoke(initial, {"configurable": {"thread_id": thread_id}})
        except Exception as exc:
            print(f"[intake_graph] PostgresSaver fallback to MemorySaver: {exc}")

    graph = build_intake_graph(checkpointer=MemorySaver())
    return graph.invoke(initial, {"configurable": {"thread_id": thread_id}})


def run_intake_graph_dry_run(
    description: str,
    language: str = "en",
    area_slug: str = "connaught-place",
    landmark: str = "",
    lat: float | None = None,
    lng: float | None = None,
    photo_filename: str | None = None,
) -> dict[str, Any]:
    """Run the intake workflow WITHOUT saving any case or event (for Admin Agent Lab)."""
    initial: IntakeState = {
        "case_id": -1,
        "dry_run": True,
        "cleaned_description": description,
        "redacted_types": [],
        "language": language,
        "area_slug": area_slug,
        "landmark": landmark,
        "lat": lat,
        "lng": lng,
        "has_exact_pin": lat is not None and lng is not None,
        "photo_filename": photo_filename,
        "fallback_used": False,
        "traces": [],
    }
    graph = build_intake_graph(checkpointer=MemorySaver())
    return graph.invoke(initial, {"configurable": {"thread_id": f"lab-{int(time.time() * 1000)}"}})
