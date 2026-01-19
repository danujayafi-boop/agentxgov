from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Iterable

import aiosqlite

DB_PATH = Path(__file__).resolve().parents[2] / "govpulse.db"


SCHEMA_STATEMENTS: Iterable[str] = (
    """
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT UNIQUE NOT NULL,
        domain TEXT NOT NULL,
        region TEXT NOT NULL,
        content_type TEXT NOT NULL,
        title TEXT,
        doc_type TEXT NOT NULL,
        language TEXT,
        published_at TEXT,
        updated_at TEXT,
        fetched_at TEXT NOT NULL,
        first_seen TEXT NOT NULL,
        last_seen TEXT NOT NULL,
        last_modified_header TEXT,
        etag TEXT,
        sha256 TEXT NOT NULL,
        raw_path TEXT NOT NULL,
        text_content TEXT
    );
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
        url,
        title,
        text_content,
        content='documents',
        content_rowid='id'
    );
    """,
    """
    CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
        INSERT INTO documents_fts(rowid, url, title, text_content)
        VALUES (new.id, new.url, new.title, new.text_content);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
        INSERT INTO documents_fts(documents_fts, rowid, url, title, text_content)
        VALUES ('delete', old.id, old.url, old.title, old.text_content);
        INSERT INTO documents_fts(rowid, url, title, text_content)
        VALUES (new.id, new.url, new.title, new.text_content);
    END;
    """,
    """
    CREATE TABLE IF NOT EXISTS evidence (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_id INTEGER NOT NULL,
        snippet TEXT NOT NULL,
        locator TEXT NOT NULL,
        FOREIGN KEY(doc_id) REFERENCES documents(id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS crawl_jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        status TEXT NOT NULL,
        seeds TEXT NOT NULL,
        stats TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS changes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT NOT NULL,
        change_type TEXT NOT NULL,
        at TEXT NOT NULL
    );
    """,
)


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        for statement in SCHEMA_STATEMENTS:
            await db.execute(statement)
        await db.commit()


def run_init_db() -> None:
    asyncio.run(init_db())


async def fetch_one(db: aiosqlite.Connection, query: str, params: Iterable[Any] | None = None) -> Any:
    async with db.execute(query, params or []) as cursor:
        return await cursor.fetchone()


async def fetch_all(db: aiosqlite.Connection, query: str, params: Iterable[Any] | None = None) -> list[Any]:
    async with db.execute(query, params or []) as cursor:
        return await cursor.fetchall()
