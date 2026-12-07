"""Learned price-scenario severities (SUG-67; plan docs/05_Development/PRICE_RISK_MODEL_PLAN.md §11).

The table `app/data/price_risk_v1.json` is written by `ml/price_risk/train.py` (our model, trained on WFP
Bangladesh retail prices). It only supplies the % of two what-if scenarios; code still calculates every money
figure and a scenario never changes the assessment status (DEC-30).

Anything unusable -> the old assumed 15% with `source: "assumed"`: no table, broken/odd table, value out of
range, data older than 6 months, or a business the data does not cover."""
from __future__ import annotations

import json
import logging
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

log = logging.getLogger("bonik.price_risk")
TABLE_PATH = Path(__file__).resolve().parents[1] / "data" / "price_risk_v1.json"
SCHEMA = "bb-price-risk-v1"
ASSUMED = Decimal("0.15")            # SUG-09 / SUG-12, used whenever the table cannot answer
SHOP_HORIZON_MONTHS = 3              # the shop check looks 90 days ahead
STALE_MONTHS = 6
RANGE = {"rise": (Decimal("0"), Decimal("1")), "fall": (Decimal("-0.8"), Decimal("0"))}
SHOP_WORDS = ("grocery", "grocer", "mudi", "rice", "dal", "oil", "food", "মুদি", "চাল", "ডাল", "তেল", "খাদ্য")
RICE_WORDS = ("rice", "paddy", "dhan", "boro", "aman", "aus", "ধান", "চাল")

DIVISIONS = {  # 64 districts -> 8 divisions (English and Bangla spellings)
    "Barisal": "barguna barisal barishal bhola jhalokati jhalokathi patuakhali pirojpur "
               "বরগুনা বরিশাল ভোলা ঝালকাঠি পটুয়াখালী পিরোজপুর",
    "Chittagong": "bandarban brahmanbaria chandpur chittagong chattogram comilla cumilla coxsbazar feni khagrachari "
                  "khagrachhari lakshmipur laxmipur noakhali rangamati বান্দরবান ব্রাহ্মণবাড়িয়া চাঁদপুর চট্টগ্রাম "
                  "কুমিল্লা কক্সবাজার ফেনী খাগড়াছড়ি লক্ষ্মীপুর নোয়াখালী রাঙ্গামাটি রাঙামাটি",
    "Dhaka": "dhaka faridpur gazipur gopalganj kishoreganj kishorganj madaripur manikganj munshiganj narayanganj "
             "narsingdi rajbari shariatpur tangail ঢাকা ফরিদপুর গাজীপুর গোপালগঞ্জ কিশোরগঞ্জ মাদারীপুর মানিকগঞ্জ "
             "মুন্সীগঞ্জ মুন্সিগঞ্জ নারায়ণগঞ্জ নরসিংদী রাজবাড়ী শরীয়তপুর টাঙ্গাইল",
    "Khulna": "bagerhat chuadanga jessore jashore jhenaidah khulna kushtia magura meherpur narail satkhira "
              "বাগেরহাট চুয়াডাঙ্গা যশোর ঝিনাইদহ খুলনা কুষ্টিয়া মাগুরা মেহেরপুর নড়াইল সাতক্ষীরা",
    "Mymensingh": "jamalpur mymensingh netrokona netrakona sherpur জামালপুর ময়মনসিংহ নেত্রকোণা নেত্রকোনা শেরপুর",
    "Rajshahi": "bogra bogura joypurhat naogaon natore chapainawabganj nawabganj pabna rajshahi sirajganj "
                "বগুড়া জয়পুরহাট নওগাঁ নাটোর চাঁপাইনবাবগঞ্জ পাবনা রাজশাহী সিরাজগঞ্জ",
    "Rangpur": "dinajpur gaibandha kurigram lalmonirhat nilphamari panchagarh rangpur thakurgaon "
               "দিনাজপুর গাইবান্ধা কুড়িগ্রাম লালমনিরহাট নীলফামারী পঞ্চগড় রংপুর ঠাকুরগাঁও",
    "Sylhet": "habiganj moulvibazar maulvibazar sunamganj sylhet হবিগঞ্জ মৌলভীবাজার সুনামগঞ্জ সিলেট",
}
_DISTRICT = {name: div for div, names in DIVISIONS.items() for name in names.split()}
_UNSET = object()
_table: object = _UNSET


def division_of(district: str | None) -> str | None:
    key = re.sub(r"[\s'’.-]|district|জেলা", "", (district or "").lower())
    return _DISTRICT.get(key)


def _month_index(d: date) -> int:
    return d.year * 12 + d.month - 1


def _check(t: dict) -> dict:
    assert t["schema"] == SCHEMA
    y, m = (int(x) for x in t["data_until"].split("-"))
    t["_until"] = y * 12 + m - 1
    for side, (lo, hi) in RANGE.items():
        for by_div in t[side].values():
            assert "national" in by_div
            for months in by_div.values():
                assert sorted(months, key=int) == [str(i) for i in range(1, 13)]
                for vals in months.values():
                    assert len(vals) == 6 and all(lo <= Decimal(v) <= hi for v in vals)
    return t


def table() -> dict | None:
    global _table
    if _table is _UNSET:
        try:
            _table = _check(json.loads(TABLE_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as exc:
            log.warning("price-risk table unusable, using assumed 15%%", extra={"error": type(exc).__name__})
            _table = None
    return _table  # type: ignore[return-value]


def set_table(t: dict | None) -> None:
    """Tests: a fixture table (checked like the real one), or None = no table (assumed 15%)."""
    global _table
    _table = _check(t) if t is not None else None


def _assumed() -> dict:
    return {"pct": str(ASSUMED), "source": "assumed"}


def _lookup(side: str, commodities: list[str], district: str | None, as_of: date, months: int) -> dict:
    t = table()
    if t is None or _month_index(as_of) > t["_until"] + STALE_MONTHS:
        return _assumed()
    h = max(1, min(6, months))
    div = division_of(district)
    vals = []
    for c in commodities:
        by_div = t[side].get(c)
        if by_div is None:
            return _assumed()
        vals.append(Decimal(by_div.get(div or "national", by_div["national"])[str(as_of.month)][h - 1]))
    pct = abs(sum(vals) / len(vals)).quantize(Decimal("0.001"), ROUND_HALF_UP)
    return {"pct": str(pct), "source": "model", "method_version": f"{SCHEMA}/{t['method'][side]}",
            "data_until": t["data_until"], "horizon_months": h, "division": div or "national"}


def shop_price_rise(business_category: str | None, district: str | None, as_of: date) -> dict:
    """Food/grocery shops: average 90th-percentile rise of rice, flour, lentils, oil over 3 months."""
    cat = (business_category or "").lower()
    t = table()
    if t is None or not any(w in cat for w in SHOP_WORDS):
        return _assumed()
    return _lookup("rise", t["commodities"], district, as_of, SHOP_HORIZON_MONTHS)


def harvest_price_fall(crop_name: str | None, district: str | None, as_of: date, harvest: date) -> dict:
    """Rice farms: 10th-percentile fall of the coarse-rice price from now until harvest (1..6 months)."""
    crop = (crop_name or "").lower()
    if not any(w in crop for w in RICE_WORDS):
        return _assumed()
    return _lookup("fall", ["rice_coarse"], district, as_of, _month_index(harvest) - _month_index(as_of))
