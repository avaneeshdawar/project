"""RAG indexing, heading chunking, embedding/keyword retrieval, and citation validation."""
from __future__ import annotations

import io
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.clock import now_utc
from app.config import KNOWLEDGE_DIR, STALE_POLICY_DAYS
from app.llm import cosine_similarity, embed_text, is_ai_enabled
from app.models import PolicySection

POLICY_FILES = ["departments.md", "sla_policy.md", "escalation.md", "hazards.md"]

_HEADING_RE = re.compile(r"^##\s+([A-Z]+-[0-9.]+)\s+(.+)$")
_REVIEWED_RE = re.compile(r"^Last reviewed:\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE | re.MULTILINE)


def _tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[\w\u0900-\u097F]{2,}", (text or "").lower()) if len(w) >= 2}


def parse_policy_markdown(path: Path) -> list[dict[str, Any]]:
    """Split a policy markdown file by `## SECTION_ID Title` headings."""
    raw = path.read_text(encoding="utf-8")
    sections: list[dict[str, Any]] = []
    cur_id: str | None = None
    cur_title: str = ""
    cur_lines: list[str] = []

    def flush():
        if not cur_id:
            return
        body = "\n".join(cur_lines).strip()
        m = _REVIEWED_RE.search(body)
        if m:
            try:
                reviewed = date.fromisoformat(m.group(1))
            except ValueError:
                reviewed = date.today()
        else:
            reviewed = date.today()
        sections.append({
            "section_id": cur_id,
            "source_file": path.name,
            "title": cur_title.strip(),
            "content": body,
            "last_reviewed": reviewed,
            "is_sample": True,
        })

    for line in raw.splitlines():
        hm = _HEADING_RE.match(line.strip())
        if hm:
            flush()
            cur_id = hm.group(1).strip()
            cur_title = hm.group(2).strip()
            cur_lines = []
        elif cur_id is not None:
            cur_lines.append(line)
    flush()
    return sections


def parse_uploaded_charter(filename: str, data: bytes) -> list[dict[str, Any]]:
    """Extract text from uploaded PDF or TXT/MD citizen charter and split into sections."""
    low = filename.lower()
    if low.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        text = "\n\n".join((p.extract_text() or "") for p in reader.pages)
    else:
        text = data.decode("utf-8", errors="replace")

    text = text.strip()
    if not text:
        raise ValueError("Uploaded charter contains no readable text.")

    slug = re.sub(r"[^A-Z0-9]+", "", Path(filename).stem.upper())[:6] or "CHR"
    chunks = [c.strip() for c in re.split(r"\n{2,}|(?=^##\s)", text, flags=re.MULTILINE) if len(c.strip()) > 30]
    sections: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks[:30], start=1):
        lines = chunk.splitlines()
        title = lines[0].lstrip("#").strip()[:120] or f"Charter Section {idx}"
        sections.append({
            "section_id": f"{slug}-{idx}",
            "source_file": f"uploaded:{Path(filename).name}",
            "title": title,
            "content": chunk[:4000],
            "last_reviewed": date.today(),
            "is_sample": True,
        })
    return sections


def index_policy_files(db: Session, compute_embeddings: bool = True) -> dict[str, int]:
    """Load/update all markdown policy files in backend/knowledge into policy_sections."""
    added = 0
    updated = 0
    embedded = 0
    ai_on = compute_embeddings and is_ai_enabled(db)

    for fname in POLICY_FILES:
        path = KNOWLEDGE_DIR / fname
        if not path.exists():
            continue
        for sec in parse_policy_markdown(path):
            existing = db.query(PolicySection).filter(PolicySection.section_id == sec["section_id"]).first()
            emb = None
            if ai_on and (existing is None or existing.embedding is None or existing.content != sec["content"]):
                emb = embed_text(f"{sec['section_id']} {sec['title']}\n{sec['content']}", db=db)
                if emb:
                    embedded += 1

            if existing:
                existing.title = sec["title"]
                existing.content = sec["content"]
                existing.source_file = sec["source_file"]
                existing.last_reviewed = sec["last_reviewed"]
                if emb is not None:
                    existing.embedding = emb
                updated += 1
            else:
                db.add(PolicySection(
                    section_id=sec["section_id"],
                    source_file=sec["source_file"],
                    title=sec["title"],
                    content=sec["content"],
                    last_reviewed=sec["last_reviewed"],
                    is_sample=True,
                    embedding=emb,
                ))
                added += 1
    db.commit()
    return {"added": added, "updated": updated, "embedded": embedded}


def rebuild_policy_embeddings(db: Session) -> dict[str, int]:
    """Re-index policy files and recompute embeddings for every section."""
    index_policy_files(db, compute_embeddings=False)
    sections = db.query(PolicySection).all()
    embedded = 0
    if is_ai_enabled(db):
        for sec in sections:
            vec = embed_text(f"{sec.section_id} {sec.title}\n{sec.content}", db=db)
            if vec:
                sec.embedding = vec
                embedded += 1
        db.commit()
    return {"total": len(sections), "embedded": embedded}


def is_section_outdated(sec: PolicySection, db: Session | None = None) -> bool:
    today = now_utc(db).date()
    return (today - sec.last_reviewed) > timedelta(days=STALE_POLICY_DAYS)


def retrieve_policy_sections(
    db: Session,
    query: str,
    top_k: int = 3,
    source_files: list[str] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """Retrieve top_k relevant policy sections using embeddings or keyword overlap.

    Returns (sections_list, used_fallback_keyword_search).
    """
    q = db.query(PolicySection)
    if source_files:
        q = q.filter(PolicySection.source_file.in_(source_files))
    all_secs = q.all()
    if not all_secs:
        return [], True

    query_vec = embed_text(query, db=db) if is_ai_enabled(db) else None
    used_fallback = query_vec is None or not any(s.embedding for s in all_secs)

    scored: list[tuple[float, PolicySection]] = []
    if not used_fallback and query_vec is not None:
        for sec in all_secs:
            score = cosine_similarity(query_vec, sec.embedding) if sec.embedding else 0.0
            scored.append((score, sec))
    else:
        q_tokens = _tokenize(query)
        for sec in all_secs:
            s_tokens = _tokenize(f"{sec.section_id} {sec.title} {sec.content}")
            overlap = len(q_tokens & s_tokens)
            # Light boost for direct category/id mention
            score = overlap / max(1, len(q_tokens))
            scored.append((score, sec))

    scored.sort(key=lambda x: x[0], reverse=True)
    # Require a minimal relevance threshold for keyword search to avoid junk citations
    results: list[dict[str, Any]] = []
    for score, sec in scored[:top_k]:
        if used_fallback and score <= 0.0:
            continue
        results.append({
            "section_id": sec.section_id,
            "source_file": sec.source_file,
            "title": sec.title,
            "content": sec.content,
            "last_reviewed": sec.last_reviewed.isoformat(),
            "is_outdated": is_section_outdated(sec, db),
            "score": round(float(score), 4),
        })
    return results, used_fallback


def validate_citation(cited_id: str | None, retrieved: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Strictly verify the agent's cited section ID is inside the retrieved set."""
    if not cited_id:
        return None
    target = cited_id.strip().upper()
    for sec in retrieved:
        if sec["section_id"].upper() == target:
            return sec
    return None


def retrieve_help_chunks(lang: str, query: str, top_k: int = 2) -> list[dict[str, str]]:
    """Retrieve relevant answer sections from backend/knowledge/help.<lang>.md."""
    safe_lang = lang if lang in ("en", "hi") else "en"
    path = KNOWLEDGE_DIR / f"help.{safe_lang}.md"
    if not path.exists():
        path = KNOWLEDGE_DIR / "help.en.md"
    raw = path.read_text(encoding="utf-8")

    chunks: list[dict[str, str]] = []
    cur_heading = ""
    cur_lines: list[str] = []
    for line in raw.splitlines():
        if line.startswith("## "):
            if cur_heading and cur_lines:
                chunks.append({"heading": cur_heading, "body": "\n".join(cur_lines).strip()})
            cur_heading = line[3:].strip()
            cur_lines = []
        elif cur_heading:
            cur_lines.append(line)
    if cur_heading and cur_lines:
        chunks.append({"heading": cur_heading, "body": "\n".join(cur_lines).strip()})

    q_tokens = _tokenize(query)
    scored: list[tuple[float, dict[str, str]]] = []
    for ch in chunks:
        c_tokens = _tokenize(f"{ch['heading']} {ch['body']}")
        overlap = len(q_tokens & c_tokens)
        scored.append((overlap, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [ch for score, ch in scored[:top_k] if score > 0]
