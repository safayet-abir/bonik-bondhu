"""What the lender works out and ticks off on a shared case (SUG-76): its own terms on the shared figures, and a private
checklist. The caller has already checked the consent. Terms are computed and returned, never stored."""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.clock import utcnow
from ..core.errors import AppError
from ..engine import terms
from ..engine.schedules import new_loan_schedule
from ..models import CaseCheck, Consent, SharedReport, User
from ..schemas.common import NonNegativeMoneyIn, PositiveMoneyIn

ITEMS = ("identity", "cib", "visit", "papers", "prices", "other_loans")
Item = Literal["identity", "cib", "visit", "papers", "prices", "other_loans"]


class TermsIn(BaseModel):
    amount: PositiveMoneyIn
    interest_fees: NonNegativeMoneyIn
    installments: Annotated[int, Field(ge=1, le=60)] = 1
    frequency: Literal["weekly", "monthly"] = "weekly"
    first_due_date: date | None = None  # shop only; a farm repays on the date the owner proposed


def try_terms(rep: SharedReport | None, data: TermsIn) -> dict:
    a = ((rep.snapshot["sections"].get("financing_request") or {}).get("assessment") or {}) if rep else {}
    base, total = a.get("base_result") or {}, data.amount + data.interest_fees
    label = {"total": f"{total:.2f}", "label": "lender_what_if_not_an_offer"}
    if base.get("kind") == "crop_harvest":
        return {**terms.farm(base, total), **label, "installments": []}
    if base.get("kind") != "shop_due_dates" or not base.get("checks"):
        raise AppError("CONFLICT", 409, "terms.err.no_check")  # the owner's check did not finish
    as_of = date.fromisoformat(a["as_of_date"])
    if data.first_due_date is None or not as_of <= data.first_due_date <= date.fromisoformat(base["horizon_end"]):
        raise AppError("VALIDATION_ERROR", 422, "err.validation", fields={"first_due_date": "terms.err.first_date"})
    rows = new_loan_schedule(data.amount, data.interest_fees, "equal_installments", data.installments, data.frequency,
                             data.first_due_date)
    return {**terms.shop(base, as_of, rows), **label,
            "installments": [{"due_date": d.isoformat(), "amount": f"{x:.2f}"} for d, x in rows]}


# --------------------------------------------------------------------------- checklist
class CheckIn(BaseModel):
    state: Literal["ok", "problem"] | None  # None = not looked at yet
    note: str | None = Field(default=None, max_length=300)

    @field_validator("note")
    @classmethod
    def _clean(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


def checklist(db: Session, c: Consent) -> list[dict]:
    rows = {k.item: (k, name) for k, name in db.execute(
        select(CaseCheck, User.full_name).join(User, User.id == CaseCheck.officer_user_id)
        .where(CaseCheck.consent_id == c.id))}
    out = []
    for item in ITEMS:
        k, name = rows.get(item, (None, None))
        out.append({"item": item, "state": k.state if k else None, "note": k.note if k else None, "officer": name,
                    "at": k.updated_at.isoformat() if k else None})
    return out


def checked(db: Session, c: Consent) -> int:
    return db.scalar(select(func.count()).select_from(CaseCheck).where(CaseCheck.consent_id == c.id)) or 0


def set_check(db: Session, user: User, c: Consent, item: str, data: CheckIn, request: Request | None = None) -> list[dict]:
    k = db.get(CaseCheck, (c.id, item))
    if data.state is None:
        if k:
            db.delete(k)
    elif k:
        k.state, k.note, k.officer_user_id, k.updated_at = data.state, data.note, user.id, utcnow()
    else:
        db.add(CaseCheck(consent_id=c.id, item=item, state=data.state, note=data.note, officer_user_id=user.id,
                         updated_at=utcnow()))
    audit(db, "lender.check", request=request, actor_user_id=user.id, actor_role="lender_officer", entity_type="consent",
          entity_id=c.id, profile_id=c.profile_id, lender_organization_id=c.lender_organization_id,
          metadata={"item": item, "state": data.state})
    db.flush()
    return checklist(db, c)
