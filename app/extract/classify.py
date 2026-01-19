from __future__ import annotations

import re

DOC_TYPES = [
    "tender",
    "press release",
    "regulation",
    "circular",
    "guidance",
    "announcement",
]


def classify_document(text: str) -> str:
    lower = text.lower()
    if re.search(r"\btender\b|\bprocurement\b", lower):
        return "tender"
    if re.search(r"\bpress release\b|\bnews release\b", lower):
        return "press release"
    if re.search(r"\bregulation\b|\brulemaking\b", lower):
        return "regulation"
    if re.search(r"\bcircular\b", lower):
        return "circular"
    if re.search(r"\bguidance\b", lower):
        return "guidance"
    if re.search(r"\bannouncement\b|\bnotice\b", lower):
        return "announcement"
    return "other"
