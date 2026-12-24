"""Talk and meetings on a shared case (SUG-75), for both sides.

* Talk = the lender's `info_request` events + the owner's `case_replies`, in time order. A reply hands the case back
  to the lender (review `info_requested` -> `under_review`).
* Meeting: only after the lender recorded its own decision "proceed". The lender offers 1-3 times; the owner picks
  one or asks for other times; either side can cancel. Every time must fall inside the sharing period, because the
  lender cannot open the case after it.
* Both end with the share: the callers check that the consent is approved and not expired, and `revoke` calls
  `cancel_open`. Audit rows carry ids and modes, never the text."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.clock import DHAKA, utcnow
from ..core.errors import AppError, not_found
from ..core.rate_limit import SlidingWindowLimiter
from ..models import CaseMeeting, CaseReply, Consent, LenderReview, LenderReviewEvent, User

reply_limiter = SlidingWindowLimiter(limit=30, window_seconds=3600)  # per owner
MIN_NOTICE = timedelta(minutes=30)
HTTPS = re.compile(r"https://[^\s<>\"']+")


def _clean(v: str | None) -> str | None:
    return (v or "").strip() or None


class ReplyIn(BaseModel):
    body: str = Field(max_length=1000)


class MeetingIn(BaseModel):
    mode: Literal["branch", "business", "online"]
    place: str | None = Field(default=None, max_length=300)
    note: str | None = Field(default=None, max_length=300)
    slots: list[datetime] = Field(min_length=1, max_length=3)

    _strip = field_validator("place", "note")(_clean)

    @field_validator("slots")
    @classmethod
    def _dhaka(cls, v: list[datetime]) -> list[datetime]:
        # "2026-12-15T11:00" from a date-time field means Bangladesh time, whatever the device's own zone is
        return sorted({d if d.tzinfo else d.replace(tzinfo=DHAKA) for d in v})


class AnswerIn(BaseModel):
    slot: datetime | None = None
    note: str | None = Field(default=None, max_length=300)

    _strip = field_validator("note")(_clean)


def _field(name: str, key: str) -> AppError:
    return AppError("VALIDATION_ERROR", 422, "err.validation", fields={name: key})


def _conflict(key: str) -> AppError:
    return AppError("CONFLICT", 409, key)


# --------------------------------------------------------------------------- read
def thread(db: Session, c: Consent, rv: LenderReview | None) -> list[dict]:
    asked = db.execute(select(LenderReviewEvent, User.full_name).join(User, User.id == LenderReviewEvent.officer_user_id)
                       .where(LenderReviewEvent.review_id == rv.id,
                              LenderReviewEvent.event_type == "info_request")).all() if rv else []
    replies = db.scalars(select(CaseReply).where(CaseReply.consent_id == c.id)).all()
    rows = [{"from": "lender", "name": name, "body": e.body, "at": e.created_at} for e, name in asked] + \
           [{"from": "owner", "name": None, "body": r.body, "at": r.created_at} for r in replies]
    return [{**r, "at": r["at"].isoformat()} for r in sorted(rows, key=lambda r: r["at"])]


def last_reply_at(db: Session, c: Consent) -> datetime | None:
    return db.scalar(select(CaseReply.created_at).where(CaseReply.consent_id == c.id)
                     .order_by(CaseReply.created_at.desc()).limit(1))


def latest(db: Session, c: Consent) -> CaseMeeting | None:
    return db.scalar(select(CaseMeeting).where(CaseMeeting.consent_id == c.id)
                     .order_by(CaseMeeting.created_at.desc()).limit(1))


def out(db: Session, m: CaseMeeting | None) -> dict | None:
    if m is None:
        return None
    officer = db.get(User, m.officer_user_id)
    return {"id": str(m.id), "mode": m.mode, "place": m.place, "note": m.note, "status": m.status,
            "slots": [s.astimezone(DHAKA).isoformat() for s in m.slots],
            "chosen_slot": m.chosen_slot.astimezone(DHAKA).isoformat() if m.chosen_slot else None,
            "is_past": bool(m.chosen_slot and m.chosen_slot < utcnow()),
            "owner_note": m.owner_note, "officer": officer.full_name if officer else None,
            "created_at": m.created_at.isoformat()}


def brief(m: CaseMeeting | None) -> dict | None:
    """For lists: {status, at, is_past} of the latest meeting."""
    return None if m is None else {"status": m.status, "at": m.chosen_slot.isoformat() if m.chosen_slot else None,
                                   "is_past": bool(m.chosen_slot and m.chosen_slot < utcnow())}


# --------------------------------------------------------------------------- owner
def _log(db: Session, action: str, c: Consent, user: User, role: str, request: Request | None, **meta) -> None:
    audit(db, action, request=request, actor_user_id=user.id, actor_role=role, entity_type="consent", entity_id=c.id,
          profile_id=c.profile_id, lender_organization_id=c.lender_organization_id, metadata=meta)


def reply(db: Session, user: User, c: Consent, rv: LenderReview | None, data: ReplyIn,
          request: Request | None = None) -> None:
    body = data.body.strip()
    if not body:
        raise _field("body", "lender.err.body")
    last = db.scalar(select(CaseReply).where(CaseReply.consent_id == c.id, CaseReply.user_id == user.id)
                     .order_by(CaseReply.created_at.desc()).limit(1))
    if last and last.body == body and last.created_at > utcnow() - timedelta(minutes=2):
        return  # Send pressed again after a lost answer
    reply_limiter.hit(str(user.id))
    db.add(CaseReply(consent_id=c.id, user_id=user.id, body=body))
    if rv and rv.status == "info_requested":
        rv.status, rv.updated_at = "under_review", utcnow()  # the ball is back with the lender
    _log(db, "case.reply", c, user, "owner", request)
    db.flush()


def _get(db: Session, c: Consent, mid: uuid.UUID) -> CaseMeeting:
    m = db.scalar(select(CaseMeeting).where(CaseMeeting.consent_id == c.id, CaseMeeting.id == mid).with_for_update())
    if m is None:
        raise not_found()
    return m


def answer(db: Session, user: User, c: Consent, mid: uuid.UUID, data: AnswerIn,
           request: Request | None = None) -> CaseMeeting:
    """Owner: a slot = yes to that time; no slot = none of them suits."""
    m = _get(db, c, mid)
    if m.status != "proposed":
        raise _conflict("meeting.err.state")
    now = utcnow()
    if data.slot is None:
        if not data.note:
            raise _field("note", "meeting.err.say_when")
        m.status = "declined"
    else:
        if data.slot not in m.slots:
            raise _field("slot", "meeting.err.slot")
        if data.slot <= now:
            raise _field("slot", "meeting.err.past")
        m.status, m.chosen_slot = "confirmed", data.slot
    m.owner_note, m.updated_at = data.note, now
    _log(db, "meeting.answer", c, user, "owner", request, status=m.status)
    db.flush()
    return m


# --------------------------------------------------------------------------- lender
def propose(db: Session, user: User, c: Consent, rv: LenderReview | None, data: MeetingIn,
            request: Request | None = None) -> CaseMeeting:
    if rv is None or rv.decision != "proceed":
        raise _conflict("meeting.err.after_proceed")
    now, last = utcnow(), latest(db, c)
    if last and (last.status == "proposed" or (last.status == "confirmed" and last.chosen_slot > now)):
        raise _conflict("meeting.err.open")
    if data.mode == "online" and not HTTPS.fullmatch(data.place or ""):
        raise _field("place", "meeting.err.link")
    if data.mode == "branch" and len(data.place or "") < 3:
        raise _field("place", "meeting.err.place")
    if data.slots[0] < now + MIN_NOTICE:
        raise _field("slots", "meeting.err.past")
    if c.valid_until and data.slots[-1] >= c.valid_until:
        raise _field("slots", "meeting.err.after_access")
    m = CaseMeeting(consent_id=c.id, officer_user_id=user.id, mode=data.mode, note=data.note, slots=data.slots,
                    place=None if data.mode == "business" else data.place, status="proposed")
    db.add(m)
    _log(db, "meeting.propose", c, user, "lender_officer", request, mode=data.mode, slots=len(data.slots))
    db.flush()
    return m


def cancel(db: Session, user: User, role: str, c: Consent, mid: uuid.UUID,
           request: Request | None = None) -> CaseMeeting:
    m = _get(db, c, mid)
    if m.status not in ("proposed", "confirmed"):
        raise _conflict("meeting.err.state")
    m.status, m.updated_at = "cancelled", utcnow()
    _log(db, "meeting.cancel", c, user, role, request)
    db.flush()
    return m


def cancel_open(db: Session, c: Consent) -> None:
    """The owner stopped sharing: an offer or a coming meeting ends with it."""
    for m in db.scalars(select(CaseMeeting).where(CaseMeeting.consent_id == c.id,
                                                  CaseMeeting.status.in_(("proposed", "confirmed")))):
        if m.status == "proposed" or m.chosen_slot > utcnow():
            m.status, m.updated_at = "cancelled", utcnow()
