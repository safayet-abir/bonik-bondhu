"""Our own headline classifier (SUG-69; plan docs/05_Development/NEWS_CLASSIFIER_MODEL_PLAN.md).

`app/data/news_model_v1.json` is written by `ml/news_classifier/train.py`: tf-idf (char / word n-grams) + a linear
classifier, trained on weak LLM labels and tested on 40 person-checked headlines. Here it runs in plain Python (no
scikit-learn in the backend); `checks` in the file pin it to scikit-learn's own probabilities.

Used by the daily news job only when the LLM vendors are off or fail. It gives the event type; places and
commodities come from fixed word lists (never guessed). Missing or broken file -> None -> the old behaviour."""
from __future__ import annotations

import json
import logging
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

from ..services import bd_geo
from . import news_classify

log = logging.getLogger("bonik.news_model")
PATH = Path(__file__).resolve().parents[1] / "data" / "news_model_v1.json"
SCHEMA = "bb-news-model-v1"
EVENTS = set(news_classify.EventType.__args__)  # type: ignore[attr-defined]

_UNSET = object()
_table: object = _UNSET

BN = "ঀ-৿"
_SPACES = re.compile(r"\s\s+")
# Bangla names of the upazilas our owners and suppliers use (bd_geo has the districts).
# shortcut: a short hand list; a Bangla headline about an unlisted upazila is skipped (fewer signals, never a
# wrong place) — extend when owners add new upazilas.
UPAZILAS_BN = {"Savar": "সাভার", "Ashulia": "আশুলিয়া", "Dhamrai": "ধামরাই", "Kaliakair": "কালিয়াকৈর",
               "Keraniganj": "কেরানীগঞ্জ", "Mirpur": "মিরপুর", "Tejgaon": "তেজগাঁও", "Madhabdi": "মাধবদী",
               "Trishal": "ত্রিশাল", "Sarail": "সরাইল", "Puthia": "পুঠিয়া", "Boalia": "বোয়ালিয়া",
               "Birganj": "বীরগঞ্জ", "Tongi": "টঙ্গী"}
COMMODITIES_BN = {"rice": "চাল", "edible oil": "ভোজ্য ?তেল", "soybean oil": "সয়াবিন", "onion": "পেঁয়াজ",
                  "potato": "আলু", "lentil": "ডাল", "sugar": "চিনি", "egg": "ডিম", "fertiliser": "সার",
                  "urea": "ইউরিয়া", "diesel": "ডিজেল"}
COMMODITIES_EN = ("rice", "edible oil", "soybean oil", "onion", "potato", "lentil", "sugar", "egg", "fertiliser",
                  "fertilizer", "urea", "diesel")


def _bn(word: str) -> re.Pattern:
    """A Bangla word with the usual endings (-এ, -র, -ের, -তে), not inside a longer word (চাল ≠ চালক)."""
    w = unicodedata.normalize("NFC", word)
    return re.compile(rf"(?<![{BN}])(?:{w})(?:ে|ের|র|এ|তে)?(?![{BN}])")


_DISTRICTS_BN = [(name, _bn(alias)) for name, (_, other) in bd_geo.DISTRICTS.items()
                 for alias in other.split() if re.match(rf"[{BN}]", alias)]
_UPAZILAS_BN = [(name, _bn(w)) for name, w in UPAZILAS_BN.items()]
_COMM_BN = [(name, _bn(w)) for name, w in COMMODITIES_BN.items()]
_COMM_EN = [(name, re.compile(rf"\b{re.escape(name)}s?\b", re.IGNORECASE)) for name in COMMODITIES_EN]


def _check(t: dict) -> dict:
    assert t["schema"] == SCHEMA and set(t["classes"]) <= EVENTS and "none" in t["classes"]
    width = sum(len(v["idf"]) for v in t["vectorizers"])
    for v in t["vectorizers"]:
        assert v["analyzer"] in ("char_wb", "word") and len(v["vocabulary"]) == len(v["idf"])
        assert max(v["vocabulary"].values()) < len(v["idf"])
    assert len(t["weights"]) == len(t["bias"]) == len(t["classes"])
    assert all(len(row) == width for row in t["weights"]) and 0 <= t["threshold"] < 1
    for v in t["vectorizers"]:
        if v["analyzer"] == "word":
            v["_re"] = re.compile(v["token_pattern"])
    return t


def table() -> dict | None:
    global _table
    if _table is _UNSET:
        try:
            _table = _check(json.loads(PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError, re.error) as exc:
            log.warning("news model unusable, keyword rules only", extra={"error": type(exc).__name__})
            _table = None
    return _table  # type: ignore[return-value]


def set_table(t: dict | None) -> None:
    """Tests: a fixture model (checked like the real one), or None = no model."""
    global _table
    _table = _check(t) if t is not None else None


def _grams(v: dict, text: str) -> list[str]:
    lo, hi = v["ngram_range"]
    if v["analyzer"] == "word":  # scikit-learn: token_pattern findall, then n-grams joined by a space
        tokens = v["_re"].findall(text)
        return [" ".join(tokens[i:i + n]) for n in range(lo, hi + 1) for i in range(len(tokens) - n + 1)]
    out = []  # scikit-learn char_wb: n-grams inside " word " only
    for w in _SPACES.sub(" ", text).split():
        w = f" {w} "
        for n in range(lo, hi + 1):
            offset = 0
            out.append(w[:n])
            while offset + n < len(w):
                offset += 1
                out.append(w[offset:offset + n])
            if offset == 0:
                break
    return out


def proba(title: str, t: dict | None = None) -> list[float] | None:
    """Class probabilities in t["classes"] order (scikit-learn predict_proba), or None without a model."""
    t = t or table()
    if t is None:
        return None
    text = unicodedata.normalize("NFC", title).lower()
    x: dict[int, float] = {}
    base = 0
    for v in t["vectorizers"]:  # sublinear tf * idf, L2-normalised per vectorizer, then side by side
        counts = Counter(g for g in _grams(v, text) if g in v["vocabulary"])
        part = {v["vocabulary"][g]: (1 + math.log(c)) * v["idf"][v["vocabulary"][g]] for g, c in counts.items()}
        norm = math.sqrt(sum(val * val for val in part.values())) or 1.0
        x.update({base + j: val / norm for j, val in part.items()})
        base += len(v["idf"])
    scores = [b + sum(row[j] * val for j, val in x.items()) for row, b in zip(t["weights"], t["bias"])]
    top = max(scores)
    exp = [math.exp(s - top) for s in scores]
    total = sum(exp)
    return [e / total for e in exp]


def label(title: str) -> news_classify.Label | None:
    """The model's answer in the LLM's shape: event type (or none under the model's threshold), confidence,
    places and commodities found by word lists. None = no model."""
    t = table()
    p = proba(title, t)
    if p is None:
        return None
    j = max(range(len(p)), key=p.__getitem__)
    event = t["classes"][j] if p[j] >= t["threshold"] else "none"
    text = unicodedata.normalize("NFC", title)
    districts = [n for n, rx in _DISTRICTS_BN if rx.search(text)]
    upazilas = [n for n, rx in _UPAZILAS_BN if rx.search(text)]
    commodities = list(dict.fromkeys(n for n, rx in _COMM_BN + _COMM_EN if rx.search(text)))
    if event != "price_shock":
        commodities = []
    return news_classify.Label(i=0, event_type=event, districts=districts[:5], upazilas=upazilas[:5],
                               commodities=commodities[:5], confidence=round(p[j], 4))
