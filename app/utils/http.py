from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass, field
from typing import Dict, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.config import DEFAULT_USER_AGENT


@dataclass
class DomainRateLimiter:
    delay_seconds: float = 1.5
    last_request_at: Dict[str, float] = field(default_factory=dict)

    async def wait(self, domain: str) -> None:
        now = time.monotonic()
        last = self.last_request_at.get(domain, 0.0)
        wait_for = self.delay_seconds - (now - last)
        if wait_for > 0:
            await asyncio.sleep(wait_for)
        self.last_request_at[domain] = time.monotonic()


async def fetch_robots(client: httpx.AsyncClient, base_url: str) -> Optional[RobotFileParser]:
    parsed = urlparse(base_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        response = await client.get(robots_url, headers={"User-Agent": DEFAULT_USER_AGENT}, timeout=10.0)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    parser = RobotFileParser()
    parser.parse(response.text.splitlines())
    return parser


def is_allowed_by_robots(parser: Optional[RobotFileParser], url: str) -> bool:
    if parser is None:
        return False
    return parser.can_fetch(DEFAULT_USER_AGENT, url)


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
