"""News end to end with OUR OWN AI only (owner, 9 + 13 Dec 2026): the daily job fetches headlines (Google News RSS,
faked here with headlines from the real 9 Dec local run), labels them with the shipped n-gram model + keyword
rules — no vendor is called — drops labels the headline does not carry (evidence rule), saves them, and the rest of
the app uses them: the owner's news list, the Check's news what-if (proposed, owner confirms, status unchanged,
DEC-30) and the lender's case file (supplier names never shown)."""
from __future__ import annotations

import json

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import news_feed
from app.ai import news_model
from app.config import get_settings
from app.core.clock import today
from app.models import NewsEvent
from app.services import ai_service, news_service
from tests.api.test_consent_p5 import (NASRIN, SUPPLIER_NAMES, approve, as_owner, assess, pending,
                                       request_access)
from tests.api.test_news_feed import _rss
from tests.api.test_risk_p4 import seeded  # noqa: F401  (fixture)
from tests.helpers import login

DEMO_PW = "test-only-demo-2026"
# real headlines (9 Dec 2026 local run); the first three are events, the last three were wrongly saved before
CLOSE_BN = "কালিয়াকৈরে আবার ৩ কারখানা অনির্দিষ্টকালের জন্য বন্ধ ঘোষণা"
PRICE_EN = "Soybean oil price up Tk 3 a litre"
PRICE_BN = "সয়াবিন তেলের দাম লিটারে বাড়ল ৪ টাকা"
STABLE = "Soybean oil prices to remain stable during Ramadan"
NO_HIKE = "No reason for soybean oil price hike during Ramadan: Commerce minister"
RUNNING = "কালিয়াকৈরে শতাধিক কারখানায় উৎপাদন সচল"


def _handler(request: httpx.Request) -> httpx.Response:
    q, bn = request.url.params["q"], request.url.params["hl"] == "bn"
    if q.startswith("Kaliakair") and bn:
        return httpx.Response(200, text=_rss((CLOSE_BN, "Prothom Alo", 1), (RUNNING, "Daily Inqilab", 1)))
    if q.startswith('"soybean oil"') and not bn:
        return httpx.Response(200, text=_rss((PRICE_EN, "The Daily Star", 2), (STABLE, "The Financial Express", 1),
                                             (NO_HIKE, "The Daily Star", 1)))
    if q.startswith('"soybean oil"') and bn:
        return httpx.Response(200, text=_rss((PRICE_BN, "Prothom Alo", 1)))
    return httpx.Response(200, text=_rss())


@pytest.fixture()
def own_ai_only(monkeypatch):
    news_model._table = news_model._UNSET  # the real shipped model file
    assert news_model.table() is not None
    monkeypatch.setattr(get_settings(), "NEWS_CLASSIFIER", "own")
    monkeypatch.setattr(ai_service, "providers", lambda feature: [])  # every vendor off

    def no_vendor(items):
        raise AssertionError("a vendor was called")

    monkeypatch.setattr(ai_service, "classify_headlines", no_vendor)
    yield
    news_model.set_table(None)


def test_news_with_our_own_ai_end_to_end(seeded, make_client, own_ai_only) -> None:  # noqa: F811
    # 1-3. fetch, label with our model, save
    assert news_feed.classifier() is None and news_feed.fallback() is None
    engine = create_engine(seeded)
    with Session(engine) as db, db.begin(), httpx.Client(transport=httpx.MockTransport(_handler)) as fake:
        rows = news_feed.collect(db, today(), fake, news_feed.classifier(), news_feed.fallback())
        report = news_service.import_rows(db, rows)
    with Session(engine) as db:
        saved = {e.headline: e for e in db.scalars(select(NewsEvent).where(NewsEvent.is_demo.is_(False)))}
    engine.dispose()
    got = {r["headline"]: r["event_type"] for r in rows}
    assert got.get(CLOSE_BN) == "factory_closure_layoffs"     # Bangla, our model, place = supplier's upazila
    assert got.get(PRICE_EN) == "price_shock"                 # keyword rule
    assert got.get(PRICE_BN) == "price_shock"                 # Bangla, our model + commodity word list
    assert not {STABLE, NO_HIKE, RUNNING} & set(got)          # evidence rule: none of the old wrong rows
    assert report.inserted >= 2 and not {STABLE, NO_HIKE, RUNNING} & set(saved)
    by_model = next(r for r in rows if r["headline"] == CLOSE_BN)
    assert by_model["curated_by"] == news_service.AI_CURATOR and "our own trained model" in by_model["summary"]
    assert all(r["is_demo"] is False and r["source_url"].startswith("https://") for r in rows)

    # 4. the owner sees them, labelled as collected automatically / classified by our model
    own = make_client()
    p = as_owner(own)
    items = own.get(f"/api/v1/profiles/{p['id']}/news-signals").json()["items"]
    shown = {i["headline"]: i for i in items}
    assert {CLOSE_BN, PRICE_EN} <= set(shown) or {CLOSE_BN, PRICE_BN} <= set(shown)  # one event per price/day
    close = shown[CLOSE_BN]
    assert close["auto_collected"] and close["ai_classified"] and "supplier_location" in close["match_reasons"]
    assert not {STABLE, NO_HIKE, RUNNING} & set(shown)

    # 5-6. Check: a price-rise what-if is proposed from our news, the owner confirms it, the status never moves
    lender = make_client()
    login(lender, NASRIN, DEMO_PW)
    request_access(lender, sections=("profile_summary", "financing_request", "supplier_risk", "news_signals"))
    rid, a = assess(own, p["id"])
    rise = next(s for s in a["scenarios"] if s["origin"] == "news" and s["scenario_type"] == "input_price_rise")
    assert rise["status"] == "proposed" and rise["result"] is None
    news_ids = {s["id"] for s in a["news_signals"] if not s["is_demo"]}
    assert rise["news_event_id"] in news_ids
    done = own.post(f"/api/v1/profiles/{p['id']}/scenarios/{rise['id']}/confirm")
    assert done.status_code == 200 and done.json()["status"] == "computed" and done.json()["result"]
    after = own.get(f"/api/v1/profiles/{p['id']}/assessments/{a['id']}").json()
    assert after["status"] == a["status"]                     # DEC-30: what-ifs never change the result

    # 7. the lender's case file carries our news, with supplier names hidden
    cid = pending(own, p["id"])["id"]
    assert approve(own, p["id"], cid, rid, ["profile_summary", "financing_request", "supplier_risk",
                                            "news_signals"]).status_code == 200
    case = lender.get(f"/api/v1/lender/cases/{cid}").json()
    news = {n["headline"]: n for n in case["snapshot"]["sections"]["news_signals"]}
    assert CLOSE_BN in news and news[CLOSE_BN]["matched_supplier"] == "Supplier 1"
    assert not {STABLE, NO_HIKE, RUNNING} & set(news)
    assert not any(n in json.dumps(case, ensure_ascii=False) for n in SUPPLIER_NAMES)

    # 8. cleanup, even if every row were rejected: the event behind a confirmed what-if stays, unanswered proposals
    # go with their event, and the owner's Check and the lender's case still open
    engine = create_engine(seeded)
    with Session(engine) as db, db.begin():
        removed = news_service.drop_unsupported(db, lambda e: False, news_service.ImportReport()).removed
    with Session(engine) as db:
        left = {str(e.id) for e in db.scalars(select(NewsEvent).where(NewsEvent.curated_by.in_(
            news_service.AUTO_CURATORS)))}
    engine.dispose()
    assert removed >= 1 and left == {rise["news_event_id"]}
    again = own.get(f"/api/v1/profiles/{p['id']}/assessments/{a['id']}").json()
    assert next(s for s in again["scenarios"] if s["id"] == rise["id"])["status"] == "computed"
    assert lender.get(f"/api/v1/lender/cases/{cid}").json()["snapshot"] == case["snapshot"]
