"""Chunked passage retrieval over official SDG 12 and Philippine policy files in knowledge/."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge"
STOP_WORDS = {
    "the", "a", "an", "is", "are", "what", "how", "for", "to", "of",
    "in", "and", "i", "me", "can", "about", "do", "does", "my", "it", "our", "we",
    "what", "which", "under", "on", "with", "that", "this",
}
PRIORITY_PHRASES = (
    "ra 9003", "9003", "dao 2023-02", "2023-02", "ra 11898", "11898",
    "epr", "12.2", "12.3", "12.5", "12.6", "segregation", "mrf", "recovery",
)


def _keywords(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP_WORDS


@lru_cache(maxsize=1)
def load_passages() -> tuple[dict, ...]:
    """Load and chunk .pdf, .md, and .txt sources under knowledge/, keeping source/page metadata."""
    passages: list[dict] = []
    if not KNOWLEDGE_DIR.exists():
        return ()

    files = sorted(
        list(KNOWLEDGE_DIR.rglob("*.pdf"))
        + list(KNOWLEDGE_DIR.rglob("*.md"))
        + list(KNOWLEDGE_DIR.rglob("*.txt"))
    )
    for file_path in files:
        if file_path.name.upper() == "SOURCES.MD":
            continue

        rel = file_path.relative_to(KNOWLEDGE_DIR)
        collection = rel.parts[0] if len(rel.parts) > 1 else "general"

        if file_path.suffix.lower() == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(file_path))
            pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
        else:
            pages = [(1, file_path.read_text(encoding="utf-8-sig"))]

        for page_num, raw_text in pages:
            clean = re.sub(r"\s+", " ", raw_text).strip()
            for start in range(0, len(clean), 750):
                snippet = clean[start : start + 900].strip()
                if len(snippet) < 40:
                    continue
                passages.append(
                    {
                        "id": f"{collection}-{len(passages) + 1}",
                        "collection": collection,
                        "source": file_path.name,
                        "page": page_num,
                        "text": snippet,
                    }
                )
    return tuple(passages)


def search_sdg_policy(query: str, collection: str = "all") -> dict:
    """Search official UN SDG 12, Ellen MacArthur, and Philippine RA 9003/11898 passages."""
    q = query.strip()
    if not q:
        raise ValueError("Search query cannot be empty.")

    terms = _keywords(q)
    if not terms:
        return {"matches": [], "count": 0}

    q_lower = q.lower()
    active_phrases = [p for p in PRIORITY_PHRASES if p in q_lower]

    ranked: list[tuple[float, dict]] = []
    for row in load_passages():
        if collection not in ("all", "") and row["collection"] != collection:
            continue
        row_text_lower = row["text"].lower()
        row_terms = _keywords(row["text"]) | _keywords(row["source"])
        overlap = len(terms & row_terms) / len(terms)
        if overlap <= 0:
            continue

        phrase_boost = sum(
            0.35 for phrase in active_phrases
            if phrase in row_text_lower or phrase.replace(" ", "_") in row["source"].lower()
        )
        ranked.append((overlap + phrase_boost, row))

    ranked.sort(key=lambda item: item[0], reverse=True)
    matches = [
        {
            "id": row["id"],
            "source": row["source"],
            "collection": row["collection"],
            "page": row["page"],
            "score": round(score, 3),
            "excerpt": row["text"][:450],
        }
        for score, row in ranked[:4]
    ]
    return {"matches": matches, "count": len(matches)}
