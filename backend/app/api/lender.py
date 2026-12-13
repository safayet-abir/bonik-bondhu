"""/lender/* (API spec §4.15; endpoints #55–58). Lender officers only."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Request, status

from ..core.deps import Lender
from ..db import DbSession
from ..services import lender_service, talk_service, terms_service
from ..services.lender_service import AccessRequestIn, CaseFilter, CaseList, EventIn

router = APIRouter(prefix="/lender", tags=["lender"])


@router.post("/access-requests", status_code=status.HTTP_202_ACCEPTED)
def access_request(data: AccessRequestIn, lender: Lender, db: DbSession, request: Request) -> dict:
    """Always the same 202 body, valid code or not (FR-CON-01, SEC-13)."""
    return lender_service.access_request(db, lender, data, request)


@router.get("/cases", response_model=CaseList)
def cases(lender: Lender, db: DbSession, status: CaseFilter | None = None) -> CaseList:
    return lender_service.list_cases(db, lender, status)


@router.get("/cases/{cid}")
def case_file(cid: uuid.UUID, lender: Lender, db: DbSession, request: Request) -> dict:
    return lender_service.case_file(db, lender, cid, request)


@router.post("/cases/{cid}/events", status_code=status.HTTP_201_CREATED)
def add_event(cid: uuid.UUID, data: EventIn, lender: Lender, db: DbSession, request: Request) -> dict:
    return lender_service.add_event(db, lender, cid, data, request)


@router.post("/cases/{cid}/meetings", status_code=status.HTTP_201_CREATED)
def propose_meeting(cid: uuid.UUID, data: talk_service.MeetingIn, lender: Lender, db: DbSession, request: Request) -> dict:
    return lender_service.propose_meeting(db, lender, cid, data, request)


@router.post("/cases/{cid}/meetings/{mid}/cancel")
def cancel_meeting(cid: uuid.UUID, mid: uuid.UUID, lender: Lender, db: DbSession, request: Request) -> dict:
    return lender_service.cancel_meeting(db, lender, cid, mid, request)


@router.post("/cases/{cid}/try-terms")
def try_terms(cid: uuid.UUID, data: terms_service.TermsIn, lender: Lender, db: DbSession, request: Request) -> dict:
    """The lender's own terms on the shared figures. Computed only; nothing is saved and the check does not change."""
    return lender_service.try_terms(db, lender, cid, data, request)


@router.put("/cases/{cid}/checks/{item}")
def set_check(cid: uuid.UUID, item: terms_service.Item, data: terms_service.CheckIn, lender: Lender, db: DbSession,
              request: Request) -> list[dict]:
    return lender_service.set_check(db, lender, cid, item, data, request)
