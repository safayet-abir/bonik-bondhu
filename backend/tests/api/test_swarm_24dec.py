"""Faults found by the live test of 24 Dec 2026 (fire, flood, lost answers, two people at once). One test per fault."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from app.core.clock import today
from tests.api.test_assessment_p3 import assess, demo_profile, plus, request_id, seeded  # noqa: F401  (fixture)
from tests.api.test_case_talk import at, case  # noqa: F401  (fixture)
from tests.api.test_consent_p5 import shared  # noqa: F401  (fixture)
from tests.helpers import create_lender, create_profile, login, owner

V1 = "/api/v1"


def sql(q: str, **kw):
    from app.db import get_engine
    with get_engine().begin() as conn:
        r = conn.execute(text(q), kw)
        return r.fetchall() if r.returns_rows else r.rowcount


def entry(c, pid, kind, amount, day, **kw):
    return c.post(f"{V1}/profiles/{pid}/transactions", json={
        "txn_type": kind, "amount": amount, "value_date": day, "client_request_id": str(uuid4()), **kw})


# ------------------------------------------------------------------ the fire
@pytest.mark.parametrize(("silent_days", "status", "code"), [
    (7, "ready_for_lender_review", "no_records_last_week"), (14, "insufficient_information", "recent_records_missing")])
def test_a_shop_that_went_silent_is_not_plainly_ready(seeded, client, silent_days, status, code) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    assert assess(client, pid)["status"] == "ready_for_lender_review"
    sql("DELETE FROM transactions WHERE profile_id = :p AND value_date >= :d", p=pid, d=today() - timedelta(days=silent_days))
    a = assess(client, pid)
    assert a["status"] == status and code in a["flags"] + a["missing_items"], (a["flags"], a["missing_items"])


def test_a_week_of_credit_trade_is_a_recorded_week(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    sql("DELETE FROM transactions WHERE profile_id = :p AND value_date >= :d", p=pid, d=today() - timedelta(days=7))
    assert entry(client, pid, "sale_credit", "900", plus(-2)).status_code == 201
    f = client.post(f"{V1}/profiles/{pid}/forecasts").json()
    assert f["weeks_with_records"] == 8 and f["weeks"][-1]["has_records"]
    assert "no_records_last_week" not in assess(client, pid)["flags"]


def test_unpaid_supplier_credit_is_named_until_it_is_paid_or_listed(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    assert "supplier_dues_open" not in assess(client, pid)["flags"]
    assert entry(client, pid, "purchase_credit", "90000", plus(-2)).status_code == 201
    assert "supplier_dues_open" in assess(client, pid)["flags"]
    assert entry(client, pid, "payable_payment", "90000", plus(0)).status_code == 201
    assert "supplier_dues_open" not in assess(client, pid)["flags"]


def test_a_one_time_loan_does_not_vanish_the_day_after_it_was_due(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    sql("UPDATE business_profiles SET no_debt_declared_at = NULL WHERE id = :p", p=pid)
    r = client.post(f"{V1}/profiles/{pid}/debts", json={
        "lender_type": "mohajon", "lender_label": "one time", "original_principal": "155000", "outstanding_balance": "155000",
        "installment_frequency": "single", "next_due_date": plus(-1), "is_overdue": False})
    assert r.status_code == 201, r.text
    assert assess(client, pid)["status"] == "not_affordable_base_case"


def test_a_corrected_balance_carries_todays_date(seeded, client) -> None:  # noqa: F811
    """The lender reads "still to repay, as of": an old date next to a new balance would be wrong."""
    pid = demo_profile(client, "01900000002", "Karim Variety Store")["id"]
    d = client.get(f"{V1}/profiles/{pid}/debts").json()["items"][0]
    sql("UPDATE debt_facilities SET outstanding_as_of = :d WHERE id = :i", d=today() - timedelta(days=40), i=d["id"])
    r = client.patch(f"{V1}/profiles/{pid}/debts/{d['id']}", json={"outstanding_balance": "7000"})
    assert r.status_code == 200 and r.json()["outstanding_as_of"] == today().isoformat(), r.text


# ------------------------------------------------------------------ the lost crop
def harvest(c, pid, kg, day=0):
    sid = c.get(f"{V1}/profiles/{pid}/seasons").json()["items"][0]["id"]
    sql("UPDATE farming_seasons SET sowing_date = :d WHERE id = :s", d=today() - timedelta(days=90), s=sid)
    r = c.post(f"{V1}/profiles/{pid}/seasons/{sid}/harvest", json={"actual_harvest_date": plus(day), "actual_output": kg})
    assert r.status_code == 200, r.text
    return sid


def test_nothing_harvested_is_not_ready(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Rice Farm")["id"]
    assert assess(client, pid)["status"] == "ready_for_lender_review"
    sid = harvest(client, pid, "0")
    a = assess(client, pid)
    b = a["base_result"]
    assert a["status"] == "not_affordable_base_case" and "harvest_recorded" in a["flags"]
    assert "debt_due_after_repayment" not in a["flags"]  # no debt after the due date: nothing to warn about
    assert (b["output_low"], b["income_low"], b["loan_cover_price_per_unit"]) == ("0.00", "0.00", None)
    s = client.get(f"{V1}/profiles/{pid}/seasons/{sid}/summary").json()
    assert s["income_range"]["high"] == "0.00" and s["loan_cover_price_per_kg"] is None
    # a slip of the finger can be put right
    harvest(client, pid, "2000")
    assert assess(client, pid)["base_result"]["output_low"] == "2000.00"


def test_a_sold_crop_is_not_counted_again(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Rice Farm")["id"]
    sid = harvest(client, pid, "2000")
    assert assess(client, pid)["base_result"]["income_low"] != "0.00"
    assert entry(client, pid, "sale_cash", "60000", plus(0), season_id=sid).status_code == 201
    assert assess(client, pid)["base_result"]["income_low"] == "0.00"


def test_weekly_loan_is_paid_out_of_the_cash_before_harvest(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Rice Farm")["id"]
    r = client.post(f"{V1}/profiles/{pid}/debts", json={
        "lender_type": "ngo", "lender_label": "weekly", "original_principal": "20000", "outstanding_balance": "6000",
        "installment_amount": "1000", "installment_frequency": "weekly", "next_due_date": plus(5), "is_overdue": False})
    assert r.status_code == 201, r.text
    a = assess(client, pid)
    assert a["base_result"]["debts_before_harvest"] == "6000.00" and a["base_result"]["pre_harvest_shortfall"] == "6000.00"
    assert a["status"] == "not_affordable_base_case" and "pre_harvest_cash_shortfall" in a["flags"]


def test_a_big_debt_right_after_the_last_payment_is_named(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Rice Farm")["id"]
    a = assess(client, pid)
    assert "debt_due_after_repayment" not in a["flags"]
    due = a["base_result"]["due_date"]
    r = client.post(f"{V1}/profiles/{pid}/debts", json={
        "lender_type": "mohajon", "lender_label": "after", "original_principal": "60000", "outstanding_balance": "60000",
        "installment_frequency": "single", "next_due_date": due[:8] + "31" if due[5:7] == "05" else due, "is_overdue": False})
    assert r.status_code == 201, r.text
    from datetime import date
    sql("UPDATE debt_facilities SET next_due_date = :d WHERE lender_label = 'after'", d=date.fromisoformat(due) + timedelta(days=1))
    assert "debt_due_after_repayment" in assess(client, pid)["flags"]


def test_asking_for_less_than_the_need_is_said(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    url = f"{V1}/profiles/{pid}/financing-requests/{request_id(client, pid)}"
    assert client.patch(url, json={"requested_amount": "50000"}).status_code == 200
    assert "request_below_gap" in assess(client, pid)["flags"]


# ------------------------------------------------------------------ the answer got lost, Save pressed again
def test_changed_entry_after_a_lost_answer_is_never_called_saved(client) -> None:
    owner(client)
    pid = create_profile(client)["id"]
    body = {"txn_type": "sale_cash", "amount": "503", "value_date": plus(0), "client_request_id": str(uuid4())}
    url = f"{V1}/profiles/{pid}/transactions"
    assert [client.post(url, json=body).status_code for _ in range(2)] == [201, 200]
    r = client.post(url, json=body | {"amount": "950"})
    assert r.status_code == 409 and r.json()["error"]["message_key"] == "entry.err.saved_before_change"


def test_same_loan_and_same_item_are_not_saved_twice(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    loan = {"lender_type": "ngo", "lender_label": "weekly", "original_principal": "9000", "outstanding_balance": "9000",
            "installment_amount": "500", "installment_frequency": "weekly", "next_due_date": plus(5), "is_overdue": False}
    codes = [client.post(f"{V1}/profiles/{pid}/debts", json=b).status_code for b in (loan, loan, loan | {"lender_label": "second"})]
    assert codes == [201, 409, 201]
    url = f"{V1}/profiles/{pid}/financing-requests/{request_id(client, pid)}/items"
    item = {"item_name": "Rack", "quantity": "2", "unit": "pc", "unit_price": "2000", "price_source_type": "supplier_quote"}
    assert [client.post(url, json=b).status_code for b in (item, item, item | {"quantity": "3"})] == [201, 409, 201]


def test_same_message_pressed_twice_arrives_once(case) -> None:  # noqa: F811
    for body in ("I will bring it", "I will bring it", "Tomorrow", "I will bring it"):
        r = case["owner"].post(case["o"] + "/replies", json={"body": body})
        assert r.status_code == 201, r.text
    assert [m["body"] for m in r.json()["thread"] if m["from"] == "owner"] == ["I will bring it", "Tomorrow", "I will bring it"]


def test_opening_a_step_without_a_change_keeps_the_check_fresh(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    a = assess(client, pid)
    url = f"{V1}/profiles/{pid}/financing-requests/{request_id(client, pid)}"
    assert client.patch(url, json={"requested_amount": client.get(url).json()["requested_amount"]}).status_code == 200
    assert client.get(f"{V1}/profiles/{pid}/assessments/{a['id']}").json()["is_stale"] is False


# ------------------------------------------------------------------ values the database cannot store
def test_too_big_and_unstorable_values_are_refused_not_a_crash(seeded, client) -> None:  # noqa: F811
    pid = demo_profile(client, "01900000001", "Rahim Store")["id"]
    url = f"{V1}/profiles/{pid}/financing-requests/{request_id(client, pid)}/items"
    r = client.post(url, json={"item_name": "Rice", "quantity": "1712345678", "unit": "kg", "unit_price": "1500",
                               "price_source_type": "supplier_quote"})
    assert r.status_code == 422, r.text
    r = entry(client, pid, "sale_cash", "10", plus(0), note="a\u0000b")
    assert r.status_code in (201, 422) and client.get(f"{V1}/health").status_code == 200


# ------------------------------------------------------------------ the lender's desk
def test_after_the_share_ends_the_desk_shows_only_the_shared_copy(case) -> None:  # noqa: F811
    row = case["row"]()
    assert case["owner"].post(case["o"] + "/revoke").status_code == 200
    sql("UPDATE business_profiles SET display_name = 'New private name' WHERE id = :p", p=case["pid"])
    sql("UPDATE financing_requests SET requested_amount = 777777 WHERE profile_id = :p", p=case["pid"])
    after = case["row"]()
    assert (after["applicant"]["display_name"], after["requested_amount"]) == (row["applicant"]["display_name"], row["requested_amount"])
    assert row["applicant"]["display_name"] and row["requested_amount"]


def test_decline_after_proceed_calls_the_meeting_off(case) -> None:  # noqa: F811
    assert case["decide"]("proceed").status_code == 201 and case["offer"]().status_code == 201
    assert case["decide"]("decline").status_code == 201
    m = case["owner"].get(case["o"] + "/activity").json()["meeting"]
    assert m["status"] == "cancelled"
    r = case["owner"].post(case["o"] + f"/meetings/{m['id']}/answer", json={"slot": at(2)})
    assert r.status_code == 409, r.text


def test_two_officers_asking_at_once_make_one_request(make_client) -> None:
    c = make_client()
    owner(c)
    code = create_profile(c)["share_code"]
    lenders = []
    for n in (1, 2):
        x = make_client()
        login(x, create_lender(n))
        lenders.append(x)
    ask = {"share_code": code, "requested_sections": ["profile_summary", "financing_request"]}
    with ThreadPoolExecutor(2) as pool:
        assert [f.result().status_code for f in [pool.submit(x.post, f"{V1}/lender/access-requests", json=ask) for x in lenders]] == [202, 202]
    assert sql("SELECT count(*) FROM consents")[0][0] == 1


def test_supplier_name_never_rewrites_the_result_or_the_applicant() -> None:
    import re

    from app.services.snapshot_service import _scrub_report
    names = [(re.compile("Karima"), "Supplier 1"), (re.compile("ready_for_lender_review"), "Supplier 2")]
    out = _scrub_report({"assessment": {"status": "ready_for_lender_review"}, "display_name": "Karima Store",
                         "items": [{"item_name": "Rice from Karima"}]}, names)
    assert out == {"assessment": {"status": "ready_for_lender_review"}, "display_name": "Karima Store",
                   "items": [{"item_name": "Rice from Supplier 1"}]}
