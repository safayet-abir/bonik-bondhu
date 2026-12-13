"""SUG-76: a lender tries its own terms on the shared copy, and keeps a private checklist."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text

from app.engine import terms
from app.engine.baseline import Baseline
from app.engine.projection import shop_due_date_checks
from app.engine.schedules import new_loan_schedule
from tests.api.test_consent_p5 import (DEMO_PW, NASRIN, OTHER_ORG, approve, as_owner, assess, pending,  # noqa: F401
                                       request_access, seeded, shared)
from tests.helpers import login

D = Decimal


@pytest.fixture()
def case(shared):  # noqa: F811
    shared["l"] = f"/api/v1/lender/cases/{shared['cid']}"
    shared["file"] = shared["lender"].get(shared["l"]).json()
    fr = shared["file"]["snapshot"]["sections"]["financing_request"]
    shared["base"] = fr["assessment"]["base_result"]
    shared["try"] = lambda **kw: shared["lender"].post(shared["l"] + "/try-terms", json={
        "amount": "200000", "interest_fees": "16000", "installments": 12, "frequency": "weekly",
        "first_due_date": fr["proposal"]["first_due_date"], **kw})
    return shared


def test_the_owners_own_terms_give_the_owners_own_balances(case) -> None:
    r = case["try"]()
    assert r.status_code == 200, r.text
    r = r.json()
    assert [(c["date"], c["balance_after"], c["paid"]) for c in r["checks"]] == \
           [(c["date"], c["balance_after"], c["paid"]) for c in case["base"]["checks"]]
    assert r["min_balance_after_payment"] == "21626.22" and r["fits"] is True
    assert r["label"] == "lender_what_if_not_an_offer"


def test_fewer_bigger_installments_fall_short(case) -> None:
    r = case["try"](installments=4).json()
    assert [i["amount"] for i in r["installments"]] == ["54000.00"] * 4
    # start 15,000 + 8 days x (25,000/7 - 15,000 x 12/365) - 54,000
    want = D(15000) + 8 * (D(25000) / 7 - D(15000) * 12 / 365) - 54000
    assert D(r["checks"][0]["balance_after"]) == want.quantize(D("0.01")) and r["fits"] is False
    assert r["first_shortfall"]["date"] == r["checks"][0]["date"]
    after = case["lender"].get(case["l"]).json()
    assert after["snapshot"] == case["file"]["snapshot"] and after["consent"]["hash_verified"]  # nothing saved


def test_payments_after_the_window_are_never_a_yes(case) -> None:
    r = case["try"](installments=20).json()
    assert r["beyond_window"] > 0 and r["fits"] is None and r["first_shortfall"] is None


@pytest.mark.parametrize("change,field", [
    ({"amount": "0"}, "amount"), ({"amount": "-5"}, "amount"), ({"interest_fees": "-1"}, "interest_fees"),
    ({"installments": 61}, "installments"), ({"first_due_date": "2020-01-01"}, "first_due_date"),
    ({"first_due_date": None}, "first_due_date")])
def test_bad_terms(case, change, field) -> None:
    r = case["try"](**change)
    assert r.status_code == 422 and field in r.json()["error"]["fields"]


def test_farm_terms_change_the_amount_only(seeded, make_client) -> None:  # noqa: F811
    own, lender = make_client(), make_client()
    p = as_owner(own, "Rahim Rice Farm")
    login(lender, NASRIN, DEMO_PW)
    request_access(lender, code=p["share_code"], sections=("profile_summary", "financing_request"))
    rid, _ = assess(own, p["id"])
    cid = pending(own, p["id"])["id"]
    assert approve(own, p["id"], cid, rid, ["profile_summary", "financing_request"]).status_code == 200

    def go(amount: str, interest: str) -> dict:
        return lender.post(f"/api/v1/lender/cases/{cid}/try-terms", json={"amount": amount, "interest_fees": interest}).json()
    same = go("40000", "2400")
    assert (same["surplus_or_shortfall"], same["loan_cover_price_per_unit"], same["fits"]) == ("22200.00", "19.78", True)
    more = go("60000", "6000")  # 64,600 - 66,000; 19.78 + 23,600 / 2,700 kg
    assert (more["surplus_or_shortfall"], more["loan_cover_price_per_unit"], more["fits"]) == ("-1400.00", "28.52", False)


def test_existing_loans_keep_their_dates() -> None:
    """A shop with old loans, walked by the owner's own engine and by the lender's, must agree."""
    as_of = date(2026, 12, 1)
    b = Baseline(**{**{f: D(0) for f in Baseline.__dataclass_fields__}, "net_weekly_low": D("6123.45"),
                    "net_weekly_expected": D(8000), "purchases_weekly_expected": D(4000)})
    old = [("loan", [(as_of + timedelta(days=3 + 7 * k), D(2500)) for k in range(13)])]

    def walk(n: int, first: int) -> tuple[list, dict]:
        rows = new_loan_schedule(D(50000), D(5000), "equal_installments", n, "weekly", as_of + timedelta(days=first))
        return rows, shop_due_date_checks(as_of, b, D(40000), D(3000), D(9000), old, rows)
    _, owner = walk(7, 7)
    rows, want = walk(11, 10)
    base = {**owner, "start_balance": "40000.00", "reserve": "3000.00", "household_monthly": "9000.00",
            "horizon_end": (as_of + timedelta(days=89)).isoformat()}
    got = terms.shop(base, as_of, rows)
    assert [c["date"] for c in got["checks"]] == [c["date"] for c in want["checks"]]
    assert [c["balance_after"] for c in got["checks"]] == [c["balance_after"] for c in want["checks"]]
    assert got["first_shortfall"]["date"] == want["first_shortfall"]["date"]


def test_checklist_is_private_and_says_who(case) -> None:
    assert [k["item"] for k in case["file"]["checks"]] == ["identity", "cib", "visit", "papers", "prices", "other_loans"]
    assert all(k["state"] is None for k in case["file"]["checks"])

    def put(item: str, **kw):
        return case["lender"].put(f"{case['l']}/checks/{item}", json=kw)
    r = put("cib", state="problem", note="  two open loans at CIB ")
    assert r.status_code == 200, r.text
    row = next(k for k in r.json() if k["item"] == "cib")
    assert row["state"] == "problem" and row["note"] == "two open loans at CIB" and "Nasrin" in row["officer"] and row["at"]
    put("visit", state="ok")
    mine = next(c for c in case["lender"].get("/api/v1/lender/cases").json()["items"] if c["consent_id"] == case["cid"])
    assert (mine["checked"], mine["checks_total"]) == (2, 6)
    put("visit", state=None)  # back to "not looked at yet"
    assert sum(k["state"] is not None for k in case["lender"].get(case["l"]).json()["checks"]) == 1
    assert put("credit_score", state="ok").status_code == 422 and put("cib", state="approved").status_code == 422
    base = f"/api/v1/profiles/{case['pid']}/consents"
    seen = case["owner"].get(base).text + case["owner"].get(f"{base}/{case['cid']}/activity").text
    assert "two open loans" not in seen and "checks" not in seen  # the owner never sees it


def test_only_this_bank_and_only_while_shared(case) -> None:
    other = case["make_client"]()
    login(other, OTHER_ORG, DEMO_PW)
    body = {"amount": "1000", "interest_fees": "0"}
    assert other.post(case["l"] + "/try-terms", json=body).status_code == 404
    assert other.put(case["l"] + "/checks/cib", json={"state": "ok"}).status_code == 404
    assert case["owner"].post(case["l"] + "/try-terms", json=body).status_code == 403
    case["owner"].post(f"/api/v1/profiles/{case['pid']}/consents/{case['cid']}/revoke")
    assert case["try"]().status_code == 403
    assert case["lender"].put(case["l"] + "/checks/cib", json={"state": "ok"}).status_code == 403


def test_audit_has_no_note(case) -> None:
    case["lender"].put(case["l"] + "/checks/identity", json={"state": "problem", "note": "name differs"})
    engine = create_engine(case["db"])
    with engine.connect() as conn:
        meta = conn.execute(text("SELECT metadata FROM audit_logs WHERE action = 'lender.check'")).scalar_one()
    engine.dispose()
    assert meta == {"item": "identity", "state": "problem"}
