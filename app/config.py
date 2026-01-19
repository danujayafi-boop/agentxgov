from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


ALLOWED_DOMAIN_SUFFIXES = (
    ".gov",
    ".gov.uk",
    ".europa.eu",
    ".gov.ru",
    ".gov.cn",
)

DEFAULT_USER_AGENT = "GovPulseBot/0.1 (+https://example.govpulse.local)"


@dataclass(frozen=True)
class CrawlLimits:
    max_pages_per_domain: int = 50
    depth: int = 2
    allow_subdomains: bool = False


def is_allowed_domain(domain: str, allowed_suffixes: Iterable[str] = ALLOWED_DOMAIN_SUFFIXES) -> bool:
    domain = domain.lower().strip()
    return any(domain == suffix.lstrip(".") or domain.endswith(suffix) for suffix in allowed_suffixes)
