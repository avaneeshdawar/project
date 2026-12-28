"""LangGraph resolution workflow (StateGraph): proof check -> photo comparison -> await citizen."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.resolution import compare_proof_photos
from app.clock import now_utc
from app.config import UPLOAD_DIR
from app.db import SessionLocal, get_database_url, is_postgres_url, psycopg_conn_string
from app.models import Case, Event


class ResolutionState(TypedDict, total=False):
    case_id: int
    verdict: dict[str, Any]
    status: str
    trace: dict[str, Any]


def _load_bytes(filename: str | None) -> tuple[bytes | None, str | None]:
    if not filename:
        return None, None
    p = UPLOAD_DIR / Path(filename).name
    if not p.exists():
        return None, None
    return p.read_bytes(), ("image/png" if p.suffix.lower() == ".png" else "image/jpeg")


def build_resolution_graph(checkpointer=None):
    def node_compare_proof(state: ResolutionState) -> dict[str, Any]:
        db = SessionLocal()
        try:
            case = db.get(Case, state["case_id"])
            if not case or not case.proof_photo_filename:
                return {"status": "error"}
            before_b, before_m = _load_bytes(case.photo_filename)
            after_b, after_m = _load_bytes(case.proof_photo_filename)
            if not after_b or not after_m:
                return {"status": "error"}
            verdict, trace = compare_proof_photos(
                db,
                category=case.category,
                english_summary=case.english_summary or case.description_clean,
                before_bytes=before_b,
                before_mime=before_m,
                after_bytes=after_b,
                after_mime=after_m,
            )
            case.proof_ai_verdict = verdict
            case.status = "Awaiting confirmation"
            case.awaiting_confirmation_since = now_utc(db)
            case.updated_at = now_utc(db)
            db.add(Event(
                case_id=case.id,
                actor=trace["actor"],
                action=trace["action"],
                tool=trace["tool"],
                result=trace["result"],
                reason=trace["reason"],
                cited_section=trace["cited_section"],
                duration_ms=trace["duration_ms"],
                fallback_flag=bool(trace["fallback_flag"]),
                created_at=now_utc(db),
            ))
            db.commit()
            return {"verdict": verdict, "status": "Awaiting confirmation", "trace": trace}
        finally:
            db.close()

    builder = StateGraph(ResolutionState)
    builder.add_node("compare_proof", node_compare_proof)
    builder.add_edge(START, "compare_proof")
    builder.add_edge("compare_proof", END)
    return builder.compile(checkpointer=checkpointer)


def run_resolution_proof_graph(case_id: int) -> dict[str, Any]:
    initial: ResolutionState = {"case_id": case_id}
    thread_id = f"res-{case_id}-{int(time.time() * 1000)}"
    url = get_database_url()
    if is_postgres_url(url):
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            with PostgresSaver.from_conn_string(psycopg_conn_string(url)) as cp:
                graph = build_resolution_graph(checkpointer=cp)
                return graph.invoke(initial, {"configurable": {"thread_id": thread_id}})
        except Exception as exc:
            print(f"[resolution_graph] PostgresSaver fallback to MemorySaver: {exc}")
    graph = build_resolution_graph(checkpointer=MemorySaver())
    return graph.invoke(initial, {"configurable": {"thread_id": thread_id}})
