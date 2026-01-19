from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiosqlite
import httpx

from app.config import CrawlLimits, DEFAULT_USER_AGENT, is_allowed_domain
from app.db.database import DB_PATH
from app.extract.classify import classify_document
from app.extract.dates import extract_dates_from_html
from app.extract.html import extract_html
from app.extract.pdf import extract_pdf
from app.utils.http import DomainRateLimiter, compute_sha256, fetch_robots, is_allowed_by_robots

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class CrawlStats:
    fetched: int = 0
    skipped: int = 0
    errors: int = 0


@dataclass
class CrawlJobResult:
    job_id: int
    stats: CrawlStats


async def crawl(seeds: list[str], region: str, limits: CrawlLimits) -> CrawlJobResult:
    now = datetime.now(timezone.utc).isoformat()
    stats = CrawlStats()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO crawl_jobs(created_at, status, seeds, stats) VALUES (?, ?, ?, ?)",
            (now, "running", json.dumps(seeds), json.dumps({})),
        )
        await db.commit()
        async with db.execute("SELECT last_insert_rowid()") as cursor:
            job_id = (await cursor.fetchone())[0]

        async with httpx.AsyncClient(follow_redirects=True) as client:
            limiter = DomainRateLimiter()
            robots_cache: dict[str, Any] = {}
            queue: list[tuple[str, int]] = [(seed, 0) for seed in seeds]
            seen: set[str] = set()
            domain_counts: dict[str, int] = {}

            while queue:
                url, depth = queue.pop(0)
                if url in seen:
                    continue
                seen.add(url)
                parsed = urlparse(url)
                domain = parsed.netloc.lower()

                if not is_allowed_domain(domain):
                    stats.skipped += 1
                    continue

                if depth > limits.depth:
                    continue

                if domain_counts.get(domain, 0) >= limits.max_pages_per_domain:
                    stats.skipped += 1
                    continue

                robots = robots_cache.get(domain)
                if robots is None:
                    robots = await fetch_robots(client, url)
                    robots_cache[domain] = robots

                if not is_allowed_by_robots(robots, url):
                    stats.skipped += 1
                    continue

                await limiter.wait(domain)
                try:
                    response = await client.get(url, headers={"User-Agent": DEFAULT_USER_AGENT}, timeout=20.0)
                except httpx.HTTPError:
                    stats.errors += 1
                    continue

                if response.status_code >= 400:
                    stats.errors += 1
                    continue

                content = response.content
                sha256 = compute_sha256(content)
                fetched_at = datetime.now(timezone.utc).isoformat()
                last_modified = response.headers.get("Last-Modified")
                etag = response.headers.get("ETag")

                raw_path = RAW_DIR / f"{sha256}.bin"
                raw_path.write_bytes(content)

                content_type = response.headers.get("Content-Type", "").split(";")[0]
                text_content = ""
                title = None
                published_at = None
                updated_at = None
                doc_type = "other"

                if "pdf" in content_type or url.lower().endswith(".pdf"):
                    pdf_data = extract_pdf(content)
                    text_content = pdf_data.full_text
                    doc_type = classify_document(text_content)
                else:
                    html_data = extract_html(response.text, url)
                    text_content = "\n".join([html_data.text] + html_data.tables)
                    title = html_data.title
                    dates = extract_dates_from_html(response.text)
                    published_at = dates.published_at
                    updated_at = dates.updated_at
                    doc_type = classify_document(text_content)

                    if depth < limits.depth:
                        for link in html_data.links:
                            link_domain = urlparse(link).netloc.lower()
                            if not link_domain:
                                continue
                            if limits.allow_subdomains:
                                allowed_link = link_domain.endswith(domain)
                            else:
                                allowed_link = link_domain == domain
                            if allowed_link:
                                queue.append((link, depth + 1))

                async with db.execute("SELECT id, sha256, first_seen FROM documents WHERE url = ?", (url,)) as cursor:
                    existing = await cursor.fetchone()
                if existing:
                    doc_id, existing_hash, first_seen = existing
                    if existing_hash != sha256:
                        await db.execute(
                            """
                            UPDATE documents SET
                                content_type = ?, title = ?, doc_type = ?, language = ?,
                                published_at = ?, updated_at = ?, fetched_at = ?, last_seen = ?,
                                last_modified_header = ?, etag = ?, sha256 = ?, raw_path = ?, text_content = ?
                            WHERE id = ?
                            """,
                            (
                                content_type,
                                title,
                                doc_type,
                                response.headers.get("Content-Language"),
                                published_at,
                                updated_at,
                                fetched_at,
                                fetched_at,
                                last_modified,
                                etag,
                                sha256,
                                str(raw_path),
                                text_content,
                                doc_id,
                            ),
                        )
                        await db.execute(
                            "INSERT INTO changes(url, change_type, at) VALUES (?, ?, ?)",
                            (url, "updated", fetched_at),
                        )
                    else:
                        await db.execute(
                            "UPDATE documents SET last_seen = ?, fetched_at = ? WHERE id = ?",
                            (fetched_at, fetched_at, doc_id),
                        )
                else:
                    await db.execute(
                        """
                        INSERT INTO documents(
                            url, domain, region, content_type, title, doc_type, language,
                            published_at, updated_at, fetched_at, first_seen, last_seen,
                            last_modified_header, etag, sha256, raw_path, text_content
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            url,
                            domain,
                            region,
                            content_type,
                            title,
                            doc_type,
                            response.headers.get("Content-Language"),
                            published_at,
                            updated_at,
                            fetched_at,
                            fetched_at,
                            fetched_at,
                            last_modified,
                            etag,
                            sha256,
                            str(raw_path),
                            text_content,
                        ),
                    )
                    await db.execute(
                        "INSERT INTO changes(url, change_type, at) VALUES (?, ?, ?)",
                        (url, "new", fetched_at),
                    )

                await db.commit()
                stats.fetched += 1
                domain_counts[domain] = domain_counts.get(domain, 0) + 1

        await db.execute(
            "UPDATE crawl_jobs SET status = ?, stats = ? WHERE id = ?",
            ("completed", json.dumps(stats.__dict__), job_id),
        )
        await db.commit()

    return CrawlJobResult(job_id=job_id, stats=stats)
