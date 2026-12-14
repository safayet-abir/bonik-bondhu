"""GET /api/v1/health — liveness + DB check (API spec §4.1).

The host restarts the app when this takes longer than 5 seconds. It did so on 14 Dec 2026, when 100 visitors came at
once and the app was only busy (SUG-86). So: never wait more than a second for the database, and answer with its last known state."""
from __future__ import annotations

from anyio import CapacityLimiter, move_on_after, to_thread
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as NoFreeConnection

from ..config import get_settings
from ..db import get_engine

router = APIRouter(tags=["health"])
_threads = CapacityLimiter(2)  # its own two threads: it must not queue behind visitors
_db = {"state": "busy"}  # "ok" | "down" | "busy" (no answer yet)


@router.get("/health")
async def health() -> JSONResponse:
    with move_on_after(1):
        await to_thread.run_sync(_check, limiter=_threads, abandon_on_cancel=True)
    db = _db["state"]
    return JSONResponse(status_code=503 if db == "down" else 200,
                        content={"status": "degraded" if db == "down" else "ok", "db": db,
                                 "llm": get_settings().llm_status})


def _check() -> None:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        _db["state"] = "ok"
    except NoFreeConnection:
        _db["state"] = "busy"  # a full house is not a broken database
    except SQLAlchemyError:
        _db["state"] = "down"
