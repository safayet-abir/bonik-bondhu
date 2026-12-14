"""Government market prices (SUG-77) with a made-up copy of the source: units, dates, crop match, plan comparison,
holidays, district without a list, site down. No test calls the real site."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.ai import reader, templates
from app.ai.tools import Toolbox
from app.config import get_settings
from app.core.clock import today
from app.models import BusinessProfile
from app.services import market_service
from tests.api.test_ai_p6 import Fake, tool_call, use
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
    monkeypatch.setattr(reader, "answer", lambda *_: None)  # the hosted-model path; reader: test_reader.py
    monkeypatch.setattr(reader, "pick", lambda *_: (None, None))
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


# --- the advisor answers from the same list (SUG-78) ------------------------------------------------------------
def ask(client, pid, text):
    r = client.post(f"{V1}/profiles/{pid}/advisor/messages", json={"message": text, "history": []})
    assert r.status_code == 200, r.text
    return r.json()


def test_price_question_is_answered_by_code_even_with_ai_off(client, source, monkeypatch):
    source.days[(47, iso(0))] = [day_row(4, ("2000", "2200"), ("25", "30")), day_row(6, ("3000", "3100"))]
    source.days[(47, iso(7))] = [day_row(4, ("1900", "2100"), ("25", "30"))]
    owner(client)
    pid = create_profile(client, district="Dhaka")["id"]
    use(monkeypatch)  # no provider at all
    r = ask(client, pid, "আজ আলুর দাম কত?")
    assert (r["mode"], r["grounded"], r["tools_used"]) == ("list", True, ["get_market_prices"])
    assert "আলু (দেশীয়): পাইকারি কেজি Tk ২০–২২ (মণ Tk ৮০০–৮৮০), ৭ দিন আগের চেয়ে ৫.০% বেশি; খুচরা কেজি Tk ২৫–৩০" in r["reply"]
    assert "মিষ্টি আলু" not in r["reply"] and "(ঢাকা, " in r["reply"]
    assert ask(client, pid, "aj alur dam koto")["reply"] == r["reply"]  # Bangla typed in Latin letters: a Bangla answer
    en = ask(client, pid, "What is the price of potato?")
    assert en["mode"] == "list" and "wholesale kg Tk 20–22 (maund of 40 kg Tk 800–880), 5.0% higher than a week before" in en["reply"]


def test_model_only_says_what_is_asked_and_code_writes_the_price(client, source, monkeypatch):
    source.days[(47, iso(0))] = [day_row(4, ("2000", "2200"), ("25", "30"))]
    owner(client)
    pid = create_profile(client, district="Dhaka")["id"]
    fake = Fake(tool_call("get_market_prices", item="আলু"), "আলুর দাম Tk ৯৯ হোলসেল।",
                tool_call("get_market_prices", item="গোলাপ"), "গোলাপ Tk ৫০।")
    use(monkeypatch, fake)
    r = ask(client, pid, "সিঙ্গারার প্রধান সবজিটা এখন বাজারে কেমন যাচ্ছে?")
    assert r["mode"] == "list" and "Tk ২০–২২" in r["reply"] and "৯৯" not in r["reply"]
    out = json.loads(next(m for m in fake.calls[1]["messages"] if m["role"] == "tool")["content"])
    assert out["goods"][0]["list_date"] == iso(0) and "not a live price" in out["label"]
    none = ask(client, pid, "গোলাপ ফুলের দাম কত?")
    assert none["reply"].startswith("সরকারি তালিকায় এই পণ্য পাইনি") and "৫০" not in none["reply"]


def test_sell_question_gives_the_price_and_leaves_the_decision(client, source, monkeypatch):
    source.days[(47, iso(0))] = [day_row(1, ("2500", "2600"))]
    pid = farm(client)
    use(monkeypatch)
    for q in ("এখন ধান বেচব নাকি অপেক্ষা করব?", "আমার ফসল এখন বেচলে কেজি কত পাব?"):
        r = ask(client, pid, q)
        assert "Tk ২৫–২৬" in r["reply"] and "আপনি ধরেছিলেন কেজি Tk ২৪: পাইকারি দামের চেয়ে কম।" in r["reply"]
        assert "কখন বেচবেন সেটা আপনার সিদ্ধান্ত" in r["reply"]


def test_lookup_place_own_crop_unknown_goods_and_site_down(client, source, monkeypatch):
    source.days[(47, iso(0))] = [day_row(1, ("2500", "2600")), day_row(2, ("2000", "2100")), day_row(4, ("2000", "2200"))]
    source.days[(33, iso(0))] = [day_row(4, ("1800", "1900"))]
    pid = farm(client)
    engine = create_engine(get_settings().DATABASE_URL)
    with Session(engine) as db:
        tb = Toolbox(db, db.get(BusinessProfile, uuid.UUID(pid)), "bn")
        prices = lambda **a: tb.data("get_market_prices", a)  # noqa: E731
        names = lambda d: [(g["name"], g["place"], g["wholesale"]["low"]) for g in d["goods"]]  # noqa: E731
        assert names(prices(item="বরিশালে আলুর দাম কত?")) == [("আলু (দেশীয়)", "বরিশাল", "18.00")]
        assert names(prices(item="আলু", district="Barisal")) == [("আলু (দেশীয়)", "বরিশাল", "18.00")]
        own = prices()
        assert names(own) == [("ধান - বোরো- সরু", "ঢাকা", "25.00")]
        assert own["own_planned_price_per_kg"] == {"expected": "24.00", "compared_with_wholesale": "below"}
        assert names(prices(item="ধানের দাম"))[0][0] == "ধান - বোরো- সরু"  # both paddies, the farmer's own first
        assert names(prices(item="চালের দাম")) == [] or all("ধান" not in n for n, *_ in names(prices(item="চালের দাম")))
        assert prices(item="গোলাপ ফুল")["goods"] == [] and "goods" in prices(item="কিস্তি কত")
        assert templates.answer("market_prices", tb, "bn", "গোলাপ ফুলের দাম কত?").startswith("সরকারি তালিকায় এই পণ্য পাইনি")
        market_service.reset_cache()
        source.down = True
        assert prices(item="আলু") == {"error": "not_available"}
        assert "সাড়া দিচ্ছে না" in templates.answer("market_prices", tb, "bn", "আলুর দাম কত?")
    engine.dispose()


@pytest.mark.parametrize("question,key", [
    ("আজ আলুর দাম কত?", "market_prices"), ("বাজারদর জানতে চাই", "market_prices"), ("aj alur dam koto", "market_prices"),
    ("What is the market price of onion?", "market_prices"), ("এই মাসে বিক্রি কত?", "money_this_month"),
    ("দাম বাড়লে আমার কিস্তি মিলবে?", "next_week_installments"), ("দাম বাড়লে কী হবে?", None), ("How much did I sell today?", None), ("Should I sell now or wait?", "market_prices"), ("রাজশাহীতে চালের বাজার কেমন?", "market_prices"),
    ("সয়াবিন তেলের দাম কি গত সপ্তাহের চেয়ে বেড়েছে?", "market_prices"), ("peyajer dam bere gese naki", "market_prices"),
    ("চালের দাম নিয়ে কোনো খবর আছে?", "news_latest"), ("ধানের দাম কমলে কী হবে?", None), ("এই মাসে কত টাকা বেচেছি?", None),
    ("এই মৌসুমে কেজিপ্রতি কত দামে আমার খরচ ওঠে?", "money_this_month"),
    ("আমার কেজিপ্রতি খরচ ওঠার দাম কত?", "money_this_month"),
    ("dhan koto kore bechle amar gaye lagbe na, mane loss hobe na?", None)])
def test_fixed_answer_is_picked_by_the_question(question, key):
    assert templates.asked_about(question) == key


def test_half_empty_morning_list_gives_the_last_full_day(client, source, monkeypatch):
    """14 Dec, 10 am: 147 of about 270 goods had a price and paddy had none, so the farmer read "not found"."""
    full = [{"price_date": iso(1), "commodity_id": i, "a_w_lowestPrice": "2500", "a_w_howestPrice": "2600"} for i in (1, 2, 4)]
    real = Source.__call__

    def morning(self, request):
        r = real(self, request)
        if not request.url.path.endswith("daily-price-scroll"):
            return r
        return httpx.Response(200, json={"data": [{"price_date": iso(0), "commodity_id": 4, "a_r_lowestPrice": "25", "a_r_howestPrice": "26"}],
                                         "datasWholeSale": [], "prevPrice": full})

    monkeypatch.setattr(Source, "__call__", morning)
    body = get(client, farm(client))
    assert (body["scope"], body["price_date"]) == ("national", iso(1)) and [i["id"] for i in body["crops"][0]["items"]] == [1]


def test_half_empty_district_list_gives_the_last_full_day(client, source):
    source.days[(47, iso(0))] = [day_row(4, ("2100", "2300"))]
    source.days[(47, iso(1))] = [day_row(1, ("2500", "2600")), day_row(4, ("2000", "2200"))]
    body = get(client, farm(client))
    assert (body["scope"], body["price_date"]) == ("district", iso(1)) and body["crops"][0]["items"][0]["scope"] == "district"
