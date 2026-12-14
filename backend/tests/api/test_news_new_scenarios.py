"""News inside the whole app, on shops and farms that are NOT in the demo seed (owner, 13 Dec 2026). Every case goes the
real way: new owner -> records -> daily news job (fake RSS, our own shipped model, no vendor) -> news list -> Check ->
what-if -> owner confirms or dismisses. Headlines are made up for the test."""
from __future__ import annotations

from decimal import Decimal

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import news_feed
from app.ai import news_model
from app.ai.tools import Toolbox
from app.config import get_settings
from app.core.clock import today
from app.models import BusinessProfile, NewsEvent
from app.services import ai_service, news_service, price_risk_service, yield_risk_service
from tests.api.test_financing import iso
from tests.api.test_news_feed import _rss
from tests.helpers import create_lender, create_profile, login, owner

V1 = "/api/v1"


@pytest.fixture()
def shipped(clean_db, monkeypatch):
    """The models the live app uses; every vendor off."""
    news_model._table = news_model._UNSET
    price_risk_service._table = price_risk_service._UNSET
    yield_risk_service._table = yield_risk_service._UNSET
    monkeypatch.setattr(get_settings(), "NEWS_CLASSIFIER", "own")
    monkeypatch.setattr(ai_service, "providers", lambda feature: [])
    yield clean_db
    news_model.set_table(None)
    price_risk_service.set_table(None)
    yield_risk_service.set_table(None)


def ok(r, *codes):
    assert r.status_code in (codes or (200, 201)), r.text
    return r.json()


def run_news(db_url: str, feed: dict[str, tuple], down: bool = False):
    """One daily run. feed: start of the search text -> (headline, outlet, days ago) items; Bangla headlines
    come back from the Bangla edition only."""
    def handler(request: httpx.Request) -> httpx.Response:
        if down:
            return httpx.Response(503)
        q, bn = request.url.params["q"], request.url.params["hl"] == "bn"
        return httpx.Response(200, text=_rss(*(i for k, v in feed.items() for i in v
                                               if q.startswith(k) and bn != i[0].isascii())))

    engine = create_engine(db_url)
    with Session(engine) as db, db.begin(), httpx.Client(transport=httpx.MockTransport(handler)) as fake:
        report = news_service.import_rows(db, news_feed.collect(db, today(), fake, news_feed.classifier(),
                                                                news_feed.fallback()))
        news_service.drop_unsupported(db, news_feed.still_supported, report)
    engine.dispose()
    return report


def shop(c, n: int, *, district: str, upazila: str, category="grocery", supplier=("Sunamganj", "Chhatak", "rice"),
         sale="60000", weeks=8) -> tuple[str, str]:
    """A shop with `weeks` weeks of records: 75 % bought from the main supplier, 25 % from one next door."""
    owner(c, n)
    pid = create_profile(c, f"New Shop {n}", district=district, upazila=upazila, business_category=category,
                         household_withdrawal_monthly="6000")["id"]
    u = f"{V1}/profiles/{pid}"
    ok(c.post(f"{u}/debts/declare-none"))
    sd, su, goods = supplier
    main = ok(c.post(f"{u}/suppliers", json={"display_name": f"Secret Mahajan {n}", "goods_supplied": goods,
                                             "district": sd, "upazila": su}))["id"]
    near = ok(c.post(f"{u}/suppliers", json={"display_name": f"Secret Nearby {n}", "goods_supplied": "soap",
                                             "district": district, "upazila": upazila}))["id"]
    for k in range(1, weeks + 1):
        for ty, amt, sup in (("sale_cash", sale, None), ("purchase_cash", "30000", main),
                             ("purchase_cash", "10000", near)):
            ok(c.post(f"{u}/transactions", json={"txn_type": ty, "amount": amt, "value_date": iso(-7 * k + 2),
                                                 "supplier_id": sup}))
    rid = ok(c.post(f"{u}/financing-requests", json={"requested_amount": "50000", "purpose_text": "stock",
                                                     "purpose_category": "inventory"}))["id"]
    ok(c.post(f"{u}/financing-requests/{rid}/items", json={
        "item_name": "Stock", "quantity": "20", "unit": "sack", "unit_price": "2500",
        "price_source_type": "supplier_quote"}))
    ok(c.patch(f"{u}/financing-requests/{rid}", json={
        "associated_expenses": "0", "liquidity_buffer": "0", "cash_safely_available": "0",
        "committed_financing": "0", "current_cash_balance": "20000", "minimum_cash_reserve": "5000",
        "schedule_type": "equal_installments", "installment_count": 10, "installment_frequency": "weekly",
        "first_due_date": iso(7), "interest_fees_total": "10000"}))
    return pid, rid


def farm(c, n: int) -> tuple[str, str]:
    """One acre of potato in Pirgacha, Rangpur; loan for the seed, repaid once after harvest."""
    owner(c, n)
    pid = create_profile(c, f"New Farm {n}", "crop_farm", district="Rangpur", upazila="Pirgacha",
                         household_withdrawal_monthly="2000")["id"]
    u = f"{V1}/profiles/{pid}"
    ok(c.post(f"{u}/debts/declare-none"))
    sid = ok(c.post(f"{u}/seasons", json={
        "crop_name": "Potato", "season_name": "winter_vegetables", "area_value": "1", "area_unit": "acre",
        "sowing_date": iso(-30), "expected_harvest_date": iso(60), "expected_output_low": "8000",
        "expected_output_expected": "9000", "expected_output_high": "10000", "expected_price_low": "14",
        "expected_price_expected": "16", "expected_price_high": "18"}))["id"]
    item = ok(c.post(f"{u}/seasons/{sid}/cost-items", json={
        "category": "seed", "item_name": "Seed potato", "quantity": "600", "unit": "kg", "unit_cost": "50"}))["id"]
    rid = ok(c.post(f"{u}/financing-requests", json={"requested_amount": "30000", "purpose_text": "seed",
                                                     "purpose_category": "farm_inputs", "season_id": sid}))["id"]
    ok(c.post(f"{u}/financing-requests/{rid}/items", json={"copy_from_season_cost_item_id": item}))
    ok(c.patch(f"{u}/financing-requests/{rid}", json={
        "associated_expenses": "0", "liquidity_buffer": "0", "cash_safely_available": "0",
        "committed_financing": "0", "current_cash_balance": "15000", "minimum_cash_reserve": "2000",
        "schedule_type": "single_payment", "first_due_date": iso(75), "interest_fees_total": "2000"}))
    return pid, rid


def news(c, pid: str) -> dict[str, dict]:
    return {i["headline"]: i for i in ok(c.get(f"{V1}/profiles/{pid}/news-signals"))["items"]}


def check(c, pid: str, rid: str) -> dict:
    return ok(c.post(f"{V1}/profiles/{pid}/financing-requests/{rid}/assessments"))


def from_news(a: dict) -> list[dict]:
    return [s for s in a["scenarios"] if s["origin"] == "news"]


def test_flood_at_the_main_supplier(shipped, client) -> None:
    """Sylhet shop, rice from Chhatak: a flood there -> 7-day delay of exactly that supplier's 75 %."""
    pid, rid = shop(client, 1, district="Sylhet", upazila="Beanibazar")
    flood = "Flood submerges roads in Chhatak, Sunamganj"
    run_news(shipped, {"Chhatak": ((flood, "Dhaka Tribune", 1), (flood, "The Daily Star", 1))})
    card = news(client, pid)[flood]
    assert card["event_type"] == "flood_waterlogging" and card["matched_supplier"] == "Secret Mahajan 1"
    assert card["match_reasons"] == ["supplier_location"] and card["corroboration"] == "corroborated"
    a = check(client, pid, rid)
    assert a["status"] == "ready_for_lender_review"
    (s,) = from_news(a)
    assert s["scenario_type"] == "supplier_delay" and s["status"] == "proposed" and s["result"] is None
    assert s["parameters"]["days"] == 7 and Decimal(s["parameters"]["share"]) == Decimal("0.75")
    done = ok(client.post(f"{V1}/profiles/{pid}/scenarios/{s['id']}/confirm"))
    auto = next(x for x in a["scenarios"] if x["origin"] == "auto" and x["parameters"].get("days") == 7)
    assert done["status"] == "computed" and done["result"] == auto["result"]  # same sum as the app's own 7-day test
    assert ok(client.get(f"{V1}/profiles/{pid}/assessments/{a['id']}"))["status"] == a["status"]


def test_fire_at_the_small_supplier_uses_the_small_share(shipped, client) -> None:
    pid, rid = shop(client, 2, district="Khulna", upazila="Dumuria", supplier=("Jashore", "Abhaynagar", "oil"))
    fire = "Fire guts 25 shops at Dumuria bazar"
    run_news(shipped, {"Dumuria": ((fire, "Dhaka Tribune", 1),)})
    assert set(news(client, pid)[fire]["match_reasons"]) == {"location", "supplier_location"}
    (s,) = from_news(check(client, pid, rid))
    assert s["scenario_type"] == "supplier_delay" and Decimal(s["parameters"]["share"]) == Decimal("0.25")


def test_price_news_reaches_only_the_shops_that_sell_it(shipped, make_client) -> None:
    g, t = make_client(), make_client()
    gp, gr = shop(g, 3, district="Rajshahi", upazila="Godagari", supplier=("Naogaon", "Mohadevpur", "rice"))
    tp, tr = shop(t, 4, district="Pabna", upazila="Ishwardi", category="clothing",
                  supplier=("Narsingdi", "Madhabdi", "cloth"))
    up, sugar = "Rice prices rise by Tk 4 a kg in Dhaka", "Sugar prices jump ahead of Ramadan"
    run_news(shipped, {'"rice"': ((up, "New Age BD", 1),), '"sugar"': ((sugar, "The Daily Star BD", 2),),
                       '"onion"': (("Onion prices drop by half in Dhaka", "The Daily Star BD", 1),
                                   ("Onion prices rise in India", "The Daily Star BD", 1))})
    assert set(news(g, gp)) == {up, sugar} and news(t, tp) == {}
    (s,) = from_news(check(g, gp, gr))  # two price stories, one what-if
    assert s["scenario_type"] == "input_price_rise" and s["parameters"]["source"] != "assumed"
    assert from_news(check(t, tp, tr)) == []


def test_wrong_place_old_and_lookalike_headlines_are_not_saved(shipped, client) -> None:
    pid, rid = shop(client, 5, district="Cumilla", upazila="Daudkandi", supplier=("Feni", "Parshuram", "rice"))
    r = run_news(shipped, {
        "Daudkandi": (("Passenger bus catches fire on Daudkandi highway", "Dhaka Tribune", 1),
                      ("Procession brought out in Daudkandi by party activists", "Dhaka Tribune", 1),
                      ("Fire guts 10 shops at Homna bazar", "Dhaka Tribune", 1),
                      ("Fire guts 12 shops at Daudkandi bazar", "Dhaka Tribune", 12)),
        '"rice"': (("Rice prices remain stable in Bangladesh", "New Age BD", 1),)})
    assert r.inserted == 0 and news(client, pid) == {} and from_news(check(client, pid, rid)) == []


def test_same_story_next_day_is_one_card_and_one_what_if(shipped, client) -> None:
    pid, rid = shop(client, 6, district="Sylhet", upazila="Beanibazar")
    a1, a2 = "Transport strike: workers block highway in Chhatak", "Transport strike: Workers block highway in Chhatak!"
    run_news(shipped, {"Chhatak": ((a1, "Dhaka Tribune", 3), (a2, "New Age BD", 2),
                                   ("Flood hits Chhatak after heavy rain", "Dhaka Tribune", 1))})
    cards = news(client, pid)
    assert sorted(c["event_type"] for c in cards.values()) == ["flood_waterlogging", "hartal_road_blockade"]
    assert len(from_news(check(client, pid, rid))) == 1  # same supplier, same delay: asked once
    again = run_news(shipped, {"Chhatak": ((a1, "Dhaka Tribune", 3),)})
    assert again.inserted == 0 and len(news(client, pid)) == 2


def test_farm_flood_diesel_and_own_crop_price(shipped, client) -> None:
    pid, rid = farm(client, 7)
    flood, diesel, potato = ("Pirgacha farmland submerged as flood worsens", "Diesel prices rise by Tk 5 a litre in Dhaka",
                             "Potato prices rise to Tk 40 a kg in Bangladesh")
    run_news(shipped, {"Pirgacha": ((flood, "Dhaka Tribune", 1),), '"diesel"': ((diesel, "The Daily Star BD", 1),),
                       '"potato"': ((potato, "The Daily Star BD", 1),)})
    cards = news(client, pid)
    assert set(cards) == {flood, diesel, potato} and cards[potato]["match_reasons"] == ["commodity"]
    a = check(client, pid, rid)
    assert a["status"] == "ready_for_lender_review", a["missing_items"]
    got = {s["scenario_type"]: s for s in from_news(a)}
    assert set(got) == {"yield_shortfall", "input_price_rise"}
    assert Decimal(got["yield_shortfall"]["parameters"]["pct"]) == Decimal("0.20")
    assert got["yield_shortfall"]["news_event_id"] == cards[flood]["id"]
    assert got["input_price_rise"]["news_event_id"] == cards[diesel]["id"]  # a dearer own crop is not a cost
    done = ok(client.post(f"{V1}/profiles/{pid}/scenarios/{got['yield_shortfall']['id']}/confirm"))
    assert done["result"]["income_low"] == "89600.00"  # 8,000 kg x 0.8 x Tk 14


def test_news_never_changes_a_bad_or_missing_result(shipped, make_client) -> None:
    poor, new = make_client(), make_client()
    p1, r1 = shop(poor, 8, district="Sylhet", upazila="Beanibazar", sale="41000")
    p2, r2 = shop(new, 9, district="Sylhet", upazila="Beanibazar", weeks=2)
    before = check(poor, p1, r1)["status"], check(new, p2, r2)["status"]
    assert before == ("not_affordable_base_case", "insufficient_information")
    run_news(shipped, {"Chhatak": (("Flood hits Chhatak", "Dhaka Tribune", 1),)})
    a1, a2 = check(poor, p1, r1), check(new, p2, r2)
    assert (a1["status"], a2["status"]) == before
    assert len(from_news(a1)) == 1 and from_news(a2) == []  # nothing computed -> nothing to stress
    assert len(news(new, p2)) == 1                          # the owner still sees the news


def test_dismiss_stale_and_other_owner(shipped, make_client) -> None:
    c, other = make_client(), make_client()
    pid, rid = shop(c, 10, district="Sylhet", upazila="Beanibazar")
    owner(other, 11)
    run_news(shipped, {"Chhatak": (("Flood hits Chhatak", "Dhaka Tribune", 1),),
                       '"rice"': (("Rice prices rise in Dhaka", "New Age BD", 1),)})
    a = check(c, pid, rid)
    got = {s["scenario_type"]: s["id"] for s in from_news(a)}
    u = f"{V1}/profiles/{pid}/scenarios"
    assert other.post(f"{u}/{got['supplier_delay']}/confirm").status_code == 404
    assert ok(c.post(f"{u}/{got['supplier_delay']}/dismiss"))["status"] == "dismissed"
    assert c.post(f"{u}/{got['supplier_delay']}/confirm").status_code == 409
    ok(c.post(f"{V1}/profiles/{pid}/transactions", json={"txn_type": "operating_expense", "amount": "700",
                                                         "value_date": iso(-1)}))
    r = c.post(f"{u}/{got['input_price_rise']}/confirm")  # the records changed after the Check
    assert r.status_code == 409 and r.json()["error"]["code"] == "ASSESSMENT_STALE"


def test_news_site_down_keeps_yesterdays_news(shipped, client) -> None:
    pid, rid = shop(client, 12, district="Sylhet", upazila="Beanibazar")
    run_news(shipped, {"Chhatak": (("Flood hits Chhatak", "Dhaka Tribune", 1),)})
    r = run_news(shipped, {}, down=True)
    assert (r.inserted, r.removed) == (0, 0) and list(news(client, pid)) == ["Flood hits Chhatak"]
    assert check(client, pid, rid)["status"] == "ready_for_lender_review"


def test_owner_who_types_everything_in_bangla(shipped, client) -> None:
    """The form's own examples are "ঢাকা", "সাভার", "মুদি দোকান": the same news must reach that owner."""
    pid, rid = shop(client, 14, district="ঢাকা", upazila="সাভার", category="মুদি দোকান",
                    supplier=("গাজীপুর", "কালিয়াকৈর উপজেলা", "চাল, ডাল"))
    block, rice, fire = ("Workers block highway in Kaliakair", "Rice prices rise in Dhaka",
                         "সাভারে বাজারে আগুন, ২০ দোকান পুড়ে ছাই")
    run_news(shipped, {"Kaliakair": ((block, "Dhaka Tribune", 1),), '"rice"': ((rice, "New Age BD", 1),),
                       "Savar": ((fire, "Prothom Alo", 1),)})
    cards = news(client, pid)
    assert set(cards) == {block, rice, fire}
    assert cards[block]["matched_supplier"] == "Secret Mahajan 14" and "location" in cards[fire]["match_reasons"]
    a = check(client, pid, rid)
    assert {s["scenario_type"] for s in from_news(a)} == {"supplier_delay", "input_price_rise"}
    graph = ok(client.get(f"{V1}/profiles/{pid}/supply-graph"))
    ids = {n["label"]: n["id"] for n in graph["nodes"]}
    hit = {(e["from"], e["to"]) for e in graph["edges"]}
    assert (ids[block], ids["কালিয়াকৈর উপজেলা, গাজীপুর"]) in hit and (ids[rice], ids["চাল"]) in hit


def test_bangla_place_that_is_not_on_our_list(shipped, client) -> None:
    pid, rid = shop(client, 15, district="সিলেট", upazila="বিয়ানীবাজার", category="মুদি",
                    supplier=("সুনামগঞ্জ", "ছাতক", "চাল"))
    fire = "ছাতকে বাজারে আগুন, ২০ দোকান পুড়ে ছাই"
    run_news(shipped, {"ছাতক": ((fire, "Prothom Alo", 1), ("সাভারে বাজারে আগুন, ৯ দোকান পুড়ে ছাই", "Prothom Alo", 1))})
    assert {h: c["matched_supplier"] for h, c in news(client, pid).items()} == {fire: "Secret Mahajan 15"}
    assert [s["scenario_type"] for s in from_news(check(client, pid, rid))] == ["supplier_delay"]


def test_bangla_crop_name_gets_its_price_news(shipped, client) -> None:
    owner(client, 16)
    pid = create_profile(client, "Dhan Khet", "crop_farm", district="রংপুর", upazila="পীরগাছা")["id"]
    ok(client.post(f"{V1}/profiles/{pid}/seasons", json={
        "crop_name": "বোরো ধান", "season_name": "boro", "area_value": "1", "area_unit": "acre",
        "sowing_date": iso(-30), "expected_harvest_date": iso(60)}))
    run_news(shipped, {'"rice"': (("Rice prices rise in Dhaka", "New Age BD", 1),),
                       '"onion"': (("Onion prices rise in Dhaka", "New Age BD", 1),)})
    assert list(news(client, pid)) == ["Rice prices rise in Dhaka"]


def test_demo_news_stays_with_demo_accounts(shipped, client) -> None:
    """Live, 13 Dec: a real new owner was asked to test the fictional Kaliakair blockade."""
    pid, rid = shop(client, 17, district="Sylhet", upazila="Beanibazar")
    real = "Flood hits Chhatak"
    run_news(shipped, {"Chhatak": ((real, "Dhaka Tribune", 1),)})
    engine = create_engine(shipped)
    with Session(engine) as db, db.begin():
        db.add(NewsEvent(headline="DEMO: blockade in Chhatak (fictional)", headline_lang="en", source_name="DEMO (fictional)",
                         published_date=today(), event_type="hartal_road_blockade", districts=["Sunamganj"],
                         upazilas=["Chhatak"], sectors=[], commodities=[], source_count=1, is_demo=True,
                         curated_by="seed", dedup_key="demo-chhatak"))
    engine.dispose()
    assert list(news(client, pid)) == [real]
    (s,) = from_news(check(client, pid, rid))
    assert s["news_event_id"] == news(client, pid)[real]["id"]


def test_supply_graph_advisor_and_lender_get_the_same_news(shipped, make_client) -> None:
    c, lender = make_client(), make_client()
    pid, rid = shop(c, 13, district="Sylhet", upazila="Beanibazar")
    flood = "Flood hits Chhatak"
    run_news(shipped, {"Chhatak": ((flood, "Dhaka Tribune", 1),)})
    assert flood in str(ok(c.get(f"{V1}/profiles/{pid}/supply-graph")))
    engine = create_engine(shipped)
    with Session(engine) as db:
        signals = Toolbox(db, db.get(BusinessProfile, pid), today())._get_news_signals()
    engine.dispose()
    assert [(s["headline"], s["supplier"]) for s in signals["signals"]] == [(flood, "Supplier 1")]
    login(lender, create_lender(1))
    code = ok(c.get(f"{V1}/profiles/{pid}"))["share_code"]
    sections = ["profile_summary", "financing_request", "supplier_risk", "news_signals"]
    ok(lender.post(f"{V1}/lender/access-requests", json={"share_code": code, "requested_sections": sections,
                                                         "message": "test"}), 202)
    check(c, pid, rid)
    cid = ok(c.get(f"{V1}/profiles/{pid}/consents"))["items"][0]["id"]
    ok(c.post(f"{V1}/profiles/{pid}/consents/{cid}/approve", json={
        "approved_sections": sections, "financing_request_id": rid, "valid_days": 7}))
    case = lender.get(f"{V1}/lender/cases/{cid}").text
    assert flood in case and "Supplier 1" in case and "Secret" not in case


# 14 Dec: found by running one real week of headlines through the job
@pytest.mark.parametrize("title,districts,upazilas", [
    ("খুলনায় বাস ধর্মঘট", ["Khulna"], []), ("ঢাকায় হরতাল", ["Dhaka"], []), ("বগুড়ায় মার্কেটে আগুন", ["Bogra"], []),
    ("কুমিল্লায় ডেঙ্গু", ["Comilla"], []), ("আশুলিয়ায় কারখানা বন্ধ", [], ["Ashulia"]), ("ধামরাইয়ে বন্যা", [], ["Dhamrai"]),
    ("রংপুরকে জলাবদ্ধতামুক্ত করতে পরিকল্পনা", ["Rangpur"], []), ("সাভারসহ তিন এলাকায় আগুন", [], ["Savar"]),
    ("ইসরাইলের নতুন সরকার", [], []), ("কেরালায় বন্যা", [], [])])
def test_bangla_place_endings(title, districts, upazilas):
    assert news_model.places(title) == (districts, upazilas)


@pytest.mark.parametrize("title,event,ok", [
    ("Sylhet shopping mall fire death toll rises to 3", "market_fire", True),
    ("কুমিল্লায় চলন্ত বাসে আগুন", "market_fire", False),  # কুমিল্লা holds the letters of মিল (mill)
    ("Laid-off Ashulia factory workers demand reopening, due wages", "factory_closure_layoffs", True),
    ("গুঁড়ি গুঁড়ি বৃষ্টি আর হিমেল হাওয়া, রাজশাহীতে বেড়েছে শীতের দাপট", "flood_waterlogging", False),
    ("টানা বৃষ্টিতে সিলেটে জলাবদ্ধতা", "flood_waterlogging", True),
    ("Commerce minister rules out another soybean oil price increase before Ramadan", "price_shock", False),
    ("হাজী মাজার বস্তি উচ্ছেদ করে হবে থানা", "market_eviction_relocation", False),
    ("টঙ্গী বাজারে অবৈধ দোকান উচ্ছেদ", "market_eviction_relocation", True)])
def test_headline_evidence(title, event, ok):
    assert news_feed.evidence_ok(title, event) is ok


@pytest.mark.parametrize("title,district,event", [
    ("সিলেটে শপিংমলে আগুন: আইসিইউতে চিকিৎসাধীন বুশরার মৃত্যু", "Sylhet", "market_fire"),
    ("খুলনা-কয়রা রুটে অনির্দিষ্টকালের বাস ধর্মঘট", "Khulna", "hartal_road_blockade"),
    ("সিলেটে ২৪ ঘণ্টায় ১৫ জনের হাম শনাক্ত", "Sylhet", "disease_outbreak"),
    ("সিলেটে শপিংমলে আগুন", "Khulna", None),  # names another place than the one searched for
    ("রংপুরে সবজির বাজারে আগুন", "Rangpur", None),  # = prices are high
    ("সিলেটে পুলিশের ওপর হামলা, আহত ২", "Sylhet", None)])  # হামলা is not হাম
def test_plain_bangla_statements(title, district, event):
    got = news_feed.classify_bn(title, district, None)
    assert (got and got[0]) == event
