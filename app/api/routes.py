from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import aiosqlite
from fastapi import APIRouter, HTTPException, Query

from app.api.schemas import (
    AnswerRequest,
    AnswerResponse,
    ChangesResponse,
    CrawlRequest,
    CrawlResponse,
    DocumentResponse,
    EvidenceItem,
    HealthResponse,
    LatestResponse,
    SearchResponse,
)
from app.config import CrawlLimits, is_allowed_domain
from app.crawler.crawler import crawl
from app.db.database import DB_PATH
from app.utils.search import build_snippet

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(timestamp=datetime.now(timezone.utc).isoformat())


@router.post("/crawl", response_model=CrawlResponse)
async def start_crawl(payload: CrawlRequest) -> CrawlResponse:
    for seed in payload.seeds:
        domain = urlparse(seed).netloc.lower()
        if not domain or not is_allowed_domain(domain):
            raise HTTPException(status_code=400, detail=f"Seed {seed} is not an allowed government domain.")
    limits = CrawlLimits(
        max_pages_per_domain=payload.max_pages_per_domain,
        depth=payload.depth,
        allow_subdomains=payload.allow_subdomains,
    )
    result = await crawl(payload.seeds, payload.region, limits)
    return CrawlResponse(job_id=result.job_id, stats=result.stats.__dict__)


@router.get("/search", response_model=SearchResponse)
async def search(
    q: str | None = Query(default=None),
    region: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    type: str | None = Query(default=None, alias="type"),
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    limit: int = Query(default=20, ge=1, le=100),
    sort: str = Query(default="newest"),
) -> SearchResponse:
    query = "SELECT id, url, title, doc_type, region, domain, published_at, updated_at, fetched_at FROM documents"
    where: list[str] = []
    params: list[Any] = []

    if q:
        query = "SELECT d.id, d.url, d.title, d.doc_type, d.region, d.domain, d.published_at, d.updated_at, d.fetched_at FROM documents_fts f JOIN documents d ON d.id = f.rowid"
        where.append("f MATCH ?")
        params.append(q)

    if region:
        where.append("region = ?")
        params.append(region)
    if domain:
        where.append("domain = ?")
        params.append(domain)
    if type:
        where.append("doc_type = ?")
        params.append(type)
    if date_from:
        where.append("COALESCE(published_at, updated_at, fetched_at) >= ?")
        params.append(date_from)
    if date_to:
        where.append("COALESCE(published_at, updated_at, fetched_at) <= ?")
        params.append(date_to)

    if where:
        query += " WHERE " + " AND ".join(where)

    if sort == "newest":
        query += " ORDER BY COALESCE(published_at, updated_at, fetched_at) DESC"
    else:
        query += " ORDER BY fetched_at DESC"

    query += " LIMIT ?"
    params.append(limit)

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()

    items = [
        {
            "id": row[0],
            "url": row[1],
            "title": row[2],
            "doc_type": row[3],
            "region": row[4],
            "domain": row[5],
            "published_at": row[6],
            "updated_at": row[7],
            "fetched_at": row[8],
        }
        for row in rows
    ]
    return SearchResponse(items=items)


@router.get("/latest", response_model=LatestResponse)
async def latest(
    region: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    type: str | None = Query(default=None, alias="type"),
    limit: int = Query(default=20, ge=1, le=100),
) -> LatestResponse:
    query = """
        SELECT id, url, title, doc_type, region, domain,
            COALESCE(published_at, updated_at, last_modified_header, first_seen) AS newest_at,
            CASE
                WHEN published_at IS NOT NULL THEN 'published_at'
                WHEN updated_at IS NOT NULL THEN 'updated_at'
                WHEN last_modified_header IS NOT NULL THEN 'last_modified_header'
                ELSE 'first_seen'
            END AS newest_source
        FROM documents
    """
    where = []
    params: list[Any] = []
    if region:
        where.append("region = ?")
        params.append(region)
    if domain:
        where.append("domain = ?")
        params.append(domain)
    if type:
        where.append("doc_type = ?")
        params.append(type)
    if where:
        query += " WHERE " + " AND ".join(where)
    query += " ORDER BY newest_at DESC LIMIT ?"
    params.append(limit)

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()

    items = [
        {
            "id": row[0],
            "url": row[1],
            "title": row[2],
            "doc_type": row[3],
            "region": row[4],
            "domain": row[5],
            "newest_at": row[6],
            "newest_source": row[7],
        }
        for row in rows
    ]
    return LatestResponse(items=items)


@router.post("/answer", response_model=AnswerResponse)
async def answer(payload: AnswerRequest) -> AnswerResponse:
    query = "SELECT id, url, fetched_at, text_content FROM documents"
    where = []
    params: list[Any] = []

    if payload.regions:
        where.append(f"region IN ({','.join(['?'] * len(payload.regions))})")
        params.extend(payload.regions)
    if payload.domains:
        where.append(f"domain IN ({','.join(['?'] * len(payload.domains))})")
        params.extend(payload.domains)
    if payload.types:
        where.append(f"doc_type IN ({','.join(['?'] * len(payload.types))})")
        params.extend(payload.types)
    if payload.date_from:
        where.append("COALESCE(published_at, updated_at, fetched_at) >= ?")
        params.append(payload.date_from)
    if payload.date_to:
        where.append("COALESCE(published_at, updated_at, fetched_at) <= ?")
        params.append(payload.date_to)

    if where:
        query += " WHERE " + " AND ".join(where)

    query += " ORDER BY fetched_at DESC LIMIT 50"

    evidence: list[EvidenceItem] = []
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()

    for row in rows:
        url = row[1]
        fetched_at = row[2]
        text_content = row[3] or ""
        snippet = build_snippet(text_content, payload.question)
        if snippet:
            evidence.append(
                EvidenceItem(
                    url=url,
                    fetched_at=fetched_at,
                    snippet=snippet,
                    locator="text",
                )
            )

    answer_text = "Supported by sources below" if evidence else "NOT VERIFIED"
    return AnswerResponse(answer=answer_text, citations=evidence)


@router.get("/doc/{doc_id}", response_model=DocumentResponse)
async def get_doc(doc_id: int) -> DocumentResponse:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)) as cursor:
            row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentResponse(
        id=row[0],
        url=row[1],
        domain=row[2],
        region=row[3],
        content_type=row[4],
        title=row[5],
        doc_type=row[6],
        language=row[7],
        published_at=row[8],
        updated_at=row[9],
        fetched_at=row[10],
        first_seen=row[11],
        last_seen=row[12],
        last_modified_header=row[13],
        etag=row[14],
        sha256=row[15],
        raw_path=row[16],
        text_content=row[17],
    )


@router.get("/changes", response_model=ChangesResponse)
async def changes(since: str = Query(...)) -> ChangesResponse:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT url, change_type, at FROM changes WHERE at >= ? ORDER BY at DESC",
            (since,),
        ) as cursor:
            rows = await cursor.fetchall()
    items = [
        {"url": row[0], "change_type": row[1], "at": row[2]}
        for row in rows
    ]
    return ChangesResponse(items=items)
