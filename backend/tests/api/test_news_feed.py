"""SUG-45 daily news collector, offline: a fake RSS server stands in for the
news search. Covers keyword rules, headline-place rule, corroboration,
never overwriting a person's curation, the farm-input match and labels."""
from __future__ import annotations

import unicodedata
from datetime import date, timedelta
from email.utils import format_datetime

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app import news_feed
from app.ai import news_classify
from app.core.clock import today, utcnow
from app.models import NewsEvent
from app.services import news_service
from tests.api.test_risk_p4 import demo_profile, seeded  # noqa: F401  (fixture)


def test_classify_rules() -> None:
    c = news_feed.classify
    assert c("Fire guts 30 shops at Savar kitchen market")[0] == "market_fire"
    assert c("Workers block Dhaka-Aricha highway in Savar")[0] == "hartal_road_blockade"
    assert c("40 factories in Savar shut indefinitely")[0] == "factory_closure_layoffs"
    assert c("Chickpea, rice, sugar prices rise") == ("price_shock", ["grocery"], ["rice", "sugar"])
    assert c("Govt cuts Aman rice buying prices despite rising farm costs") is None  # falling price
    assert c("Ceasefire talks continue") is None and c("Savar team wins cricket final") is None
    # live run 9 Dec 2026: a minister saying prices will NOT rise is not a price rise
    assert c("No reason for soybean oil price hike during Ramadan: Commerce minister") is None
    assert c("Soybean oil price up Tk 3 a litre")[0] == "price_shock"


@pytest.mark.parametrize("title,event,ok", [
    # real wrong labels from the 9 Dec 2026 local run (our model / rules)
    ("Soybean oil prices to remain stable during Ramadan", "price_shock", False),
    ("No more soybean oil hikes before Ramadan: Minister", "price_shock", False),
    ("White Sugar Price in Bangladesh 2026: Weekly Prices", "price_shock", False),
    ("রমজানে তেলের দাম বাড়বে না: বাণিজ্যমন্ত্রী", "price_shock", False),
    ("ডিম, ব্রয়লার মুরগি ও মাছের দাম স্থিতিশীল", "price_shock", False),
    ("কালিয়াকৈরে শতাধিক কারখানায় উৎপাদন সচল", "factory_closure_layoffs", False),
    ("Bangladesh garment factories reopen after Sheikh Hasina's flight", "factory_closure_layoffs", False),
    # real events stay
    ("ফুলবাড়ীতে চার দিনের ব্যবধানে পেঁয়াজের দাম বাড়ল ১৪ টাকা", "price_shock", True),
    ("কুষ্টিয়ায় চালের দাম বেড়েছে কেজিতে ২-৪ টাকা", "price_shock", True),
    ("ভরা মৌসুমেও কেন অস্থির চাল বাজার", "price_shock", True),          # অস্থির ≠ স্থির
    ("Bangladesh raises soybean oil prices by Tk 8 a litre", "price_shock", True),
    ("কালিয়াকৈরে আবার ৩ কারখানা অনির্দিষ্টকালের জন্য বন্ধ ঘোষণা", "factory_closure_layoffs", True),
    ("Keya Group lays off 613 workers at four Gazipur factories", "factory_closure_layoffs", True),
    ("Savar fire guts 30 shops", "market_fire", True),
    # 13 Dec local run + test C person check
    ("কালিয়াকৈর যুবদলের নেতৃত্বে রাজপথ কাঁপালো, বিক্ষোভ মিছিল", "hartal_road_blockade", False),  # a party rally
    ("কালিয়াকৈরে ঢাকা-টাঙ্গাইল মহাসড়কে-অগ্নিসন্ত্রাস ও নৈরাজ্যের প্রতিবাদে যুবদলের বিশাল বিক্ষোভ মিছিল",
     "hartal_road_blockade", False),
    ("ছাত্রদলের মিছিলে মহাসড়ক অবরোধ", "hartal_road_blockade", True),
    ("সবজির সঙ্গে ডিম-মাছ-চালেও আগুন", "market_fire", False),           # "prices on fire"
    ("গাজীপুরে তিন কারখানায় শ্রমিকদের বিক্ষোভ", "hartal_road_blockade", True),
    ("Garment protest halts Dhaka–Chittagong highway in Sonargaon", "hartal_road_blockade", True),
    ("মিরপু‌রে সড়ক অব‌রোধ", "hartal_road_blockade", True),       # zero-width joiners ignored
    ("গাজীপুরে ঝুটগুদামে আগুন, নিয়ন্ত্রণে কাজ করছে ফায়ার সার্ভিসের চারটি ইউনিট", "market_fire", True),
    # 13 Dec live run after PR #12: the bus fire took the place of Supplier A's delay what-if
    ("কালিয়াকৈরে যাত্রীবাহী বাসে আগুন, নিয়ন্ত্রণে ফায়ার সার্ভিস", "market_fire", False),
    ("ঢাকা–চট্টগ্রাম মহাসড়কে কুমিল্লা উত্তর মহিলা দলের বিক্ষোভ", "hartal_road_blockade", False),
    ("No major road blockade by RMG workers in Mirpur: Police", "hartal_road_blockade", False),
    # did not happen, or is over (first one seen live on 13 Dec; the rest made up)
    ("Soybean oil price hike held back after talks with importers: Minister", "price_shock", False),
    ("Govt rejects millers' proposal for soybean oil price hike", "price_shock", False),
    ("Sugar shortage persists despite price hike", "price_shock", True),
    ("Savar highway reopens after blockade withdrawn", "hartal_road_blockade", False),
    ("Transport strike enters third day in Savar", "hartal_road_blockade", True),
    ("Fire drill held at Savar market", "market_fire", False),
    ("Closed Savar factory to reopen on Sunday", "factory_closure_layoffs", False),
    ("30 Savar factories reopen, 20 still shut", "factory_closure_layoffs", True),
    ("১২ জেলায় বন্যার আশঙ্কা", "flood_waterlogging", True),             # floods not checked (cost > gain)
])
def test_evidence_rule(title, event, ok) -> None:
    assert news_feed.evidence_ok(title, event) is ok
    # the same headline in NFD (ড + nukta) gives the same answer
    assert news_feed.evidence_ok(unicodedata.normalize("NFD", title), event) is ok


def test_decide_drops_a_label_the_headline_does_not_carry() -> None:
    L = news_classify.Label
    c = {"rule": None, "lang": "en", "district": None, "upazila": None,
         "title": "Soybean oil prices to remain stable during Ramadan"}
    stable = L(i=0, event_type="price_shock", districts=[], upazilas=[], commodities=["soybean oil"], confidence=0.9)
    assert news_feed.decide(c, stable, 0.0) is None
    up = {**c, "title": "Soybean oil price up Tk 3 a litre"}
    assert news_feed.decide(up, stable, 0.0)[0] == ("price_shock", ["grocery"], ["soybean oil"])


def _rss(*items: tuple[str, str, int]) -> str:
    body = "".join(
        f"<item><title>{t} - {s}</title><link>https://news.google.com/rss/articles/{abs(hash(t + s))}</link>"
        f"<pubDate>{format_datetime(utcnow() - timedelta(days=d))}</pubDate>"
        f'<source url="https://{s.replace(" ", "").lower()}.example">{s}</source></item>'
        for t, s, d in items)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'


def _handler(request: httpx.Request) -> httpx.Response:
    q = request.url.params["q"]
    if q.startswith("Savar"):
        return httpx.Response(200, text=_rss(("Fire guts 30 shops at Savar kitchen market", "The Daily Star", 1),
                                             ("Savar market fire: 30 shops gutted", "Dhaka Tribune", 1),
                                             ("Fire at Mirpur market", "Other Paper", 1),  # place not in headline
                                             ("Savar team wins cricket final", "Sports Daily", 1)))
    if q.startswith("Dhamrai"):
        return httpx.Response(500)  # one failing search must not stop the rest
    if q.startswith('"rice"'):
        return httpx.Response(200, text=_rss(("Rice prices rise again", "New Age BD", 1)))
    if q.startswith('"onion"'):  # live run 16 Nov: a foreign story in a national search must not be kept
        return httpx.Response(200, text=_rss(("Onion prices in Tajikistan rise 60% in a month", "UkrAgroConsult", 1)))
    if q.startswith('"fertilizer"'):
        return httpx.Response(200, text=_rss(("Fertilizer prices hiked by Tk 5 a kg", "TBS News", 2),
                                             ("Fertilizer prices hiked old news", "TBS News", 20)))  # outside 7 days
    return httpx.Response(200, text=_rss())


def test_collect_import_and_owner_view(seeded, client) -> None:  # noqa: F811
    d1 = (today() - timedelta(days=1)).isoformat()
    engine = create_engine(seeded)
    with engine.begin() as conn:  # a person already curated the rice story for that day
        conn.execute(text(
            "INSERT INTO news_events (headline, headline_lang, source_name, source_url, published_date, event_type, "
            "sectors, commodities, source_count, dedup_key, is_demo, curated_by) VALUES ('Rice up (curated)', 'en', "
            "'Paper', 'https://p.example/1', :d, 'price_shock', ARRAY['grocery'], ARRAY['rice'], 1, :k, false, "
            "'person')"), {"d": d1, "k": f"price_shock-rice-{d1}"})
    with Session(engine) as db, db.begin(), httpx.Client(transport=httpx.MockTransport(_handler)) as fake:
        rows = news_feed.collect(db, today(), fake)
        report = news_service.import_rows(db, rows)
    assert (report.inserted, report.skipped) == (2, 1)  # fire (2 outlets) + fertilizer; rice kept as curated
    with engine.connect() as conn:
        ev = {r.event_type: r for r in conn.execute(text(
            "SELECT event_type, upazilas, source_count, curated_by, summary FROM news_events "
            "WHERE NOT is_demo AND event_type = 'market_fire'"))}
        rice = conn.execute(text("SELECT curated_by FROM news_events WHERE headline = 'Rice up (curated)'")).scalar()
    engine.dispose()
    assert ev["market_fire"].upazilas == ["Savar"] and ev["market_fire"].source_count == 2
    assert ev["market_fire"].curated_by == news_service.AUTO_CURATOR
    assert "Not checked by a person" in ev["market_fire"].summary and rice == "person"

    shop = demo_profile(client, "01900000001", "Rahim Store")
    items = client.get(f"/api/v1/profiles/{shop['id']}/news-signals").json()["items"]
    fire = next(i for i in items if i["event_type"] == "market_fire")
    assert fire["auto_collected"] is True and fire["corroboration"] == "corroborated"
    assert "location" in fire["match_reasons"]
    assert next(i for i in items if i["headline"] == "Rice up (curated)")["auto_collected"] is False

    farm = next(p for p in client.get("/api/v1/profiles").json()["items"] if p["display_name"] == "Rahim Rice Farm")
    items = client.get(f"/api/v1/profiles/{farm['id']}/news-signals").json()["items"]
    fert = next(i for i in items if i["event_type"] == "price_shock")
    assert fert["match_reasons"] == ["commodity"]  # a farm-input price rise reaches the farm


def test_foreign_price_filter() -> None:
    assert news_feed.foreign_price("US average diesel price rises to record $5.90 a gallon: AAA")
    assert news_feed.foreign_price("ভোজ্যতেলের দাম বিশ্বে কমছে, আন্তর্জাতিক বাজারে") is True
    assert news_feed.foreign_price("Onion prices in Tajikistan rise 60% in a month despite larger harvest")
    assert not news_feed.foreign_price("Give us cheaper rice: Dhaka shoppers")  # "us" is not the US
    assert not news_feed.foreign_price("India onion export ban pushes Bangladesh prices up")  # names Bangladesh


def test_old_auto_rows_the_rules_now_reject_are_removed(seeded) -> None:  # noqa: F811
    d1 = (today() - timedelta(days=1)).isoformat()
    rows = [("Soybean oil prices to remain stable during Ramadan", news_service.AI_CURATOR, "a"),
            ("US average diesel price rises to record $5.90 a gallon: AAA", news_service.AUTO_CURATOR, "b"),
            ("Soybean oil price up Tk 3 a litre", news_service.AI_CURATOR, "c"),
            ("Rice prices stable (a person kept this)", "person", "d")]
    engine = create_engine(seeded)
    with engine.begin() as conn:
        for h, by, k in rows:
            conn.execute(text(
                "INSERT INTO news_events (headline, headline_lang, source_name, source_url, published_date, event_type, "
                "source_count, dedup_key, is_demo, curated_by) VALUES (:h, 'en', 'Paper', 'https://p.example/' || :k, "
                ":d, 'price_shock', 1, :k, false, :by)"), {"h": h, "d": d1, "k": f"old-{k}", "by": by})
    with Session(engine) as db, db.begin():
        report = news_service.drop_unsupported(db, news_feed.still_supported, news_service.ImportReport())
    with engine.connect() as conn:
        left = set(conn.execute(text("SELECT dedup_key FROM news_events WHERE dedup_key LIKE 'old-%'")).scalars())
    engine.dispose()
    assert report.removed == 2 and left == {"old-c", "old-d"}


@pytest.mark.parametrize("a,b,days,same", [
    # real live rows, 13 Dec 2026
    ("140 garment factories closed in Gazipur, Savar, Ashulia amid wage protests",) * 2 + (5, True),
    ("Over 50 factories shut amid labour unrest in Savar, Ashulia",
     "Over 115 factories shut amid labour unrest in Savar, Ashulia", 3, False),
    ("Labour unrest continues in Savar, Ashulia; 50 factories shut",
     "RMG unrest continues in Savar, Ashulia, 25 factories shut", 1, False),
    ("Soybean oil price up Tk 3 a litre", "Soybean oil price up Tk 3 a litre!", 4, True),
    ("Soybean oil price up Tk 3 a litre",) * 2 + (12, False),                    # a later rise of the same size
    ("কালিয়াকৈরে ৩ কারখানা বন্ধ ঘোষণা", "কালিয়াকৈরে ৫ কারখানা বন্ধ ঘোষণা", 1, False),
])
def test_same_story(a, b, days, same) -> None:
    row = lambda h, d: NewsEvent(headline=h, event_type="price_shock", is_demo=False,  # noqa: E731
                                 published_date=today() - timedelta(days=d))
    assert news_service.same_story(row(a, 0), row(unicodedata.normalize("NFD", b), days)) is same


def test_owner_sees_a_story_once_and_keeps_its_what_if(seeded, client) -> None:  # noqa: F811
    title = "Soybean oil price up Tk 3 a litre"

    def save(key: str, days: int, sources: int) -> None:
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO news_events (headline, headline_lang, source_name, source_url, published_date, event_type, "
                "sectors, source_count, dedup_key, is_demo, curated_by) VALUES (:h, 'en', 'Paper', 'https://p.example/1', "
                ":d, 'price_shock', ARRAY['grocery'], :n, :k, false, 'auto-news-search')"),
                {"h": title, "d": today() - timedelta(days=days), "n": sources, "k": key})

    def cards(items: list[dict]) -> list[dict]:
        return [i for i in items if i["headline"] == title]

    engine = create_engine(seeded)
    save("dup-old", 5, 2)
    save("dup-new", 2, 1)
    shop = demo_profile(client, "01900000001", "Rahim Store")
    url = f"/api/v1/profiles/{shop['id']}"
    shown = cards(client.get(f"{url}/news-signals").json()["items"])
    assert len(shown) == 1 and shown[0]["source_count"] == 2  # the better-sourced report

    rid = client.get(f"{url}/financing-requests").json()["items"][0]["id"]
    a = client.post(f"{url}/financing-requests/{rid}/assessments").json()
    card = cards(a["news_signals"])[0]
    assert card["scenario_status"] == "proposed"
    save("dup-later", 0, 5)  # the next run finds a better-sourced copy: the card with the owner's what-if stays
    after = cards(client.get(f"{url}/assessments/{a['id']}").json()["news_signals"])
    engine.dispose()
    assert [(c["id"], c["scenario_status"]) for c in after] == [(card["id"], "proposed")]


def test_watch_places_skip_whole_district_when_upazilas_known(seeded) -> None:  # noqa: F811
    engine = create_engine(seeded)
    with Session(engine) as db:
        places = news_feed.watch_places(db)
    engine.dispose()
    assert ("Dhaka", "Savar") in places and ("Gazipur", "Kaliakair") in places
    assert ("Dhaka", None) not in places


def test_goods_an_ai_names_must_be_in_the_headline() -> None:
    """14 Dec, live: a wage headline was filed as a rise in diesel prices and shown to a farmer."""
    from app.news_feed import goods_named

    assert goods_named("Garment wage rises to 17,000 taka, Dhaka prices still bite", ["diesel"]) == []
    assert goods_named("Onion prices soar as supplies tighten", ["onion", "sugar"]) == ["onion"]
    assert goods_named("সারের দাম বাড়ল, বিপাকে কৃষক", ["fertiliser", "urea"]) == ["fertiliser", "urea"]
    assert goods_named("Fuel price hiked by Tk 5 a litre", ["diesel"]) == ["diesel"]


def test_the_very_same_headline_under_two_kinds_is_one_story() -> None:
    a = NewsEvent(headline="Govt pledges support to reopen relocated Savar tanneries", event_type="policy_change", is_demo=False,
                  published_date=date(2026, 12, 12))
    b = NewsEvent(headline=a.headline, event_type="market_eviction_relocation", is_demo=False, published_date=date(2026, 12, 12))
    assert news_service.same_story(a, b)


def test_a_dear_market_is_not_a_burning_one() -> None:
    for h, fire in (("বাজারে আগুন, নাভিশ্বাস ক্রেতার", False), ("সবজির বাজারে আগুন", False), ("মাছের বাজারে আগুন, পুড়ল ১০ দোকান", True),
                    ("নারায়ণগঞ্জে ইলেকট্রনিক্স মার্কেটে ভয়াবহ আগুন", True)):
        assert news_feed.evidence_ok(h, "market_fire") is fire, h
