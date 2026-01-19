from __future__ import annotations

import re


def build_snippet(text: str, query: str, window: int = 240) -> str | None:
    if not text:
        return None
    query_terms = [term.lower() for term in re.findall(r"\w+", query) if term]
    if not query_terms:
        return text[:window] + ("..." if len(text) > window else "")
    lower = text.lower()
    for term in query_terms:
        idx = lower.find(term)
        if idx != -1:
            start = max(idx - window // 2, 0)
            end = min(idx + window // 2, len(text))
            snippet = text[start:end].strip()
            return snippet
    return None
