from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from bs4 import BeautifulSoup
from dateutil import parser as date_parser


@dataclass
class DateExtraction:
    published_at: Optional[str]
    updated_at: Optional[str]


def extract_dates_from_html(content: str) -> DateExtraction:
    soup = BeautifulSoup(content, "html.parser")
    published = _find_date_in_meta(soup, ["article:published_time", "pubdate", "date"])
    updated = _find_date_in_meta(soup, ["article:modified_time", "lastmod", "updated"])

    if not published:
        published = _find_date_in_text(soup.get_text(" ", strip=True))
    if not updated:
        updated = _find_date_in_text(soup.get_text(" ", strip=True))

    return DateExtraction(
        published_at=_normalize_date(published),
        updated_at=_normalize_date(updated),
    )


def _find_date_in_meta(soup: BeautifulSoup, names: list[str]) -> Optional[str]:
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and tag.get("content"):
            return tag["content"]
    return None


def _find_date_in_text(text: str) -> Optional[str]:
    match = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if match:
        return match.group(1)
    return None


def _normalize_date(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        parsed = date_parser.parse(value)
        return parsed.isoformat()
    except (ValueError, TypeError):
        return None
