"""GET /api/v1/health — liveness + DB check (API spec §4.1)."""
from __future__ import annotations

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ..config import get_settings
from ..db import get_engine

router = APIRouter(tags=["health"])
# Its own two threads: the host restarts the app when this check is slow, so it must not queue behind visitors (SUG-86)
_threads = CapacityLimiter(2)


@router.get("/health")
async def health() -> JSONResponse:
    return await to_thread.run_sync(_check, limiter=_threads)


def _check() -> JSONResponse:
    llm = get_settings().llm_status
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "degraded", "db": "down", "llm": llm})
    return JSONResponse(content={"status": "ok", "db": "ok", "llm": llm})
