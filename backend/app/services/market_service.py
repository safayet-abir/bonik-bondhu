"""Government market prices (SUG-77; GAP-03 / BL-15): read the Department of Agricultural Marketing's public list
(Ministry of Agriculture portal, no login) and show it, with its own date and place.

Display only: nothing here is saved, fills in a price, reaches a lender or touches a check (DEC-30). Only a district,
a date and "wholesale / retail" go out - nothing about the owner. Site down -> the last list we hold, else 503."""
from __future__ import annotations

import re
import threading
import time
import unicodedata
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import AppError, field_error
from ..engine.money import money_str
from ..models import BusinessProfile, FarmingSeason
from . import bd_geo
from .news_service import GOODS

BASE = "https://moa-services.com/agri-service/"
REPORTS = BASE + "crop-price-info/reports/price-report/"
SOURCE_URL = "https://moa-services.com/market-directory/market-daily-price-report"
LOOK_BACK = 7  # Friday and holidays have no list
QUINTAL, KILO = 1, {2, 18}  # unit ids of the source
KIND_FIELDS = {"retail": ("r_lowestPrice", "r_highestPrice", "a_r_lowestPrice", "a_r_howestPrice"),  # "howest": theirs
               "wholesale": ("w_lowestPrice", "w_highestPrice", "a_w_lowestPrice", "a_w_howestPrice")}

Prices = dict[int, dict[str, tuple[Decimal, Decimal]]]


class SourceDown(Exception):
    pass


# shortcut: one in-process copy per instance (single instance today, SUG-06); a table when we run more than one
_cache: dict[Any, tuple[float, Any]] = {}
_down_until = 0.0
_lock = threading.Lock()


def reset_cache() -> None:
    global _down_until
    _cache.clear()
    _down_until = 0.0


def _cached(key: Any, seconds: int, load: Callable[[], Any]) -> Any:
    """Fresh copy, else fetch; a failed fetch serves the old copy and is not repeated for two minutes."""
    global _down_until
    with _lock:
        hit = _cache.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        if time.monotonic() >= _down_until:
            try:
                value = load()
                if len(_cache) > 800:  # 64 districts x ~8 days fits
                    _cache.clear()
                _cache[key] = (time.monotonic() + seconds, value)
                return value
            except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
                _down_until = time.monotonic() + 120
        if hit:
            return hit[1]
        raise SourceDown


def _client() -> httpx.Client:
    return httpx.Client(timeout=10, headers={"User-Agent": "BonikBondhu-prices/1.0"})


def _get(url: str) -> dict:
    with _client() as c:
        return c.get(url).raise_for_status().json()


def _lists() -> dict:
    return _cached("lists", 86_400, lambda: _pick_lists(_get(BASE + "common-all-dropdowns")["data"]))


def _pick_lists(d: dict) -> dict:
    markets: dict[int, list[dict]] = {}
    for m in d["marketList"]:
        markets.setdefault(m["district_id"], []).append(m)
    return {"goods": {g["value"]: g for g in d["commodityNameList"]},
            "groups": {g["value"]: g for g in d["commodityGroupList"]},
            "units": {u["value"]: u for u in d["measurementUnitList"]},
            "districts": {x["value"]: x for x in d["districtList"]}, "markets": markets}


def _amount(v: Any) -> Decimal | None:
    try:
        x = Decimal(str(v))
    except InvalidOperation:
        return None
    return x if x.is_finite() and x > 0 else None


def _rows(rows: list[dict], kinds: tuple[str, ...]) -> Prices:
    out: Prices = {}
    for r in rows:
        for kind in kinds:
            f = KIND_FIELDS[kind]
            lo, hi = (next((a for a in (_amount(r.get(f[i])), _amount(r.get(f[i + 2]))) if a), None) for i in (0, 1))
            if lo and hi:
                out.setdefault(int(r["commodity_id"]), {})[kind] = (min(lo, hi), max(lo, hi))
    return out


def _district_day(lists: dict, did: int, day: date, today: date) -> Prices:
    markets = lists["markets"].get(did, [])

    def load() -> Prices:
        with _client() as c:
            body = c.post(REPORTS + "market-daily-price-report", json={
                "division_id": [lists["districts"][did]["division_id"]], "district_id": [did],
                "upazila_id": sorted({m["upazila_id"] for m in markets}), "market_id": [m["value"] for m in markets],
                "price_type_id": ["Wholesale", "Retail"], "select_type": "Daily", "year": 0, "month_id": 0, "week_id": 0,
                "price_date": day.isoformat()}).raise_for_status().json()
        return _rows(body.get("data") or [], ("retail", "wholesale"))  # "data Not found!" = no list that day

    # markets report through the day, and late: the last days are asked again every half hour
    return _cached((did, day), 1_800 if (today - day).days < 3 else 43_200, load)


def _latest(lists: dict, did: int, start: date, today: date, back: int) -> tuple[date | None, Prices]:
    for n in range(back):
        prices = _district_day(lists, did, start - timedelta(days=n), today)
        if prices:
            return start - timedelta(days=n), prices
    return None, {}


def _national() -> tuple[date, Prices]:
    def load() -> tuple[date, Prices]:
        body = _get(REPORTS + "daily-price-scroll")
        prices = _rows(body["data"], ("retail",))
        for cid, p in _rows(body["datasWholeSale"], ("wholesale",)).items():
            prices.setdefault(cid, {}).update(p)
        return max(date.fromisoformat(r["price_date"]) for r in body["data"]), prices
    return _cached("national", 1_800, load)


# --- what the owner grows ---------------------------------------------------------------------------------------
SEASON_WORDS = {"boro": {"boro", "বোরো"}, "aman": {"aman", "amon", "আমন"}, "aus": {"aus", "aush", "আউশ"}}
OTHER_NAMES = {"eggplant": "brinjal", "corn": "maize", "chilli": "chili", "chillies": "chili", "tomatoes": "tomato",
               "মরিচ": "chili", "শিম": "bean", "শীম": "bean", "beans": "bean", "ডাল": "dal", "dal": "dal"}
NOT_A_CROP = {"rice", "new", "old", "local", "imported", "hybrid", "big", "small", "fine", "coarse", "medium", "red", "white",
              "green", "loose", "seed", "boro", "aman", "amon", "aus", "aush", "winter", "summer", "sweet", "dry", "dried",
              "vegetable", "vegetables", "crop", "field", "dal", "দেশি", "দেশী", "দেশীয়", "হাইব্রিড", "নতুন", "লাল", "সাদা", "মিষ্টি",
              "কাঁচা", "সবুজ", "বীজ", "বোরো", "আমন", "আউশ", "চাষ", "সবজি", "শীতের", "ছোট", "বড়"}
NOT_SOLD = {"imported", "black", "আমদানিকৃত"}  # a farmer here does not sell these
# goods at quite another price: only when the owner's crop says the word
SPECIAL = {"dried": {"dried", "dry", "শুকনা", "শুকনো"}, "dry": {"dried", "dry", "শুকনা", "শুকনো"},
           "yardlong": {"yardlong", "বরবটি"}, "sweet": {"sweet", "মিষ্টি"}}
NOT_CROPS = {30, 31, 35, 36, 37, 38, 39, 40, 44, 45}  # oil, oil cake, leather, milk, poultry, meat, egg, fish, others, fertilizer


def _tokens(text: str) -> set[str]:
    words = re.split(r"[^\wঀ-৿]+", unicodedata.normalize("NFC", text).casefold())
    return {OTHER_NAMES.get(w, GOODS.get(w, w)) for w in words if len(w) > 1}


def crop_goods(crop: str, season_name: str, goods: dict[int, dict]) -> list[int]:
    """The list's goods that are this crop. Rice = paddy (what a farmer sells), of this season when the list says so."""
    want = _tokens(crop)
    if "rice" in want:
        paddy = {i: _tokens(g["text_en"]) for i, g in goods.items()
                 if g["commodity_group_id"] == 26 and "paddy" in g["text_en"].casefold() and "ধান" in g["text_bn"]}
        season = SEASON_WORDS.get(season_name) or next((s for s in SEASON_WORDS.values() if s & want), set())
        return [i for i, words in paddy.items() if not season or season & words]
    plain, out = want - NOT_A_CROP, []
    for i, g in goods.items():
        have = _tokens(f"{g['text_en']} {g['text_bn']}")
        if g["commodity_group_id"] in NOT_CROPS or not plain & have or NOT_SOLD & have:
            continue
        if any(mark in have and not said & want for mark, said in SPECIAL.items()) and not (
                "sweet" in have and "potato" not in plain):
            continue
        out.append(i)
    return out


# --- the page ---------------------------------------------------------------------------------------------------
def _price(kind: str, p: dict, before: dict, good: dict, units: dict) -> dict | None:
    """One price as shown. Wholesale is listed per quintal; shown per kg, the unit a season plan uses."""
    if kind not in p:
        return None
    unit_id = good["unit_whole_sale" if kind == "wholesale" else "unit_retail"]
    per_kg = unit_id == QUINTAL
    lo, hi = (x / 100 if per_kg else x for x in p[kind])
    unit = units.get(2 if per_kg or unit_id in KILO else unit_id) or {"text_bn": "", "text_en": ""}
    change = None
    if kind in before:
        old = sum(before[kind])
        change = f"{(sum(p[kind]) - old) * 100 / old:.1f}"
    return {"low": money_str(lo), "high": money_str(hi), "per_kg": per_kg or unit_id in KILO,
            "unit_bn": unit["text_bn"].strip(), "unit_en": unit["text_en"].strip(), "change_pct": change}


def _item(cid: int, p: dict, before: Prices, lists: dict, scope: str) -> dict:
    g = lists["goods"][cid]
    return {"id": cid, "name_bn": " ".join(g["text_bn"].split()), "name_en": " ".join(g["text_en"].split()),
            "group_id": g["commodity_group_id"], "scope": scope,
            **{k: _price(k, p, before.get(cid, {}), g, lists["units"]) for k in ("wholesale", "retail")}}


def _plan(season: FarmingSeason, items: list[dict]) -> dict | None:
    """The owner's own expected price next to the wholesale range. Words for the owner; no check reads it."""
    expected = season.expected_price_expected
    ranges = [i["wholesale"] for i in items if i["wholesale"] and i["wholesale"]["per_kg"]]
    if expected is None or not ranges or season.output_unit != "kg":
        return None
    lo, hi = min(Decimal(r["low"]) for r in ranges), max(Decimal(r["high"]) for r in ranges)
    return {"expected": money_str(expected), "market_low": money_str(lo), "market_high": money_str(hi),
            "position": "above" if expected > hi else "below" if expected < lo else "within"}


def page(db: Session, profile: BusinessProfile, district_id: int | None, today: date) -> dict:
    """district_id: None = the profile's own district; 0 = the average of the whole country."""
    try:
        lists = _lists()
        if district_id and district_id not in lists["districts"]:
            raise field_error("district_id", "err.field.invalid")
        if district_id is None:
            mine = bd_geo.district(profile.district)
            district_id = next((i for i, d in lists["districts"].items()
                                if mine and mine in (bd_geo.district(d["text_en"]), bd_geo.district(d["text_bn"]))), 0)
        day, prices = _latest(lists, district_id, today, today, LOOK_BACK) if district_id else (None, {})
        before: Prices = {}
        if day:
            before = _latest(lists, district_id, day - timedelta(days=7), today, 3)[1]
        scope = "district" if day else "national"
        national_day, national = _national()
        if not day:
            day, prices = national_day, national
        crops = []
        if profile.activity_type == "crop_farm":
            for s in db.scalars(select(FarmingSeason).where(FarmingSeason.profile_id == profile.id,
                                                            FarmingSeason.status != "closed")
                                .order_by(FarmingSeason.expected_harvest_date)):
                ids = crop_goods(s.crop_name, s.season_name, lists["goods"])
                items = [_item(i, prices[i], before, lists, scope) for i in ids if i in prices]
                if not any(i["wholesale"] for i in items):  # not sold in this district that day: the country's average
                    items = [_item(i, national[i], {}, lists, "national") for i in ids if i in national]
                crops.append({"season_id": s.id, "crop_name": s.crop_name, "season_name": s.season_name,
                              "season_label": s.season_label, "items": items, "plan": _plan(s, items)})
    except SourceDown:
        raise AppError("SERVICE_UNAVAILABLE", 503, "market.err.down") from None
    items = [_item(i, p, before, lists, scope) for i, p in prices.items() if i in lists["goods"]]
    used = {i["group_id"] for i in items}
    return {
        "price_date": day, "scope": scope, "district_id": district_id,
        "districts": sorted(({"id": i, "name_bn": d["text_bn"].strip(), "name_en": d["text_en"].strip()}
                             for i, d in lists["districts"].items()), key=lambda d: d["name_en"]),
        "groups": [{"id": i, "name_bn": g["text_bn"].strip(), "name_en": g["text_en"].strip()}
                   for i, g in lists["groups"].items() if i in used],
        "items": sorted(items, key=lambda i: (i["group_id"], i["name_en"].casefold())),
        "crops": crops, "source_url": SOURCE_URL,
    }
