"""A lender's own terms on a shared case (SUG-76): the same careful-case walk as the owner's check, from the figures
already in the shared copy. Pure: no DB, no clock. It never changes the owner's result (DEC-30) and it is not an offer.

Shop: one constant daily change (low-case net minus household money). The weekly low is read back from the recorded
balances, not from the rounded `daily_net_low`, so the owner's own terms give the owner's own balances to the paisa.
Existing loans keep their dates.
Farm: one repayment after the harvest, on the date the owner proposed; only the amount changes."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from .money import ZERO, money
from .projection import household_daily
from .schedules import Row


def _s(x: Decimal) -> str:
    return f"{money(x):.2f}"


def shop(base: dict, as_of: date, rows: Sequence[Row]) -> dict:
    start, reserve = Decimal(base["start_balance"]), Decimal(base["reserve"])
    last, checks = date.fromisoformat(base["horizon_end"]), base["checks"]
    end = checks[-1]
    paid = sum((Decimal(c["paid"]) for c in checks), ZERO)
    household = household_daily(Decimal(base["household_monthly"]))
    seen = (Decimal(end["balance_after"]) + paid - start) / ((date.fromisoformat(end["date"]) - as_of).days + 1)
    weekly_low = money((seen + household) * 7)  # a sum of entries, so exact at two decimals
    daily = weekly_low / 7 - household

    due: dict[date, list[Decimal]] = {}  # date -> [existing loans, these terms]
    for c in checks:
        if Decimal(c["existing_paid"]) > 0:
            due[date.fromisoformat(c["date"])] = [Decimal(c["existing_paid"]), ZERO]
    beyond = 0
    for d, amount in rows:
        if d > last:
            beyond += 1
        else:
            due.setdefault(d, [ZERO, ZERO])[1] += amount
    out, gone, first = [], ZERO, None
    for d in sorted(due):
        existing, mine = due[d]
        gone += existing + mine
        bal = money(start + daily * ((d - as_of).days + 1) - gone)
        short = max(reserve - bal, ZERO)
        row = {"date": d.isoformat(), "paid": _s(existing + mine), "new_installment": _s(mine),
               "existing_paid": _s(existing), "balance_after": _s(bal), "shortfall_vs_reserve": _s(short)}
        out.append(row)
        if short > 0 and first is None:
            first = row
    lowest = min((Decimal(r["balance_after"]) for r in out), default=start)
    return {"kind": "shop_due_dates", "checks": out, "first_shortfall": first, "start_balance": _s(start),
            "reserve": _s(reserve), "min_balance_after_payment": _s(lowest), "beyond_window": beyond,
            "window_end": last.isoformat(),
            "fits": False if first else None if beyond else True}  # a payment we cannot look at is never a "yes"


def farm(base: dict, repayment: Decimal) -> dict:
    available, output = Decimal(base["available_at_due_date"]), Decimal(base["output_low"])
    extra = repayment - Decimal(base["repayment_due"])
    return {"kind": "crop_harvest", "available_at_due_date": _s(available), "repayment_due": _s(repayment),
            "surplus_or_shortfall": _s(available - repayment), "due_date": base["due_date"], "fits": available >= repayment,
            "loan_cover_price_per_unit": _s(Decimal(base["loan_cover_price_per_unit"]) + extra / output)
            if base["loan_cover_price_per_unit"] is not None else None}
