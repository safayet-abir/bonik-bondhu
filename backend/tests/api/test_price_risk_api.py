"""SUG-67 through the real API on the real seed, with a fixture price-risk table:
learned % reaches the scenarios, code computes the money, status never changes (DEC-30).
(The same seed without a table = test_risk_p4 goldens, i.e. the assumed-15% fallback.)"""
from __future__ import annotations

import pytest

from app.core.clock import today
from app.services import price_risk_service, yield_risk_service
from tests.api.test_risk_p4 import FORBIDDEN, assess, by, demo_profile, seeded  # noqa: F401  (fixture)
from tests.unit.test_price_risk import COMMODITIES, months


@pytest.fixture()
def table(seeded):
    until = f"{today().year}-{today().month:02d}"
    flat = {"rise": ["0.100"] * 6, "fall": ["-0.100"] * 6}
    price_risk_service.set_table({
        "schema": "bb-price-risk-v1", "method": {"rise": "M1 gradient boosting", "fall": "B1 history by commodity"},
        "data_until": until, "commodities": COMMODITIES,
        **{side: {c: {"national": months(v), "Dhaka": months(v)} for c in COMMODITIES} for side, v in flat.items()}})
    yield until
    price_risk_service.set_table(None)


def test_d1_shop_price_rise_from_model(table, client) -> None:
    p = demo_profile(client, "01900000001", "Rahim Store")  # grocery, Dhaka
    a = assess(client, p["id"])
    assert a["status"] == "ready_for_lender_review"
    pr = by(a["scenarios"], "input_price_rise")
    assert {k: pr["parameters"][k] for k in ("pct", "source", "division", "horizon_months", "data_until", "share")} == \
        {"pct": "0.100", "source": "model", "division": "Dhaka", "horizon_months": 3, "data_until": table,
         "share": "0.6500"}
    # +10% instead of +15%: smaller hit than the golden -50635.67, computed by the same engine
    assert pr["status"] == "computed" and float(pr["result"]["min_balance_after_payment"]) > -50635.67
    assert by(a["scenarios"], "supplier_delay", days=7)["result"]["first_shortfall"]["balance_after"] == "623.10"
    assert not any(w in str(a).lower() for w in FORBIDDEN)


def test_d3_harvest_price_fall_from_model(table, client) -> None:
    p = demo_profile(client, "01900000001", "Rahim Rice Farm")  # Rice, Dhaka/Dhamrai
    a = assess(client, p["id"])
    assert a["status"] == "ready_for_lender_review"
    fall = by(a["scenarios"], "harvest_price_fall")
    assert (fall["parameters"]["pct"], fall["parameters"]["source"], fall["parameters"]["division"]) == \
        ("0.100", "model", "Dhaka")
    assert 1 <= fall["parameters"]["horizon_months"] <= 6
    # golden D3: available 64,600 at low price 75,600 income; -10% price -> 64,600 - 7,560
    assert (fall["result"]["available_at_due_date"], fall["result"]["surplus_or_shortfall"]) == ("57040.00", "14640.00")
    # unchanged scenarios keep their assumed severities
    assert by(a["scenarios"], "yield_shortfall")["parameters"] == {"pct": "0.20", "source": "assumed"}
    assert by(a["scenarios"], "input_price_rise")["parameters"] == {"pct": "0.15"}


def test_stale_table_falls_back_to_assumed(seeded, client) -> None:
    t = {"schema": "bb-price-risk-v1", "method": {"rise": "M1", "fall": "B1"}, "data_until": "2020-01",
         "commodities": COMMODITIES,
         **{side: {c: {"national": months([v] * 6)} for c in COMMODITIES} for side, v in (("rise", "0.1"), ("fall", "-0.1"))}}
    price_risk_service.set_table(t)
    try:
        p = demo_profile(client, "01900000001", "Rahim Store")
        pr = by(assess(client, p["id"])["scenarios"], "input_price_rise")
        assert (pr["parameters"]["pct"], pr["parameters"]["source"]) == ("0.15", "assumed")
        assert pr["result"]["min_balance_after_payment"] == "-50635.67"  # golden D1
    finally:
        price_risk_service.set_table(None)


def test_d3_yield_shortfall_from_model(seeded, client) -> None:  # SUG-68
    yield_risk_service.set_table({
        "schema": "bb-yield-risk-v1", "method": "M1 gradient boosting", "data_until": today().year,
        "district_to_area": {"Dhaka": "Dhaka"},
        "fall": {s: {"Dhaka": "-0.100", "national": "-0.050"} for s in ("Aus", "Aman", "Boro")}})
    try:
        p = demo_profile(client, "01900000001", "Rahim Rice Farm")  # Rice, boro, Dhaka
        a = assess(client, p["id"])
        assert a["status"] == "ready_for_lender_review"
        y = by(a["scenarios"], "yield_shortfall")
        assert {k: y["parameters"][k] for k in ("pct", "source", "season", "area", "scope")} == {
           "pct": "0.100", "source": "model", "season": "Boro", "area": "Dhaka", "scope": "area_average"}
        # golden D3: 64,600 available at the low output; -10% output -> 64,600 - 7,560 (same engine)
        assert (y["result"]["available_at_due_date"], y["result"]["surplus_or_shortfall"]) == ("57040.00", "14640.00")
        # the news flood proposal keeps its own assumed 20% (a known flood, not a typical bad year)
        flood = by(a["scenarios"], "yield_shortfall", origin="news")
        assert (flood["parameters"]["pct"], flood["status"]) == ("0.20", "proposed")
    finally:
        yield_risk_service.set_table(None)


def test_potato_yield_shortfall_from_crops_model(seeded, client) -> None:  # SUG-70
    flat = {"Dhaka": "-0.100", "national": "-0.050"}
    yield_risk_service.set_table(None, {
        "schema": "bb-yield-risk-v1", "method": "M1 gradient boosting", "data_until": today().year,
        "district_to_area": {"Dhaka": "Dhaka"}, "fall": {"Potato": flat, "Jute": flat}})
    try:
        p = demo_profile(client, "01900000001", "Rahim Rice Farm")  # Dhaka
        base = f"/api/v1/profiles/{p['id']}/seasons"
        sid = client.get(base).json()["items"][0]["id"]
        assert client.patch(f"{base}/{sid}", json={"crop_name": "আলু"}).status_code == 200
        a = assess(client, p["id"])
        assert a["status"] == "ready_for_lender_review"  # a what-if never changes the status (DEC-30)
        y = by(a["scenarios"], "yield_shortfall")
        assert {k: y["parameters"][k] for k in ("pct", "source", "crop", "area", "scope")} == {
           "pct": "0.100", "source": "model", "crop": "Potato", "area": "Dhaka", "scope": "area_average"}
        assert (y["result"]["available_at_due_date"], y["result"]["surplus_or_shortfall"]) == ("57040.00", "14640.00")
    finally:
        yield_risk_service.set_table(None)
