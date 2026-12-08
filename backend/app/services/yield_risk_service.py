"""Learned yield-shortfall severity for rice farms (SUG-68; plan docs/05_Development/YIELD_RISK_MODEL_PLAN.md).

The table `app/data/yield_risk_v1.json` is written by `ml/yield_risk/train.py` (our model, trained on BBS rice
yields 1983-2025 by former district). It gives the AREA's bad-year (1 in 10) yield shortfall for Aus/Aman/Boro;
a single farm can fall further, and the screen says so. Code still calculates every money figure; a scenario
never changes the status (DEC-30).

Potato and jute (SUG-70, plan docs/05_Development/YIELD_RISK_OTHER_CROPS_PLAN.md): a separate model with the same
rules, table `app/data/yield_risk_crops_v1.json`, any season.

Anything unusable -> the old assumed 20% with `source: "assumed"`: no/broken/out-of-range table, a crop or
season the data does not cover, or a harvest more than 2 years after the data ends."""
from __future__ import annotations

import json
import logging
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import bd_geo

log = logging.getLogger("bonik.yield_risk")
DATA = Path(__file__).resolve().parents[1] / "data"
TABLE_PATH = DATA / "yield_risk_v1.json"
CROPS_PATH = DATA / "yield_risk_crops_v1.json"
SCHEMA = "bb-yield-risk-v1"
ASSUMED = Decimal("0.20")            # SUG-12
STALE_YEARS = 2
LO, HI = Decimal("-0.8"), Decimal("0")
RICE_WORDS = ("rice", "paddy", "dhan", "ধান", "চাল")
SEASONS = {"aus": "Aus", "aman": "Aman", "boro": "Boro"}
# whole words only: "patol" (pointed gourd) is not jute, "আলুবোখারা" is not potato
CROP_WORDS = {"Potato": {"potato", "potatoes", "alu", "aloo", "আলু"}, "Jute": {"jute", "pat", "paat", "পাট"}}

_UNSET = object()
_table: object = _UNSET
_crops: object = _UNSET


def _check(t: dict, keys=tuple(SEASONS.values())) -> dict:
    assert t["schema"] == SCHEMA and isinstance(t["data_until"], int)
    assert set(t["fall"]) == set(keys)
    for by_area in t["fall"].values():
        assert "national" in by_area and all(LO <= Decimal(v) <= HI for v in by_area.values())
    assert isinstance(t["district_to_area"], dict)
    return t


def _load(path: Path, keys) -> dict | None:
    try:
        return _check(json.loads(path.read_text(encoding="utf-8")), keys)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as exc:
        log.warning("yield-risk table unusable, using assumed 20%%", extra={"error": type(exc).__name__})
        return None


def table() -> dict | None:
    global _table
    if _table is _UNSET:
        _table = _load(TABLE_PATH, tuple(SEASONS.values()))
    return _table  # type: ignore[return-value]


def crops_table() -> dict | None:
    global _crops
    if _crops is _UNSET:
        _crops = _load(CROPS_PATH, tuple(CROP_WORDS))
    return _crops  # type: ignore[return-value]


def set_table(t: dict | None, crops: dict | None = None) -> None:
    """Tests: fixture tables (checked like the real ones), or None = no table (assumed 20%)."""
    global _table, _crops
    _table = _check(t) if t is not None else None
    _crops = _check(crops, tuple(CROP_WORDS)) if crops is not None else None


def _found(t: dict, key: str, district: str | None, label: str) -> dict:
    d = bd_geo.district(district)
    area = t["district_to_area"].get(d) if d else None
    by_area = t["fall"][key]
    if area not in by_area:
        area = "national"
    return {"pct": str(abs(Decimal(by_area[area]))), "source": "model", "method_version": f"{SCHEMA}/{t['method']}",
            "data_until": str(t["data_until"]), label: key, "area": area, "scope": "area_average"}


def yield_shortfall(crop_name: str | None, season_name: str | None, district: str | None, harvest: date) -> dict:
    """Rice in Aus/Aman/Boro, or potato/jute in any season: the area's 1-in-10 bad-year shortfall below normal,
    else assumed 20%."""
    name = (crop_name or "").lower()
    if any(w in name for w in RICE_WORDS):
        t, season = table(), SEASONS.get((season_name or "").lower())
        if t is not None and season is not None and harvest.year <= t["data_until"] + STALE_YEARS:
            return _found(t, season, district, "season")
    else:
        words = set(re.split(r"[\s\d.,:;!?'\"()\[\]/\\।–—_-]+", name))  # not \w: it splits Bangla vowel signs
        crop = next((c for c, ws in CROP_WORDS.items() if words & ws), None)
        t = crops_table()
        if crop and t is not None and harvest.year <= t["data_until"] + STALE_YEARS:
            return _found(t, crop, district, "crop")
    return {"pct": str(ASSUMED), "source": "assumed"}
