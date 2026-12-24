"""Declared obligations (FR-DEBT-01..04). Everything here is "declared by
owner"; official credit checks are done by the lender outside Bonik Bondhu."""
from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.clock import today, utcnow
from ..core.errors import AppError, field_error, not_found
from ..engine.schedules import dates_outdated, existing_debt_schedule, horizon_end
from ..models import BusinessProfile, DebtFacility, FarmingSeason, Transaction
from ..schemas.debt import DebtCreate, DebtOut, DebtPatch, Installment
from .profile_service import bump_data_version

EDITABLE = (
    "lender_type", "lender_label", "original_principal", "outstanding_balance", "outstanding_as_of",
    "installment_amount", "installment_frequency", "next_due_date", "is_overdue", "overdue_amount",
    "season_id", "interest_fee_note", "status",
)
REQUIRED = {"lender_type", "lender_label", "original_principal", "outstanding_balance",
            "outstanding_as_of", "installment_frequency", "is_overdue", "status"}


def _validate(db: Session, profile: BusinessProfile, d: DebtFacility) -> None:
    """Rules on the merged row (create and PATCH), mirroring schema CHECKs
    with field-level keys."""
    if d.installment_frequency != "single" and d.installment_amount is None:
        raise field_error("installment_amount", "debt.err.installment_required")
    if d.status == "active" and d.outstanding_balance > 0 and d.next_due_date is None:
        raise field_error("next_due_date", "debt.err.next_due_required")
    if d.outstanding_as_of > today() + timedelta(days=1):
        raise field_error("outstanding_as_of", "entry.err.future_date")
    if not d.is_overdue:
        d.overdue_amount = Decimal(0)
    elif d.overdue_amount > d.outstanding_balance:
        raise field_error("overdue_amount", "debt.err.overdue_amount")
    if d.season_id is not None:
        if profile.activity_type != "crop_farm":
            raise field_error("season_id", "entry.err.season_farm_only")
        if db.scalar(select(FarmingSeason.id).where(
                FarmingSeason.profile_id == profile.id, FarmingSeason.id == d.season_id)) is None:
            raise not_found()


def active_count(db: Session, profile: BusinessProfile) -> int:
    return db.scalar(select(func.count()).select_from(DebtFacility).where(
        DebtFacility.profile_id == profile.id, DebtFacility.status == "active")) or 0


def list_debts(db: Session, profile: BusinessProfile) -> list[DebtFacility]:
    return list(db.scalars(
        select(DebtFacility).where(DebtFacility.profile_id == profile.id)
        .order_by(DebtFacility.status, DebtFacility.created_at)
    ))


def get(db: Session, profile: BusinessProfile, did: uuid.UUID) -> DebtFacility:
    d = db.scalar(select(DebtFacility).where(DebtFacility.profile_id == profile.id, DebtFacility.id == did))
    if d is None:
        raise not_found()
    return d


SAME_DEBT = ("lender_type", "lender_label", "original_principal", "outstanding_balance", "installment_amount",
             "installment_frequency", "next_due_date")


def create(db: Session, profile: BusinessProfile, data: DebtCreate) -> DebtFacility:
    values = dict(data)  # raw Decimals (model_dump would serialise money to strings)
    values["outstanding_as_of"] = values["outstanding_as_of"] or today()
    values["overdue_amount"] = values["overdue_amount"] or Decimal(0)
    if values["installment_frequency"] == "single":
        values["installment_amount"] = None  # whole outstanding once
    d = DebtFacility(profile_id=profile.id, status="active", **values)
    _validate(db, profile, d)
    if any(x.status == "active" and all(getattr(x, n) == getattr(d, n) for n in SAME_DEBT) for x in list_debts(db, profile)):
        raise AppError("CONFLICT", 409, "debt.err.same_exists")  # Save pressed again after a lost answer: never count it twice
    db.add(d)
    # A declared debt replaces an earlier "I have no current loans" (FR-DEBT-02).
    profile.no_debt_declared_at = None
    bump_data_version(profile)
    db.flush()
    return d


def update(db: Session, profile: BusinessProfile, did: uuid.UUID, patch: DebtPatch) -> DebtFacility:
    d = get(db, profile, did)
    for name in patch.model_fields_set & set(EDITABLE):
        value = getattr(patch, name)
        if value is None and name in REQUIRED:
            continue
        if name == "overdue_amount" and value is None:
            value = Decimal(0)
        setattr(d, name, value)
    if "outstanding_balance" in patch.model_fields_set and patch.outstanding_as_of is None:
        d.outstanding_as_of = today()  # a balance typed today is today's balance; the lender sees this date
    if d.installment_frequency == "single":
        d.installment_amount = None
    _validate(db, profile, d)
    d.updated_at = utcnow()
    bump_data_version(profile)
    db.flush()
    return d


def declare_none(db: Session, profile: BusinessProfile) -> None:
    if active_count(db, profile) > 0:
        raise AppError("CONFLICT", 409, "debt.err.active_exists")
    profile.no_debt_declared_at = utcnow()
    bump_data_version(profile)


def schedule(d: DebtFacility, as_of=None):
    """Dated installments inside the 90-day horizon (FR-DEBT-03)."""
    as_of = as_of or today()
    if d.status != "active":
        return []
    return existing_debt_schedule(d.installment_amount, d.outstanding_balance, d.installment_frequency,
                                  d.next_due_date, horizon_end(as_of), as_of)


def obligation_rows(db: Session, profile: BusinessProfile, as_of, until) -> list[tuple[str, list]]:
    """Every active declared debt as dated outflows in [as_of, until], for the
    forecast (known debt service) and the assessment (Architecture §5.2/5.4).

    A declared overdue amount is money owed NOW, so it is placed on `as_of`
    and the regular schedule continues with the rest of the outstanding
    balance (outstanding − overdue). The total never exceeds what the owner
    declared, and an overdue loan can never make the result look better."""
    out: list[tuple[str, list]] = []
    for n, d in enumerate((x for x in list_debts(db, profile) if x.status == "active"), 1):
        rows = []
        overdue = d.overdue_amount if d.is_overdue else Decimal(0)
        if overdue > 0:
            rows.append((as_of, overdue))
        rest = d.outstanding_balance - overdue
        if rest > 0:
            rows += existing_debt_schedule(d.installment_amount, rest, d.installment_frequency,
                                           d.next_due_date, until, as_of)
        if rows:
            out.append((f"debt{n}", rows))
    return out


def obligation_flags(db: Session, profile: BusinessProfile, as_of) -> list[str]:
    active = [d for d in list_debts(db, profile) if d.status == "active" and d.outstanding_balance > 0]
    flags = []
    if any(d.is_overdue for d in active):
        flags.append("existing_debt_overdue")
    if any(dates_outdated(d.next_due_date, as_of) for d in active):
        flags.append("existing_debt_dates_outdated")
    if not any(d.lender_type in ("supplier_credit", "dealer_credit") for d in active):
        dues = dict(db.execute(select(Transaction.txn_type, func.sum(Transaction.amount)).where(
            Transaction.profile_id == profile.id, Transaction.status == "confirmed",
            Transaction.txn_type.in_(("purchase_credit", "payable_payment"))).group_by(Transaction.txn_type)).all())
        if dues.get("purchase_credit", 0) > dues.get("payable_payment", 0):
            flags.append("supplier_dues_open")  # goods taken on credit have no due date in the entries, so no day of the check pays them
    return flags


def debts_declared(db: Session, profile: BusinessProfile) -> bool:
    """FR-ASM-02: either at least one active debt or "I have no current loans"."""
    return profile.no_debt_declared_at is not None or active_count(db, profile) > 0


def debt_out(d: DebtFacility) -> DebtOut:
    as_of = today()
    return DebtOut(
        id=d.id, lender_type=d.lender_type, lender_label=d.lender_label,
        original_principal=d.original_principal, outstanding_balance=d.outstanding_balance,
        outstanding_as_of=d.outstanding_as_of, installment_amount=d.installment_amount,
        installment_frequency=d.installment_frequency, next_due_date=d.next_due_date,
        is_overdue=d.is_overdue, overdue_amount=d.overdue_amount, season_id=d.season_id,
        interest_fee_note=d.interest_fee_note, evidence_state=d.evidence_state, status=d.status,
        next_installments=[Installment(due_date=dt, amount=a) for dt, a in schedule(d, as_of)[:3]],
        dates_outdated=d.status == "active" and d.outstanding_balance > 0 and dates_outdated(d.next_due_date, as_of),
        created_at=d.created_at,
    )
