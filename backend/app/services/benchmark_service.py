"""Benchmark proofs (F6, SUG-64): a lender's yes/no questions answered without the ledger.

* The lender's questions travel with the access request and are kept in that request's
  `consent.request` audit row (append-only, so the questions cannot change after sending).
  shortcut: no column for them (owner chose "no schema change beyond the section list");
  move to a `consents` JSONB column if questions ever need editing or querying.
* On approve/reshare the answers are computed by engine code over the confirmed operating
  entries in the forecast window, and a Merkle root over those entries is put in the snapshot
  (fresh 16-byte salt per snapshot). Amounts never leave through this section."""
from __future__ import annotations

import secrets
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..engine import baseline as bl
from ..engine import benchmarks, merkle
from ..models import AuditLog, BusinessProfile, Consent, Transaction
from . import debt_service

SECTION = "benchmark_proofs"
MAX_QUESTIONS = 3
MAX_AMOUNT = Decimal("99999999999.99")
LABEL = "commitment_not_zero_knowledge"


class BenchmarkQ(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["avg_weekly_sales_at_least", "weeks_recorded_at_least", "no_overdue_debt"]
    value: Decimal | None = None

    @model_validator(mode="after")
    def _value(self):
        v = self.value
        if self.kind == "no_overdue_debt":
            if v is not None:
                raise ValueError("benchmark.err.value")
        elif self.kind == "weeks_recorded_at_least":
            if v is None or v != v.to_integral_value() or not 1 <= v <= get_settings().FORECAST_WINDOW_WEEKS:
                raise ValueError("benchmark.err.weeks")
            self.value = Decimal(int(v))
        elif v is None or not Decimal("1") <= v <= MAX_AMOUNT or v != v.quantize(Decimal("0.01")):
            raise ValueError("benchmark.err.amount")
        return self


def check_list(qs: list[BenchmarkQ], sections: list[str]) -> list[BenchmarkQ]:
    """Raises ValueError(message_key); used by the access-request schema."""
    if len(qs) > MAX_QUESTIONS:
        raise ValueError("benchmark.err.too_many")
    if len({q.kind for q in qs}) != len(qs):
        raise ValueError("benchmark.err.duplicate")
    if (SECTION in sections) != bool(qs):
        raise ValueError("benchmark.err.missing")
    return qs


def as_json(qs: list[BenchmarkQ]) -> list[dict]:
    return [{"kind": q.kind, "value": None if q.value is None else
             (str(int(q.value)) if q.kind == "weeks_recorded_at_least" else f"{q.value:.2f}")} for q in qs]


def questions(db: Session, c: Consent) -> list[dict]:
    meta = db.scalar(select(AuditLog.metadata_).where(
        AuditLog.action == "consent.request", AuditLog.outcome == "success", AuditLog.entity_type == "consent",
        AuditLog.entity_id == c.id).order_by(AuditLog.occurred_at).limit(1))
    return list((meta or {}).get("benchmarks", []))


def build(db: Session, profile: BusinessProfile, qs: list[dict], as_of: date) -> dict:
    s = get_settings()
    start = as_of - timedelta(days=7 * s.FORECAST_WINDOW_WEEKS)
    rows = db.execute(select(Transaction.id, Transaction.value_date, Transaction.txn_type, Transaction.amount).where(
        Transaction.profile_id == profile.id, Transaction.status == "confirmed",
        Transaction.txn_type.in_(bl.RECORD_TYPES), Transaction.value_date >= start, Transaction.value_date < as_of)
        .order_by(Transaction.value_date, Transaction.id)).all()
    blocks = bl.weekly_blocks(as_of, [(r.value_date, r.txn_type, r.amount) for r in rows], s.FORECAST_WINDOW_WEEKS)
    active = [d for d in debt_service.list_debts(db, profile) if d.status == "active"]
    facts = dict(is_shop=profile.activity_type == "shop", blocks=blocks, min_weeks=s.FORECAST_MIN_WEEKS,
                 debts_declared=debt_service.debts_declared(db, profile), any_overdue=any(d.is_overdue for d in active))
    salt = secrets.token_bytes(16)
    leaves = [merkle.leaf(salt, {"id": str(r.id), "value_date": r.value_date.isoformat(), "txn_type": r.txn_type,
                                 "amount": f"{r.amount:.2f}"}) for r in rows]
    return {
        "answers": [{**q, "answer": benchmarks.answer(q["kind"], None if q.get("value") is None else Decimal(q["value"]),
                                                      **facts)} for q in qs],
        "sales_basis": "cash_collections",
        "period": {"from": start.isoformat(), "to": (as_of - timedelta(days=1)).isoformat()},
        "commitment": {"algorithm": merkle.ALGORITHM, "merkle_root": merkle.root(leaves).hex(),
                       "leaf_count": len(leaves), "salt": salt.hex()},
        "label": LABEL,
    }
