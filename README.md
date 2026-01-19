# GovPulse (MVP)

GovPulse is an accuracy-first, agent-friendly government updates search engine. The MVP focuses on official government sites in the USA, UK, EU, Russia, and China. The system **never invents facts**: if evidence is insufficient, it returns **`NOT VERIFIED`** and requests additional crawling.

## Key Guarantees

- **Robots & terms compliant:** robots.txt is mandatory; if robots.txt is unavailable, the crawler **disallows** fetching.
- **Polite crawling:** per-domain rate limiting and retries.
- **Evidence-only responses:** `/answer` only returns citations with snippets; no freeform claims.
- **Latest updates labeling:** each result includes which timestamp was used for ordering.
- **Auditability:** raw content, extracted content, hashes, and change logs are stored.

---

## Architecture Overview

```
app/
  api/            # FastAPI endpoints and schemas
  crawler/        # crawling, discovery, and persistence
  db/             # SQLite schema + initialization
  extract/        # HTML/PDF extraction + classification
  utils/          # robots, rate limiting, search snippets
config/
  seeds.json      # example seeds for regions
```

**Storage (MVP):** SQLite + FTS5, stored in `govpulse.db` at repo root. Raw content is stored in `data/raw/`.

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Run the API:

```bash
uvicorn app.main:app --reload
```

---

## Example Seed Config

See [`config/seeds.json`](config/seeds.json). It uses placeholder official domains only.

---

## API Usage

### Crawl
```bash
curl -X POST http://localhost:8000/crawl \
  -H "Content-Type: application/json" \
  -d '{
    "seeds": ["https://www.usa.gov/"],
    "region": "USA",
    "max_pages_per_domain": 25,
    "depth": 1,
    "allow_subdomains": false
  }'
```

### Search
```bash
curl "http://localhost:8000/search?q=climate&region=USA&limit=5"
```

### Latest Updates
```bash
curl "http://localhost:8000/latest?region=EU&limit=10"
```

Each item includes:
- `newest_at` (ordering timestamp)
- `newest_source` (`published_at`, `updated_at`, `last_modified_header`, or `first_seen`)

### Evidence-Only Answers
```bash
curl -X POST http://localhost:8000/answer \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the latest guidance on trade?",
    "regions": ["UK"],
    "types": ["guidance"]
  }'
```

If evidence is insufficient, the API returns:

```json
{
  "answer": "NOT VERIFIED",
  "citations": []
}
```

### Changes
```bash
curl "http://localhost:8000/changes?since=2024-01-01T00:00:00Z"
```

### Document Details
```bash
curl "http://localhost:8000/doc/1"
```

---

## Data Model (SQLite)

```
documents(id, url, domain, region, content_type, title, doc_type, language,
          published_at, updated_at, fetched_at, first_seen, last_seen,
          last_modified_header, etag, sha256, raw_path, text_content)

evidence(id, doc_id, snippet, locator)

crawl_jobs(id, created_at, status, seeds, stats)

changes(id, url, change_type[new|updated], at)
```

---

## Compliance & Safety

- **Only official domains** are allowed (suffix-checked in code): `.gov`, `.gov.uk`, `.europa.eu`, `.gov.ru`, `.gov.cn`.
- **robots.txt must be accessible**; if not, the crawler refuses to fetch.
- **No speculative answers**: `/answer` is strictly evidence-only.

---

## Testing

```bash
pytest
```

---

## Next Steps (Scaling)

- **Postgres + migrations** (Alembic) + partitioned tables for large crawls.
- **Queue + worker system** (Celery/Redis or Kafka) for scalable crawl jobs.
- **Playwright** for JavaScript-heavy sites.
- **Vector embeddings** for semantic retrieval (with provenance tracking).
- **Webhooks** for push-based updates and agent orchestration.

---

## License

MIT
