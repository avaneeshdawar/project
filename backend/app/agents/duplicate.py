"""Duplicate detection agent: geo distance (<=200m) + embedding cosine similarity (or word overlap)."""
from __future__ import annotations

import math
import re
import time
from typing import Any

from sqlalchemy.orm import Session

from app.config import DUPLICATE_RADIUS_METERS
from app.llm import cosine_similarity, embed_text, is_ai_enabled
from app.models import Case


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _token_overlap(a: str, b: str) -> float:
    ta = set(re.findall(r"[a-z0-9\u0900-\u097f]{3,}", (a or "").lower()))
    tb = set(re.findall(r"[a-z0-9\u0900-\u097f]{3,}", (b or "").lower()))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, len(ta | tb))


def compute_case_embedding(text: str, db: Session | None) -> tuple[list[float] | None, bool]:
    if not is_ai_enabled(db):
        return None, True
    vec = embed_text(text, db=db)
    return vec, (vec is None)


def find_duplicates(
    db: Session,
    *,
    exclude_case_id: int | None,
    category: str,
    english_summary: str,
    lat: float | None,
    lng: float | None,
    has_exact_pin: bool,
    embedding: list[float] | None,
) -> tuple[int | None, list[dict[str, Any]], dict[str, Any]]:
    """Find matching open cases within 200 m.

    Returns (auto_merge_parent_id_or_None, borderline_candidates, trace_dict).
    Rule: Without an exact map pin, NEVER merge automatically.
    """
    t0 = time.perf_counter()
    used_fallback = embedding is None

    if lat is None or lng is None:
        trace = {
            "actor": "duplicate",
            "action": "duplicate_search",
            "tool": "geo+embedding" if not used_fallback else "geo+word_overlap",
            "result": "no_coordinates_skip_merge",
            "reason": "No map coordinates provided; automatic merge disabled.",
            "cited_section": "SLA-2.4",
            "duration_ms": int((time.perf_counter() - t0) * 1000),
            "fallback_flag": used_fallback,
        }
        return None, [], trace

    open_cases = (
        db.query(Case)
        .filter(
            Case.status != "Closed",
            Case.parent_case_id.is_(None),
            Case.lat.is_not(None),
            Case.lng.is_not(None),
        )
        .all()
    )

    candidates: list[dict[str, Any]] = []
    for oc in open_cases:
        if exclude_case_id is not None and oc.id == exclude_case_id:
            continue
        dist = haversine_meters(lat, lng, float(oc.lat), float(oc.lng))
        if dist > DUPLICATE_RADIUS_METERS:
            continue

        if embedding is not None and oc.embedding:
            sim = cosine_similarity(embedding, oc.embedding)
            method = "embedding"
        else:
            sim = _token_overlap(english_summary, oc.english_summary or oc.description_clean)
            method = "word_overlap"
            used_fallback = True

        same_cat = oc.category == category
        if not same_cat and sim < 0.7:
            continue

        # Score thresholds
        auto_threshold = 0.76 if method == "embedding" else 0.25
        borderline_threshold = 0.58 if method == "embedding" else 0.12

        if same_cat and sim >= borderline_threshold:
            candidates.append({
                "case_id": oc.id,
                "tracking_code": oc.tracking_code,
                "category": oc.category,
                "status": oc.status,
                "distance_m": round(dist, 1),
                "similarity": round(sim, 3),
                "method": method,
                "auto_match": bool(has_exact_pin and oc.has_exact_pin and sim >= auto_threshold),
                "summary": (oc.english_summary or "")[:140],
            })

    candidates.sort(key=lambda x: (-float(x["similarity"]), float(x["distance_m"])))

    auto_merge_id: int | None = None
    if has_exact_pin and candidates and candidates[0]["auto_match"]:
        auto_merge_id = int(candidates[0]["case_id"])
        result_str = f"auto_merge -> case_id={auto_merge_id} ({candidates[0]['distance_m']}m, sim={candidates[0]['similarity']})"
        reason = "Same category within 200 m with high similarity and exact pins."
    elif candidates:
        result_str = f"{len(candidates)} borderline candidate(s)"
        reason = (
            "Potential duplicate found, sent for officer decision because exact pin is missing or similarity is borderline."
        )
    else:
        result_str = "no_duplicates_found"
        reason = "No open matching cases within 200 m."

    trace = {
        "actor": "duplicate",
        "action": "duplicate_search",
        "tool": "geo+word_overlap" if used_fallback else "geo+gemini_embedding",
        "result": result_str,
        "reason": reason,
        "cited_section": "SLA-2.4",
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "fallback_flag": used_fallback,
    }
    return auto_merge_id, candidates[:5], trace
