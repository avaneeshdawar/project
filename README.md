# CivicDesk — Agentic Civic Grievance Operations System

> **Student prototype.** Not a government service and not approved by any government body. All departments, policies, areas, and sample complaints are made up for demonstration. **In an emergency, call 112.**

> **Data notice:** The free Google Gemini API tier may use submitted prompts and data to improve Google's services. Use made-up test data only — never real names, phone numbers, Aadhaar/PAN IDs, or private photos.

---

## 1. Problem Statement (Smart Cities / GovTech)

Municipal bodies receive civic complaints about potholes, garbage collection, streetlights, drainage, water supply, road damage, and illegal dumping. Reports are often duplicated, routed incorrectly, delayed, or closed without a real fix.

**CivicDesk** is an agentic AI-powered grievance operations prototype centered on **Delhi** (English & Hindi) that manages complaints from submission through verified resolution — prioritizing urgent hazards, preventing silent closures, and keeping every automated decision explainable and auditable.

---

## 2. Architecture

```mermaid
flowchart TD
    Citizen["Citizen UI (React + Vite + MapLibre)"] --> API["FastAPI Backend + slowapi"]
    Staff["Officer / Admin UI (Dark Control Room)"] --> API
    API --> Privacy["privacy.py (Mask PII, Indic digits, EXIF strip)"]
    Privacy --> IntakeGraph["LangGraph Intake StateGraph"]
    IntakeGraph --> Coordinator["Coordinator (validates plan)"]
    Coordinator --> Intake["Intake Agent (text + vision + 2nd opinion)"]
    Intake --> Missing{Missing info?}
    Missing -- Yes --> Pause["Pause: Waiting for your answer"]
    Missing -- No --> Dup["Duplicate Agent (200 m + embeddings/overlap)"]
    Dup -- Match + exact pin --> Merge["Merge + raise report count & impact"]
    Dup -- Distinct / borderline --> Route["Routing Agent (RAG: departments.md)"]
    Route --> Prio["Priority & SLA Agent (RAG + code SLA table)"]
    Prio --> Gate{Hazard / low conf / no rule?}
    Gate -- Yes --> Review["Needs review (Human oversight)"]
    Gate -- No --> Assigned["Assigned to Sample Dept"]

    Staff --> Proof["Upload After Photo (pHash reject if same)"]
    Proof --> ResGraph["LangGraph Resolution StateGraph"]
    ResGraph --> Compare["Proof Comparison (advice only)"]
    Compare --> Await["Awaiting confirmation"]
    Await --> CitizenConfirm{Citizen confirms?}
    CitizenConfirm -- Yes --> Closed["Closed"]
    CitizenConfirm -- No --> Reopen["Reopened + Escalated"]
    API --> PG[("PostgreSQL 16+ (ORM + JSON embeddings + LangGraph PostgresSaver)")]
```

### Agents, tools, and shared state
| Agent | Purpose | Tools / Models | Shared State / Validation |
|---|---|---|---|
| **Privacy guard** | Masks Aadhaar-like 12-digit IDs (including Indic digits), PAN, phones, emails, and medical terms before saving or calling AI | Regex + Unicode digit normalizer + Pillow EXIF strip | Discards raw text; tells citizen what was masked |
| **Coordinator** | Creates a short plan from allowed steps | `gemini-3.5-flash-lite` (fallback: deterministic plan) | Code always enforces mandatory steps |
| **Intake** | Classifies category, writes PII-free English summary, flags hazards, rejects ID/face photos | `gemini-3.5-flash-lite` (2nd opinion: `gemini-3.8-flash` if conf < 0.7; fallback: en/hi/Hinglish keywords) | Strict Pydantic JSON; prompt-injection safe |
| **Duplicate** | Finds open matching cases within 200 m | Haversine + `gemini-embedding-2` cosine similarity (fallback: word overlap) | Never auto-merges without exact map pin |
| **Routing (RAG)** | Picks department from fixed list with citation | `departments.md` RAG + `gemini-3.5-flash-lite` | Code rejects citations outside retrieved top-3 |
| **Priority & SLA (RAG)** | Assigns Critical/High/Medium/Low & impact score | `sla_policy.md` / `hazards.md` RAG + fixed `SLA_HOURS` table | Target dates computed in code, never by AI |
| **Resolution (RAG)** | Compares before/after proof photos & escalates overdue/reopened cases | `gemini-3.8-flash` → `gemini-3.5-flash-lite` → manual | Advice only; never auto-closes |
| **Help Assistant** | Citizen chatbot (how-to & status lookup only) | LangGraph graph + `help.<lang>.md` RAG + read-only lookup | Emergency 112 first; off-topic refused; 5 wrong codes lockout |

---

## 3. Pages

**Public (light theme):**
`/` Home · `/report` Report · `/track` Track · `/case/:code` Status · `/issues` Nearby issues · `/about` About & privacy

**Citizen profile (passwordless, device-bound cookie):**
`/signin` Sign in · `/profile` My profile · `/me` My dashboard (locality counts, chart, map, complaint history)

**Staff (dark slate control room):**
`/login` Staff login · `/officer` Control room · `/officer/cases/:id` Case review

**Admin:**
`/admin` Dashboard (heatmap, charts, metrics, eval results) · `/admin/demo` Demo tools · `/admin/lab` Agent lab · `/admin/policies` Policies & charter upload · `/admin/staff` Staff management · `/admin/audit` Audit log & safe CSV export

---

## 4. Setup & Run

Prerequisites: **Python 3.12**, **Node.js (LTS)**, **Git**, **PostgreSQL 16+**.

1. Copy `.env.example` to `.env` and fill in `DATABASE_URL`, `SECRET_KEY`, `ADMIN_PASSWORD`, `OFFICER_PASSWORD`, and optional `GEMINI_API_KEY`.
2. One-command setup (creates venv, installs Python & npm packages, seeds 40 Delhi sample cases):
   ```bash
   npm run setup
   ```
3. Start FastAPI (`:8000`) and Vite (`:5173`) together:
   ```bash
   npm run dev
   ```
4. Checks and evaluation:
   ```bash
   npm run check   # pytest + frontend production build
   npm run eval    # 20 labelled EN/HI cases (fallback & live AI)
   ```

**Staff usernames** (passwords come from `.env`):
- `admin` — full access including demo tools, policies, staff, audit log
- `officer` — demo duty officer (sees all departments)

---

## 5. Evaluation Results (Real Measured Outputs)

**Fallback rules (`20` labelled EN/HI cases, run via `backend/eval.py`):**
| Mode | Total | Category | Department | Hazard | Avg time | EN | HI |
|---|---|---|---|---|---|---|---|
| `fallback` | 20 | **100.0%** | **100.0%** | **100.0%** | **0.8 ms** | 100.0% | 100.0% |

**Live Gemini check (this session):**
- `gemini-3.5-flash-lite`: **Connected** — single live `run_intake` call returned `pothole`, `hazard=False`, `fallback=False` in **8,106 ms**.
- `gemini-embedding-2`: **Connected** (**768 dims**).
- `gemini-3.8-flash`: valid model ID, returned temporary `503 UNAVAILABLE` high-demand spike during check (fallback chain engaged cleanly).

Run `npm run eval` anytime to execute the full 20-case live AI suite (~3–4 min depending on Gemini latency) and save the results to `/admin`.

---

## 6. 3-Minute Demo Script

1. **Home (`/`)**: Show the live Delhi map, open/fixed counts, and floating panel.
2. **Demo tools (`/admin/demo`)**: Run **System check**, then click:
   - *Report pothole* → note category, department, target date, and cited rule.
   - *Report it again* → merged automatically within 200 m; report count & impact rise.
   - *Report in Hindi (live wire)* → Critical, hazard flagged, 112 notice shown in Hindi.
   - *Text with fake Aadhaar* → masked before saving.
   - *Try to trick the AI* → prompt injection ignored; zero cases closed.
3. **Proof of fix (`/officer/cases/:id` → `/case/:code`)**:
   - Upload the **same** before photo as proof → rejected by perceptual hash.
   - Upload a **different** after photo → citizen sees the draggable before/after slider.
   - Click **No, still broken** → reopened and escalated by 1 level.
4. **Demo clock**: In `/admin/demo`, click **Skip ahead 24 hours** (3×) and **Run overdue check** to demonstrate escalations and unconfirmed closure gating.
5. **Help chatbot**: Click **Help** on any public page — ask `"live wire"` (112 message), `"Show all reports"` (refused), or paste a tracking code (template status reply).
6. **Language switch**: Toggle **हिंदी / English** in the header across public pages.

---

## 7. Safety, Privacy & Limitations

- **Not official:** Every page footer carries the student prototype and 112 emergency disclaimer. Departments and policies are marked `SAMPLE`.
- **Privacy:** `privacy.py` masks Aadhaar-like 12-digit numbers (including Devanagari/Indic digits), PAN, phone numbers, emails, and medical terms before saving or calling AI. Public map coordinates are rounded to 3 decimals (~100 m). Images are re-saved with Pillow to strip EXIF metadata.
- **No OTP verification:** Citizen profiles are bound to a long-lived HttpOnly device cookie **plus** phone/email. Typing someone else's number on another device opens a blank profile. A real service would verify with an OTP.
- **Translations:** Hindi UI translations and templates are machine-assisted until reviewed by a fluent speaker.
- **Security:** `bcrypt` password hashes, signed `HttpOnly` `SameSite=Strict` cookies, server-side RBAC, formula-safe CSV export, no `dangerouslySetInnerHTML`, random 10-character tracking codes.
- **Credits:** Map tiles and data by **OpenFreeMap**, **OpenMapTiles**, and **OpenStreetMap** contributors.
