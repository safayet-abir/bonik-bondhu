"""F6 Benchmark proofs on the real seed: lender asks yes/no, owner approves, case shows answers +
Merkle root, no ledger unless transaction_list was approved."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core import clock
from app.models import BusinessProfile
from app.services import benchmark_service
from tests.api.test_consent_p5 import (  # noqa: F401 — `seeded` is a fixture
    DEMO_PW, NASRIN, OTHER_ORG, approve, as_owner, assess, pending, seeded,
)
from tests.helpers import login

S = ["profile_summary", "financing_request", "benchmark_proofs"]
SALES = {"kind": "avg_weekly_sales_at_least", "value": "144312.50"}  # D1 golden weekly collections
WEEKS = {"kind": "weeks_recorded_at_least", "value": 8}
OVERDUE = {"kind": "no_overdue_debt"}


def ask(c, code, benchmarks, sections=S):
    return c.post("/api/v1/lender/access-requests",
                  json={"share_code": code, "requested_sections": sections, "benchmarks": benchmarks})


def share(make_client, code, phone, name, benchmarks):
    lender, own = make_client(), make_client()
    login(lender, NASRIN, DEMO_PW)
    assert ask(lender, code, benchmarks).status_code == 202
    p = as_owner(own, name, phone)
    rid, _ = assess(own, p["id"])
    row = pending(own, p["id"])
    r = approve(own, p["id"], row["id"], rid, S)
    assert r.status_code == 200, r.text
    case = lender.get(f"/api/v1/lender/cases/{row['id']}")
    assert case.status_code == 200, case.text
    return case.json(), row


def answers(case) -> dict:
    return {a["kind"]: a["answer"] for a in case["snapshot"]["sections"]["benchmark_proofs"]["answers"]}


def test_d1_answers_root_and_no_ledger(seeded, make_client) -> None:
    case, row = share(make_client, "7KQ2M-9XA4P", "01900000001", "Rahim Store", [SALES, WEEKS, OVERDUE])
    assert row["benchmarks"] == [SALES, {**WEEKS, "value": "8"}, {**OVERDUE, "value": None}]  # owner sees questions
    b = case["snapshot"]["sections"]["benchmark_proofs"]
    assert answers(case) == {"avg_weekly_sales_at_least": "yes", "weeks_recorded_at_least": "yes",
                             "no_overdue_debt": "yes"}
    assert b["label"] == "commitment_not_zero_knowledge" and b["sales_basis"] == "cash_collections"
    c = b["commitment"]
    assert c["algorithm"] == "bb-merkle-v1" and len(c["merkle_root"]) == 64 and len(c["salt"]) == 32
    assert c["leaf_count"] > 0
    assert "transaction_list" not in case["snapshot"]["sections"]
    assert set(b) == {"answers", "sales_basis", "period", "commitment", "label"}  # no amounts or entries
    assert case["consent"]["hash_verified"] is True
    engine = create_engine(seeded)
    with engine.connect() as conn:
        meta = conn.execute(text("SELECT metadata FROM audit_logs WHERE action='consent.approve' AND entity_id=:c"),
                            {"c": row["id"]}).scalar()
    engine.dispose()
    assert meta["merkle_root"] == c["merkle_root"]


def _service_answers(db_url, code, qs) -> dict:
    engine = create_engine(db_url)
    with Session(engine) as db:
        p = db.scalar(select(BusinessProfile).where(BusinessProfile.share_code == code))
        out = benchmark_service.build(db, p, qs, clock.today())
    engine.dispose()
    return {a["kind"]: a["answer"] for a in out["answers"]}


def test_golden_threshold_both_sides_and_personas(seeded) -> None:
    assert _service_answers(seeded, "7KQ2M9XA4P", [SALES]) == {"avg_weekly_sales_at_least": "yes"}
    assert _service_answers(seeded, "7KQ2M9XA4P", [{**SALES, "value": "144312.51"}]) == {
        "avg_weekly_sales_at_least": "no"}
    assert _service_answers(seeded, "KRM2D7XQ5A", [OVERDUE]) == {"no_overdue_debt": "yes"}  # D2 debts, none overdue
    d4 = _service_answers(seeded, "SLN4T8WQ3Z", [{**SALES, "value": "1.00"}, {**WEEKS, "value": "2"}, OVERDUE])
    assert d4 == {"avg_weekly_sales_at_least": "insufficient_information", "weeks_recorded_at_least": "yes",
                  "no_overdue_debt": "insufficient_information"}  # 2 weeks; debts not declared
    assert _service_answers(seeded, "SLN4T8WQ3Z", [{**WEEKS, "value": "3"}]) == {"weeks_recorded_at_least": "no"}
    farm = _service_answers(seeded, "R3FARM8DMB", [{**SALES, "value": "1.00"}, OVERDUE])
    assert farm == {"avg_weekly_sales_at_least": "not_applicable", "no_overdue_debt": "yes"}


@pytest.mark.parametrize("sections,benchmarks", [
    (S, []),                                                            # section without questions
    (S[:2], [OVERDUE]),                                                 # questions without section
    (S, [OVERDUE, OVERDUE]),                                            # duplicate kind
    (S, [{**OVERDUE, "value": "1"}]),                                   # no value for this kind
    (S, [{**WEEKS, "value": 9}]),                                       # beyond the 8-week window
    (S, [{**WEEKS, "value": "2.5"}]),
    (S, [{**SALES, "value": "0.50"}]),
    (S, [{**SALES, "value": "10.001"}]),
    (S, [{**OVERDUE, "extra": 1}]),                                     # extra field
    (S, [{"kind": "credit_score_at_least", "value": 1}]),               # unknown kind
    (S, [SALES, WEEKS, OVERDUE, {**SALES, "value": "2.00"}]),           # more than 3
])
def test_bad_questions_rejected(seeded, client, sections, benchmarks) -> None:
    login(client, NASRIN, DEMO_PW)
    r = ask(client, "7KQ2M9XA4P", benchmarks, sections)
    assert r.status_code == 422, r.text


def test_owner_cannot_add_unasked_benchmarks_and_other_org_404(seeded, make_client) -> None:
    lender, own = make_client(), make_client()
    login(lender, NASRIN, DEMO_PW)
    assert ask(lender, "7KQ2M9XA4P", [], S[:2]).status_code == 202
    p = as_owner(own)
    rid, _ = assess(own, p["id"])
    row = pending(own, p["id"])
    assert row["benchmarks"] == []
    r = approve(own, p["id"], row["id"], rid, S)
    assert r.status_code == 422 and r.json()["error"]["fields"]["approved_sections"] == "benchmark.err.not_asked"

    _, row2 = share(make_client, "KRM2D-7XQ5A", "01900000002", "Karim Variety Store", [OVERDUE])
    other = make_client()
    login(other, OTHER_ORG, DEMO_PW)
    assert other.get(f"/api/v1/lender/cases/{row2['id']}").status_code == 404
