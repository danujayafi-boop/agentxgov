from __future__ import annotations

from fastapi import FastAPI

from app.api.routes import router
from app.db.database import init_db


app = FastAPI(title="GovPulse", version="0.1.0")
app.include_router(router)


@app.on_event("startup")
async def startup() -> None:
    await init_db()
