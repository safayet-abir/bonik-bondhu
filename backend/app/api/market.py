"""/profiles/{pid}/market-prices - the government's daily list, shown as it is (SUG-77)."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from ..core.clock import today
from ..core.deps import OwnedProfile
from ..db import DbSession
from ..services import market_service

router = APIRouter(prefix="/profiles/{pid}", tags=["market"])


@router.get("/market-prices")
def market_prices(profile: OwnedProfile, db: DbSession, district_id: Annotated[int | None, Query(ge=0)] = None) -> dict:
    return market_service.page(db, profile, district_id, today())
