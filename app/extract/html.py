from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import trafilatura
from bs4 import BeautifulSoup


@dataclass
class HtmlExtraction:
    title: str | None
    text: str
    tables: list[str]
    links: list[str]


def extract_html(content: str, base_url: str) -> HtmlExtraction:
    downloaded = trafilatura.extract(content, include_comments=False, include_tables=False)
    text = downloaded or ""
    soup = BeautifulSoup(content, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else None
    tables = [table.get_text(" ", strip=True) for table in soup.find_all("table")]
    links = [link.get("href") for link in soup.find_all("a") if link.get("href")]
    return HtmlExtraction(title=title, text=text, tables=tables, links=normalize_links(links, base_url))


def normalize_links(links: Iterable[str], base_url: str) -> list[str]:
    from urllib.parse import urljoin

    normalized = []
    for link in links:
        normalized.append(urljoin(base_url, link))
    return normalized
