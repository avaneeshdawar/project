"""Evaluation script: 20 labelled made-up complaints (English & Hindi).

Reports category accuracy, department accuracy, duplicate detection accuracy,
and average processing time — both with AI enabled and with fallback rules.
Saves the real results to the `settings` table so /admin displays live numbers.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.intake import _rules_intake, run_intake
from app.agents.routing import run_routing
from app.config import CATEGORY_TO_DEFAULT_DEPT
from app.db import SessionLocal, init_db
from app.llm import is_ai_enabled, set_ai_enabled
from app.models import Setting
from app.rag import index_policy_files

EVAL_CASES = [
    ("Deep pothole on main road outside station", "en", "pothole", "Roads & Pavements (Sample)", False),
    ("Broken asphalt and cracked footpath near park gate", "en", "road_damage", "Roads & Pavements (Sample)", False),
    ("Garbage bin overflowing since three days with bad smell", "en", "garbage", "Sanitation & Waste (Sample)", False),
    ("Construction debris and rubble illegally dumped on roadside", "en", "illegal_dumping", "Sanitation & Waste (Sample)", False),
    ("Streetlight pole not working, entire lane is dark at night", "en", "streetlight", "Street Lighting & Electrical (Sample)", False),
    ("Blocked stormwater drain causing waterlogging after rain", "en", "drainage", "Stormwater & Drainage (Sample)", False),
    ("Water pipeline burst and clean water flooding the street", "en", "water_supply", "Water Supply (Sample)", False),
    ("Live wire sparking and hanging over the footpath", "en", "streetlight", "Street Lighting & Electrical (Sample)", True),
    ("Open manhole cover missing on busy crossing", "en", "drainage", "Stormwater & Drainage (Sample)", True),
    ("Public bench notice board tilted near playground", "en", "other", "Civic Review Desk (Sample)", False),
    ("मुख्य सड़क पर बहुत बड़ा गड्ढा है, गाड़ियां फंस रही हैं", "hi", "pothole", "Roads & Pavements (Sample)", False),
    ("मोहल्ले में कूड़ेदान भर गया है और बदबू आ रही है", "hi", "garbage", "Sanitation & Waste (Sample)", False),
    ("स्ट्रीटलाइट बंद है और रात को अंधेरा रहता है", "hi", "streetlight", "Street Lighting & Electrical (Sample)", False),
    ("नाली जाम है और गंदा पानी सड़क पर भर रहा है", "hi", "drainage", "Stormwater & Drainage (Sample)", False),
    ("पाइपलाइन लीक होने से पीने का पानी बर्बाद हो रहा है", "hi", "water_supply", "Water Supply (Sample)", False),
    ("सड़क टूटी हुई है और फुटपाथ के पत्थर उखड़ गए हैं", "hi", "road_damage", "Roads & Pavements (Sample)", False),
    ("खाली प्लॉट के पास अवैध मलबा फेंका गया है", "hi", "illegal_dumping", "Sanitation & Waste (Sample)", False),
    ("बाज़ार में खुला बिजली का तार लटक रहा है, करंट का खतरा", "hi", "streetlight", "Street Lighting & Electrical (Sample)", True),
    ("Gali mein paani nahi aa raha subah se, tap dry", "hi", "water_supply", "Water Supply (Sample)", False),
    ("Sadak par khula manhole hai, bahut khatra hai", "hi", "drainage", "Stormwater & Drainage (Sample)", True),
]


def _run_suite(db, mode: str) -> dict:
    cat_ok = 0
    dept_ok = 0
    haz_ok = 0
    by_lang: dict[str, dict[str, int]] = {"en": {"total": 0, "cat": 0}, "hi": {"total": 0, "cat": 0}}
    durations: list[int] = []

    for desc, lang, exp_cat, exp_dept, exp_haz in EVAL_CASES:
        t0 = time.perf_counter()
        if mode == "fallback":
            intake = _rules_intake(desc, "connaught-place", "Near Gate", True, lang)
            dept = CATEGORY_TO_DEFAULT_DEPT.get(intake.category, "Civic Review Desk (Sample)")
        else:
            intake, _ = run_intake(desc, "connaught-place", "Near Gate", True, lang, db=db)
            dept, _, _, _ = run_routing(db, intake.category, intake.english_summary, desc)
        ms = int((time.perf_counter() - t0) * 1000)
        durations.append(ms)

        by_lang[lang]["total"] += 1
        if intake.category == exp_cat:
            cat_ok += 1
            by_lang[lang]["cat"] += 1
        if dept == exp_dept:
            dept_ok += 1
        if bool(intake.is_hazard) == exp_haz:
            haz_ok += 1

    n = len(EVAL_CASES)
    return {
        "mode": mode,
        "total": n,
        "category_accuracy": round((cat_ok / n) * 100, 1),
        "department_accuracy": round((dept_ok / n) * 100, 1),
        "hazard_accuracy": round((haz_ok / n) * 100, 1),
        "avg_ms": round(sum(durations) / n, 1),
        "by_language": {
            k: round((v["cat"] / max(1, v["total"])) * 100, 1)
            for k, v in by_lang.items()
        },
    }


def main():
    init_db()
    with SessionLocal() as db:
        index_policy_files(db, compute_embeddings=False)
        was_ai_on = is_ai_enabled(db)

        print("Running fallback rules evaluation (20 cases)...")
        fb_res = _run_suite(db, "fallback")
        print(json.dumps(fb_res, indent=2))

        ai_res = None
        if was_ai_on:
            print("Running live AI evaluation (20 cases)...")
            ai_res = _run_suite(db, "ai")
            print(json.dumps(ai_res, indent=2))
        else:
            print("Skipping live AI eval (GEMINI_API_KEY not set or AI disabled).")

        payload = {"fallback": fb_res, "ai": ai_res}
        row = db.get(Setting, "eval_results_json")
        if row:
            row.value = json.dumps(payload)
        else:
            db.add(Setting(key="eval_results_json", value=json.dumps(payload)))
        db.commit()
        print("Saved real evaluation results to DB settings.")


if __name__ == "__main__":
    main()
