"""Government market prices (SUG-77) with a made-up copy of the source: units, dates, crop match, plan comparison,
holidays, district without a list, site down. No test calls the real site."""
from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal

import httpx
import pytest

from app.core.clock import today
from app.services import market_service
from tests.helpers import create_profile, owner

V1 = "/api/v1"
GOODS = [  # id, group, en, bn, wholesale unit, retail unit
    (1, 26, "Paddy-Boro-Narrow", "ধান - বোরো- সরু", 1, 2), (2, 26, "Paddy - Amon - Hybrid - Coarse", "ধান - আমন - হাইব্রিড - মোটা", 1, 2),
    (3, 26, "Rice-Boro-Fine", "চাল -বোরো - সরু", 1, 2), (4, 43, "Potato (Local)", "আলু (দেশীয়)", 1, 2),
    (5, 43, "Potatoes-imported", "আলু-আমদানিকৃত", 1, 2), (6, 43, "Sweet Potato", "মিষ্টি আলু", 1, 2), (7, 39, "Egg", "ডিম", 8, 5)]
LISTS = {
    "commodityNameList": [{"value": i, "commodity_group_id": g, "text_en": en, "text_bn": bn, "unit_whole_sale": w, "unit_retail": r}
                          for i, g, en, bn, w, r in GOODS],
    "commodityGroupList": [{"value": 26, "text_en": "Foodgrains", "text_bn": "খাদ্যশস্য"}, {"value": 43, "text_en": "Vegetable", "text_bn": "সবজি"},
                           {"value": 39, "text_en": "Egg", "text_bn": "ডিম"}, {"value": 45, "text_en": "Fertilizer", "text_bn": "সার"}],
    "measurementUnitList": [{"value": 1, "text_en": "Quintal", "text_bn": "কুইন্টাল"}, {"value": 2, "text_en": "Kilogram", "text_bn": "কিলোগ্রাম"},
                            {"value": 8, "text_en": "100 pieces\r\n", "text_bn": "১০০ পিছ"}, {"value": 5, "text_en": "4 Pieces", "text_bn": "৪ পিছ"}],
    "districtList": [{"value": 47, "division_id": 6, "text_en": "Dhaka", "text_bn": "ঢাকা"}, {"value": 33, "division_id": 4, "text_en": "Barisal", "text_bn": "বরিশাল"}],
    "marketList": [{"value": 1, "district_id": 47, "upazila_id": 493}, {"value": 2, "district_id": 33, "upazila_id": 9}]}


def day_row(cid, w=None, r=None):
    return {"commodity_id": cid, **({"w_lowestPrice": w[0], "w_highestPrice": w[1]} if w else {"w_lowestPrice": None, "w_highestPrice": "0"}),
            **({"r_lowestPrice": r[0], "r_highestPrice": r[1]} if r else {})}


class Source:
    def __init__(self):
        self.days: dict[tuple[int, str], list[dict]] = {}
        self.down, self.sent = False, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        if self.down:
            return httpx.Response(502)
        if request.url.path.endswith("common-all-dropdowns"):
            return httpx.Response(200, json={"success": True, "data": LISTS})
        if request.url.path.endswith("daily-price-scroll"):
            d = today().isoformat()
            return httpx.Response(200, json={"success": True, "data": [{"price_date": d, "commodity_id": 1, "a_r_lowestPrice": "27.75", "a_r_howestPrice": "28.50"}],
                                             "datasWholeSale": [{"price_date": d, "commodity_id": 1, "a_w_lowestPrice": "2500.00", "a_w_howestPrice": "2600.00"}]})
        q = json.loads(request.content)
        rows = self.days.get((q["district_id"][0], q["price_date"]))
        return httpx.Response(200, json={"success": True, "data": rows} if rows else {"success": False, "message": "data Not found!"})


@pytest.fixture()
def source(clean_db, monkeypatch):
    s = Source()
    monkeypatch.setattr(market_service, "_client", lambda: httpx.Client(transport=httpx.MockTransport(s)))
    market_service.reset_cache()
    yield s
    market_service.reset_cache()


def farm(client, crop="Boro rice", season="boro", expected="24.00", district="Dhaka"):
    owner(client)
    pid = create_profile(client, "Farm", "crop_farm", district=district, upazila="Dhamrai")["id"]
    d = today()
    r = client.post(f"{V1}/profiles/{pid}/seasons", json={
        "crop_name": crop, "season_name": season, "area_value": "1", "area_unit": "acre",
        "sowing_date": (d - timedelta(days=30)).isoformat(), "expected_harvest_date": (d + timedelta(days=90)).isoformat(),
        "expected_output_low": "1000", "expected_output_expected": "1200", "expected_output_high": "1500",
        "expected_price_low": "20.00", "expected_price_expected": expected, "expected_price_high": "40.00"})
    assert r.status_code == 201, r.text
    return pid


def get(client, pid, q=""):
    r = client.get(f"{V1}/profiles/{pid}/market-prices{q}")
    assert r.status_code == 200, r.text
    return r.json()


def iso(back: int) -> str:
    return (today() - timedelta(days=back)).isoformat()


def test_latest_day_units_change_and_groups(client, source):
    # no list today or yesterday (holiday): the last day's list is shown with its own date
    source.days[(47, iso(2))] = [day_row(4, ("2000", "2200"), ("25", "30")), day_row(7, ("1000", "1100"), ("48", "45")), day_row(999, ("1", "2"))]
    source.days[(47, iso(10))] = [day_row(4, ("1900", "2100"), ("25", "30"))]  # a week earlier had none: up to 2 days before that
    owner(client)
    pid = create_profile(client, district="ঢাকা")["id"]
    body = get(client, pid)
    assert (body["price_date"], body["scope"], body["district_id"], body["crops"]) == (iso(2), "district", 47, [])
    assert [g["name_en"] for g in body["groups"]] == ["Vegetable", "Egg"]
    egg, potato = body["items"]
    assert potato["wholesale"] == {"low": "20.00", "high": "22.00", "per_kg": True, "unit_bn": "কিলোগ্রাম", "unit_en": "Kilogram", "change_pct": "5.0"}
    assert potato["retail"]["change_pct"] == "0.0"
    assert egg["wholesale"]["unit_en"] == "100 pieces" and not egg["wholesale"]["per_kg"] and egg["wholesale"]["change_pct"] is None
    assert (egg["retail"]["low"], egg["retail"]["high"]) == ("45.00", "48.00")  # low and high swapped at the source


@pytest.mark.parametrize("expected,position", [("24.00", "below"), ("25.50", "within"), ("26.01", "above")])
def test_own_crop_next_to_own_plan(client, source, expected, position):
    source.days[(47, iso(0))] = [day_row(1, ("2500", "2600")), day_row(2, ("2000", "2100")), day_row(3, ("6000", "6500"))]
    crop = get(client, farm(client, expected=expected))["crops"][0]
    assert [i["id"] for i in crop["items"]] == [1]  # Boro paddy; not Aman paddy, not milled rice
    assert crop["plan"] == {"expected": expected, "market_low": "25.00", "market_high": "26.00", "position": position}


def test_crop_not_sold_in_district_uses_country_average_and_says_so(client, source):
    source.days[(47, iso(0))] = [day_row(4, ("2000", "2200"))]
    crop = get(client, farm(client))["crops"][0]
    assert [(i["id"], i["scope"], i["wholesale"]["low"]) for i in crop["items"]] == [(1, "national", "25.00")]


def test_potato_is_not_sweet_or_imported(client, source):
    source.days[(47, iso(0))] = [day_row(i, ("2000", "2200")) for i in (4, 5, 6)]
    assert [i["id"] for i in get(client, farm(client, "আলু", "winter_vegetables"))["crops"][0]["items"]] == [4]


def test_unknown_crop_has_no_made_up_price(client, source):
    crop = get(client, farm(client, "গোলাপ ফুল", "other"))["crops"][0]
    assert crop["items"] == [] and crop["plan"] is None


def test_district_without_a_list_and_district_choice(client, source):
    source.days[(47, iso(0))] = [day_row(4, ("2000", "2200"))]
    pid = farm(client, district="বরিশাল")
    body = get(client, pid)
    assert (body["scope"], body["district_id"], [i["id"] for i in body["items"]]) == ("national", 33, [1])
    assert get(client, pid, "?district_id=47")["scope"] == "district"
    assert get(client, pid, "?district_id=0")["scope"] == "national"
    assert client.get(f"{V1}/profiles/{pid}/market-prices?district_id=999").status_code == 422


def test_site_down_is_said_and_old_list_is_kept(client, source, monkeypatch):
    owner(client)
    pid = create_profile(client, district="Dhaka")["id"]
    source.down = True
    r = client.get(f"{V1}/profiles/{pid}/market-prices")
    assert r.status_code == 503 and r.json()["error"]["message_key"] == "market.err.down"
    n = len(source.sent)
    client.get(f"{V1}/profiles/{pid}/market-prices")
    assert len(source.sent) == n  # not asked again at once
    source.down = False
    market_service.reset_cache()
    source.days[(47, iso(0))] = [day_row(4, ("2000", "2200"))]
    first = get(client, pid)
    source.down = True
    market_service._cache.update({k: (0.0, v) for k, (_, v) in market_service._cache.items()})  # every copy is old now
    assert get(client, pid) == first


def test_nothing_about_the_owner_leaves_and_no_check_reads_it(client, source):
    source.days[(47, iso(0))] = [day_row(1, ("2500", "2600"))]
    pid = farm(client, crop="Boro rice")
    season = client.get(f"{V1}/profiles/{pid}/seasons").json()
    version = client.get(f"{V1}/profiles/{pid}").json()
    get(client, pid)
    sent = " ".join(f"{r.url} {r.content.decode()} {dict(r.headers)}" for r in source.sent)
    assert pid not in sent and "Farm" not in sent and "bb_session" not in sent and "example.com" not in sent
    assert client.get(f"{V1}/profiles/{pid}/seasons").json() == season and client.get(f"{V1}/profiles/{pid}").json() == version
    assert Decimal(season["items"][0]["expected_price_expected"]) == 24


def test_other_owner_gets_404(client, make_client, source):
    pid = farm(client)
    other = make_client()
    owner(other, 2)
    assert other.get(f"{V1}/profiles/{pid}/market-prices").status_code == 404
