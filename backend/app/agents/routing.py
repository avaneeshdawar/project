"""Routing agent (RAG): selects a department from the fixed list with a validated citation."""
from __future__ import annotations

import time
from typing import Any

from sqlalchemy.orm import Session

from app.config import CATEGORY_TO_DEFAULT_DEPT, DEPARTMENTS
from app.llm import generate_structured
from app.rag import retrieve_policy_sections, validate_citation
from app.schemas import RoutingOutput


def run_routing(
    db: Session,
    category: str,
    english_summary: str,
    cleaned_description: str,
) -> tuple[str, dict[str, Any] | None, bool, dict[str, Any]]:
    """Route complaint to a sample department using RAG.

    Returns (department, cited_section_dict_or_None, needs_review_no_rule, trace).
    """
    t0 = time.perf_counter()
    query = f"{category.replace('_', ' ')} {english_summary} {cleaned_description[:200]}"
    retrieved, rag_fallback = retrieve_policy_sections(db, query, top_k=3, source_files=["departments.md"])

    if not retrieved:
        # Strict rule: never guess without a supporting policy section!
        trace = {
            "actor": "routing",
            "action": "route_department",
            "tool": "rag:departments.md",
            "result": "no_relevant_rule -> needs_review",
            "reason": "No matching department policy section was found. Sent to human review.",
            "cited_section": None,
            "duration_ms": int((time.perf_counter() - t0) * 1000),
            "fallback_flag": True,
        }
        return "Civic Review Desk (Sample)", None, True, trace

    context_block = "\n\n".join(
        f"[{s['section_id']}] {s['title']}\n{s['content']}" for s in retrieved
    )
    prompt = (
        "Choose the correct department for this civic complaint strictly from the fixed list below "
        "and cite ONE exact section ID from the retrieved policy sections.\n"
        f"Allowed departments ONLY: {DEPARTMENTS}.\n"
        f"Category: {category}\n"
        f"Summary: {english_summary}\n\n"
        f"RETRIEVED POLICY SECTIONS:\n{context_block}"
    )

    out, model_used, llm_fallback = generate_structured(prompt, RoutingOutput, db=db, timeout_s=15.0)
    used_fallback = rag_fallback or llm_fallback

    cited = None
    dept = None
    reason = ""
    if out and out.department in DEPARTMENTS:
        cited = validate_citation(out.cited_section, retrieved)
        if cited is not None:
            dept = out.department
            reason = out.reason[:260]
            tool_name = model_used
        else:
            # Code rejects hallucinated citation!
            used_fallback = True
            tool_name = "rules:citation_guard"
            reason = f"Model citation '{out.cited_section}' was not in retrieved sections; fell back to top retrieved rule."
    else:
        tool_name = "rules:routing"
        reason = "Assigned using policy keyword retrieval and category table (fallback)."

    if dept is None:
        dept = CATEGORY_TO_DEFAULT_DEPT.get(category, "Civic Review Desk (Sample)")
        # Pick best matching section from retrieved that matches dept or category
        for sec in retrieved:
            if dept.split("(")[0].strip().lower() in sec["content"].lower() or category in sec["content"].lower():
                cited = sec
                break
        if cited is None:
            cited = retrieved[0]

    needs_review = cited is None or dept == "Civic Review Desk (Sample)"
    trace = {
        "actor": "routing",
        "action": "route_department",
        "tool": tool_name,
        "result": f"{dept} (cited {cited['section_id'] if cited else 'none'})",
        "reason": reason,
        "cited_section": cited["section_id"] if cited else None,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "fallback_flag": used_fallback,
    }
    return dept, cited, needs_review, trace
