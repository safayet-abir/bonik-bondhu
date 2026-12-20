"""demo.freshen: days after a reset the DEMO stories are the seeded ones again, and nothing a visitor did is lost."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app import demo, demo_extra
from app.core import clock
from tests.api.test_assessment_p3 import DEMO_PW, assess, demo_profile
from tests.helpers import create_profile, login, owner

OLD = "2026-01-05"


@pytest.fixture()
def db(clean_db: str):
    engine = create_engine(clean_db)
    with Session(engine) as s, s.begin():
        demo.seed(s.connection(), DEMO_PW)
        demo_extra.seed_extra(s, DEMO_PW)
    yield engine
    engine.dispose()
    clock.set_now(None)


def freshen(engine) -> int:
    with Session(engine) as s, s.begin():
        return demo.freshen(s)


def q(engine, sql: str):
    with engine.connect() as c:
        return c.execute(text(sql)).all()


def add_sale(c, pid: str, day: str) -> str:
    r = c.post(f"/api/v1/profiles/{pid}/transactions", json={"txn_type": "sale_cash", "amount": "777.00", "value_date": day})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_same_stories_twenty_days_later_and_nothing_lost(db, make_client) -> None:
    assert freshen(db) == 0  # the day of the reset: nothing to move

    visitor = make_client()
    owner(visitor)
    own = create_profile(visitor)["id"]
    add_sale(visitor, own, OLD)
    rahim = make_client()
    store = demo_profile(rahim, "01900000001", "Rahim Store")["id"]
    before = assess(rahim, store)
    mine = add_sale(rahim, store, OLD)  # a judge tries an entry on the demo shop
    reports = q(db, "SELECT id, snapshot::text, snapshot_sha256 FROM shared_reports ORDER BY id")
    counts = [q(db, f"SELECT count(*) FROM {t}") for t in ("transactions", "users", "consents", "financing_requests")]
    farm = "SELECT s.sowing_date, r.first_due_date, d.next_due_date FROM business_profiles p " \
           "JOIN farming_seasons s ON s.profile_id = p.id JOIN financing_requests r ON r.profile_id = p.id " \
           "JOIN debt_facilities d ON d.profile_id = p.id WHERE p.share_code = 'R3FARM8DMB'"
    boro = q(db, farm)

    clock.set_now(clock.utcnow() + timedelta(days=20))
    c = make_client()
    stale = demo_profile(c, "01900000001", "Rahim Store")["id"]
    assert assess(c, stale)["status"] != "ready_for_lender_review"  # the problem: the story breaks by itself

    assert freshen(db) == 20
    assert freshen(db) == 0

    after = assess(c, store)
    assert after["status"] == before["status"] == "ready_for_lender_review"
    for k in ("flags", "missing_items", "funding_gap", "request_minus_gap"):
        assert after[k] == before[k], k
    assert "21626.22" in json.dumps(after["base_result"])  # golden D1 (Testing §4)
    farm_p = next(p for p in c.get("/api/v1/profiles").json()["items"] if p["display_name"] == "Rahim Rice Farm")
    assert assess(c, farm_p["id"])["status"] == "ready_for_lender_review" and q(db, farm) == boro

    for phone, name, status in (("01900000002", "Karim Variety Store", "not_affordable_base_case"),
                                ("01900000004", "Selina Tailoring", "insufficient_information")):
        o = make_client()
        assert assess(o, demo_profile(o, phone, name)["id"])["status"] == status

    # Checks that were up to date were made again; the lender still sees the approved case, snapshot untouched.
    last = dict(q(db, "SELECT DISTINCT ON (p.id) p.display_name, a.status FROM financial_assessments a JOIN business_profiles p "
                      "ON p.id = a.profile_id AND p.data_version = a.profile_data_version ORDER BY p.id, a.created_at DESC"))
    assert last["Nasima Bostro Bitan"] == last["Monir Dhan Khet"] == last["Rokeya Sobji Khet"] == "ready_for_lender_review"
    assert last["Jamal Fol Bhandar"] == "not_affordable_base_case"
    bank = make_client()
    login(bank, "01900000112", DEMO_PW)
    assert {x["status"]: x["is_expired"] for x in bank.get("/api/v1/lender/cases").json()["items"]}["approved"] is False
    assert q(db, "SELECT id, snapshot::text, snapshot_sha256 FROM shared_reports ORDER BY id") == reports

    assert [q(db, f"SELECT count(*) FROM {t}") for t in ("transactions", "users", "consents", "financing_requests")] == counts
    kept = q(db, f"SELECT value_date::text FROM transactions WHERE id = '{mine}' OR profile_id = '{own}'")
    assert [d for (d,) in kept] == [OLD, OLD]


def test_no_demo_data_is_fine(clean_db: str) -> None:
    engine = create_engine(clean_db)
    assert freshen(engine) == 0
    engine.dispose()
