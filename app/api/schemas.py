from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class CrawlRequest(BaseModel):
    seeds: list[str]
    region: str
    max_pages_per_domain: int = Field(default=50, ge=1, le=1000)
    depth: int = Field(default=2, ge=0, le=5)
    allow_subdomains: bool = False


class CrawlResponse(BaseModel):
    job_id: int
    stats: dict[str, Any]


class SearchResponseItem(BaseModel):
    id: int
    url: str
    title: Optional[str]
    doc_type: str
    region: str
    domain: str
    published_at: Optional[str]
    updated_at: Optional[str]
    fetched_at: str


class SearchResponse(BaseModel):
    items: list[SearchResponseItem]


class LatestItem(BaseModel):
    id: int
    url: str
    title: Optional[str]
    doc_type: str
    region: str
    domain: str
    newest_at: str
    newest_source: str


class LatestResponse(BaseModel):
    items: list[LatestItem]


class AnswerRequest(BaseModel):
    question: str
    regions: list[str] | None = None
    domains: list[str] | None = None
    types: list[str] | None = None
    date_from: str | None = Field(default=None, alias="from")
    date_to: str | None = Field(default=None, alias="to")


class EvidenceItem(BaseModel):
    url: str
    fetched_at: str
    snippet: str
    locator: str


class AnswerResponse(BaseModel):
    answer: str
    citations: list[EvidenceItem]


class DocumentResponse(BaseModel):
    id: int
    url: str
    domain: str
    region: str
    content_type: str
    title: Optional[str]
    doc_type: str
    language: Optional[str]
    published_at: Optional[str]
    updated_at: Optional[str]
    fetched_at: str
    first_seen: str
    last_seen: str
    last_modified_header: Optional[str]
    etag: Optional[str]
    sha256: str
    raw_path: str
    text_content: Optional[str]


class ChangesResponse(BaseModel):
    items: list[dict[str, Any]]


class HealthResponse(BaseModel):
    status: str = "ok"
    timestamp: str
