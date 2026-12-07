"""Learned yield-shortfall severity for rice farms (SUG-68; plan docs/05_Development/YIELD_RISK_MODEL_PLAN.md).

The table `app/data/yield_risk_v1.json` is written by `ml/yield_risk/train.py` (our model, trained on BBS rice
yields 1983-2025 by former district). It gives the AREA's bad-year (1 in 10) yield shortfall for Aus/Aman/Boro;
a single farm can fall further, and the screen says so. Code still calculates every money figure; a scenario
never changes the status (DEC-30).

Anything unusable -> the old assumed 20% with `source: "assumed"`: no/broken/out-of-range table, a crop or
season the data does not cover, or a harvest more than 2 years after the data ends."""
from __future__ import annotations

import json
import logging
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import bd_geo

log = logging.getLogger("bonik.yield_risk")
TABLE_PATH = Path(__file__).resolve().parents[1] / "data" / "yield_risk_v1.json"
SCHEMA = "bb-yield-risk-v1"
ASSUMED = Decimal("0.20")            # SUG-12
STALE_YEARS = 2
LO, HI = Decimal("-0.8"), Decimal("0")
RICE_WORDS = ("rice", "paddy", "dhan", "ধান", "চাল")
SEASONS = {"aus": "Aus", "aman": "Aman", "boro": "Boro"}

_UNSET = object()
_table: object = _UNSET


def _check(t: dict) -> dict:
    assert t["schema"] == SCHEMA and isinstance(t["data_until"], int)
    assert set(t["fall"]) == set(SEASONS.values())
    for by_area in t["fall"].values():
        assert "national" in by_area and all(LO <= Decimal(v) <= HI for v in by_area.values())
    assert isinstance(t["district_to_area"], dict)
    return t


def table() -> dict | None:
    global _table
    if _table is _UNSET:
        try:
            _table = _check(json.loads(TABLE_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as exc:
            log.warning("yield-risk table unusable, using assumed 20%%", extra={"error": type(exc).__name__})
            _table = None
    return _table  # type: ignore[return-value]


def set_table(t: dict | None) -> None:
    """Tests: a fixture table (checked like the real one), or None = no table (assumed 20%)."""
    global _table
    _table = _check(t) if t is not None else None


def yield_shortfall(crop_name: str | None, season_name: str | None, district: str | None, harvest: date) -> dict:
    """Rice in Aus/Aman/Boro: the area's 1-in-10 bad-year shortfall below normal, else assumed 20%."""
    t = table()
    season = SEASONS.get((season_name or "").lower())
    if (t is None or season is None or not any(w in (crop_name or "").lower() for w in RICE_WORDS)
            or harvest.year > t["data_until"] + STALE_YEARS):
        return {"pct": str(ASSUMED), "source": "assumed"}
    d = bd_geo.district(district)
    area = t["district_to_area"].get(d) if d else None
    by_area = t["fall"][season]
    if area not in by_area:
        area = "national"
    return {"pct": str(abs(Decimal(by_area[area]))), "source": "model", "method_version": f"{SCHEMA}/{t['method']}",
            "data_until": str(t["data_until"]), "season": season, "area": area, "scope": "area_average"}
