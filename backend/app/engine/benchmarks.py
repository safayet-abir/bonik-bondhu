"""Benchmark answers (F6, SUG-64). Pure: yes / no / insufficient_information / not_applicable.

The lender sets the threshold; code answers from the same weekly blocks as the forecast
(engine/baseline.py). "Weekly sales" = cash collections (sale_cash + receivable_collection),
the forecast's collections line. Missing information is never answered "yes" or "no"."""
from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from .baseline import WeekBlock, weekly_baseline

KINDS = ("avg_weekly_sales_at_least", "weeks_recorded_at_least", "no_overdue_debt")
SHOP_ONLY = ("avg_weekly_sales_at_least", "weeks_recorded_at_least")  # farms have no weekly baseline (DEC-05)


def answer(kind: str, value: Decimal | int | None, *, is_shop: bool, blocks: Sequence[WeekBlock], min_weeks: int,
           debts_declared: bool, any_overdue: bool) -> str:
    if kind in SHOP_ONLY and not is_shop:
        return "not_applicable"
    if kind == "weeks_recorded_at_least":
        return "yes" if sum(b.has_records for b in blocks) >= int(value) else "no"
    if kind == "avg_weekly_sales_at_least":
        bl = weekly_baseline(blocks, len(blocks), min_weeks)
        if not bl.ok:
            return "insufficient_information"
        return "yes" if bl.collections_weekly_expected >= Decimal(value) else "no"
    if kind == "no_overdue_debt":
        if any_overdue:
            return "no"
        return "yes" if debts_declared else "insufficient_information"
    raise ValueError(kind)
