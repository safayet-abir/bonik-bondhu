"""F6 engine: Merkle known answers, tamper detection, odd counts; benchmark answers."""
from __future__ import annotations

import hashlib
from datetime import date
from decimal import Decimal

import pytest

from app.engine import benchmarks, merkle
from app.engine.baseline import weekly_blocks

SALT = bytes(16)


def _h(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def test_merkle_known_answer_vectors() -> None:
    e = {"amount": "10.00", "id": "a"}
    assert merkle.leaf(SALT, e) == _h(b"\x00" + SALT + b'{"amount":"10.00","id":"a"}')
    a, b, c = (merkle.leaf(SALT, {"id": x}) for x in "abc")
    assert merkle.root([]) == _h(b"")
    assert merkle.root([a]) == a
    assert merkle.root([a, b]) == _h(b"\x01" + a + b)
    ab, cc = _h(b"\x01" + a + b), _h(b"\x01" + c + c)  # odd level duplicates its last node
    assert merkle.root([a, b, c]) == _h(b"\x01" + ab + cc)


@pytest.mark.parametrize("n", [1, 2, 3, 5, 7, 8])
def test_merkle_proofs_verify_and_detect_tampering(n: int) -> None:
    leaves = [merkle.leaf(SALT, {"id": str(i), "amount": f"{i}.00"}) for i in range(n)]
    r = merkle.root(leaves)
    for i in range(n):
        assert merkle.verify(leaves[i], merkle.proof(leaves, i), r)
    changed = merkle.leaf(SALT, {"id": "0", "amount": "0.01"})
    assert not merkle.verify(changed, merkle.proof(leaves, 0), r)
    assert merkle.root([changed, *leaves[1:]]) != r
    assert merkle.root(leaves) != merkle.root([merkle.leaf(bytes([1] * 16), {"id": str(i), "amount": f"{i}.00"})
                                               for i in range(n)])  # the salt matters


AS_OF = date(2026, 12, 1)


def _blocks(weeks: int, sale: str = "1000.00"):
    rows = [(date(2026, 11, 30 - 7 * k), "sale_cash", Decimal(sale)) for k in range(weeks)]
    return weekly_blocks(AS_OF, rows, 8)


def ans(kind, value, blocks, is_shop=True, declared=True, overdue=False):
    return benchmarks.answer(kind, value, is_shop=is_shop, blocks=blocks, min_weeks=4, debts_declared=declared,
                             any_overdue=overdue)


def test_benchmark_answers() -> None:
    four = _blocks(4)  # one 1,000 sale in each of the last 4 weeks
    assert ans("avg_weekly_sales_at_least", Decimal("1000.00"), four) == "yes"
    assert ans("avg_weekly_sales_at_least", Decimal("1000.01"), four) == "no"
    assert ans("avg_weekly_sales_at_least", Decimal("1"), _blocks(3)) == "insufficient_information"
    assert ans("weeks_recorded_at_least", 4, four) == "yes"
    assert ans("weeks_recorded_at_least", 5, four) == "no"
    assert ans("weeks_recorded_at_least", 1, four, is_shop=False) == "not_applicable"
    assert ans("avg_weekly_sales_at_least", Decimal("1"), four, is_shop=False) == "not_applicable"
    assert ans("no_overdue_debt", None, four) == "yes"
    assert ans("no_overdue_debt", None, four, overdue=True) == "no"
    assert ans("no_overdue_debt", None, four, declared=False) == "insufficient_information"
    assert ans("no_overdue_debt", None, four, is_shop=False) == "yes"
