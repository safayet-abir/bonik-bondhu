"""SUG-69 our own headline classifier: the pure-Python runtime matches scikit-learn (real file), word lists for
places/commodities, a broken file is refused, and in the news job the model takes the AI's part only when the AI
is off or failed (AI working -> unchanged; no model -> exactly the rules)."""
from __future__ import annotations

import copy
import json

import pytest

from app import news_feed
from app.ai import news_classify, news_model
from app.config import get_settings
from app.services import ai_service, news_service
from tests.api.test_news_ai_f7 import (BN_ELSEWHERE, BN_FIRE, FIRE_AGREE, FIRE_DISAGREE, INJECT, RAIN, collect,
                                       good_model, use_ai)
from tests.api.test_risk_p4 import seeded  # noqa: F401  (fixture)

WORD = r"[^\s\d.,:;!?'\"‘’“”()\[\]{}|/\\।–—-]+"
FIXTURE = {  # tiny hand-made model in the real file's shape
    "schema": "bb-news-model-v1", "method": "fixture", "threshold": 0.5,
    "classes": ["market_fire", "flood_waterlogging", "price_shock", "none"],
    "vectorizers": [{"analyzer": "word", "ngram_range": [1, 1], "token_pattern": WORD,
                     "vocabulary": {"আগুন": 0, "fire": 1, "market": 2, "water": 3, "বাজারে": 4, "দাম": 5,
                                    "বাড়ল": 6},
                     "idf": [1, 1, 1, 1, 1, 1, 1]}],
    "weights": [[3, 3, 2, 0, 2, 0, 0], [0, 0, 0, 6, 0, 0, 0], [0, 0, 0, 0, 0, 4, 4], [0, 0, 0, 0, 0, 0, 0]],
    "bias": [0, 0, 0, 1],
}


def use_model(t=FIXTURE):
    news_model.set_table(copy.deepcopy(t))


def test_real_model_matches_scikit_learn() -> None:
    news_model._table = news_model._UNSET  # load the shipped file
    t = news_model.table()
    assert t is not None and t["checks"]
    for c in t["checks"]:
        assert news_model.proba(c["title"]) == pytest.approx(c["proba"], abs=1e-4), c["title"]
    news_model.set_table(None)


def test_labels_places_and_commodities() -> None:
    use_model()
    lb = news_model.label("সাভারে বাজারে আগুন, পুড়ল ৩০ দোকান")
    assert (lb.event_type, lb.upazilas, lb.districts) == ("market_fire", ["Savar"], [])
    assert news_model.label("গাজীপুরের বাজারে আগুন").districts == ["Gazipur"]
    assert news_model.label("চালের দাম বাড়ল").commodities == ["rice"]
    assert news_model.label("চালকের দাম বাড়ল").commodities == []  # চালক (driver) is not চাল (rice)
    assert news_model.label("পেঁয়াজ আর ডিমের দাম বাড়ল").commodities == ["onion", "egg"]
    assert news_model.label("বাজারে আগুন").commodities == []  # commodities only for price news
    none = news_model.label("Cricket team wins the series")
    assert none.event_type == "none" and none.confidence < 1
    news_model.set_table(None)
    assert news_model.label("বাজারে আগুন") is None


@pytest.mark.parametrize("broken", [
    {"schema": "other"},
    {"classes": ["market_fire", "earthquake", "price_shock", "none"]},
    {"weights": [[1, 2]] * 4},
    {"threshold": 1.5},
    {"bias": [0, 0]},
])
def test_broken_model_is_refused(broken, tmp_path, monkeypatch) -> None:
    with pytest.raises((AssertionError, KeyError)):
        news_model.set_table({**copy.deepcopy(FIXTURE), **broken})
    path = tmp_path / "m.json"
    path.write_text(json.dumps({**FIXTURE, **broken}), encoding="utf-8")
    monkeypatch.setattr(news_model, "PATH", path)
    news_model._table = news_model._UNSET
    assert news_model.table() is None  # unusable file -> keyword rules only, never a crash
    news_model.set_table(None)


def test_own_first_asks_the_vendor_only_when_unsure(seeded, monkeypatch) -> None:  # noqa: F811
    use_model()
    sent = use_ai(monkeypatch, good_model)
    monkeypatch.setattr(get_settings(), "NEWS_CLASSIFIER", "own")
    assert news_feed.classifier() is None and news_feed.fallback() is ai_service.classify_headlines
    rows = collect(seeded, news_feed.classifier(), news_feed.fallback())
    asked = [s["title"] for s in sent[0]]
    confidence = {t: news_model.label(t).confidence for t in (FIRE_AGREE, FIRE_DISAGREE, RAIN, BN_FIRE, INJECT)}
    assert asked and all(news_model.label(t).confidence < news_classify.MIN_CONFIDENCE for t in asked)
    assert any(c >= news_classify.MIN_CONFIDENCE for c in confidence.values())  # the sure ones were not sent
    assert all("our own trained model" not in r["summary"] for r in rows if r["headline"] in asked)
    news_model.set_table(None)
    assert news_feed.fallback() is None  # no model file -> vendors first as before, no extra fallback call


def key(rows):
    return {r["headline"]: (r["event_type"], r["curated_by"], r["headline_lang"]) for r in rows}


def test_model_takes_over_when_ai_is_off(seeded) -> None:  # noqa: F811
    rules_only = collect(seeded, None)
    use_model()
    rows = collect(seeded, None)
    A, H = news_service.AI_CURATOR, news_service.AUTO_CURATOR
    assert key(rows) == {FIRE_AGREE: ("market_fire", H, "en"), FIRE_DISAGREE: ("market_fire", H, "en"),
                         RAIN: ("flood_waterlogging", A, "en"),        # found only by the model
                         BN_FIRE: ("market_fire", A, "bn"),            # Bangla now searched; place "সাভারে" matched
                         INJECT: ("flood_waterlogging", A, "en")}     # rule's type kept, flagged (model: none)
    assert BN_ELSEWHERE not in key(rows)                               # Chattogram is not the searched place
    assert "our own trained model" in next(r for r in rows if r["headline"] == RAIN)["summary"]
    assert set(key(rules_only)) <= set(key(rows))                      # never fewer signals than the rules


def test_model_takes_over_when_ai_fails_and_steps_aside_when_ai_works(seeded, monkeypatch) -> None:  # noqa: F811
    use_model()
    use_ai(monkeypatch, lambda items: "not json at all")
    failed = collect(seeded, news_feed.classifier())
    assert key(failed)[RAIN] == ("flood_waterlogging", news_service.AI_CURATOR, "en")
    assert "our own trained model" in next(r for r in failed if r["headline"] == RAIN)["summary"]
    use_ai(monkeypatch, good_model)
    working = collect(seeded, news_feed.classifier())
    assert key(working)[FIRE_DISAGREE] == ("market_fire", news_service.AI_CURATOR, "en")  # the AI's answer, as F7
    assert all("our own trained model" not in r["summary"] for r in working)
