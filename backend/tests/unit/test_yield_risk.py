"""yield_risk_service (SUG-68): lookup by season and former district, every fallback to the assumed 20%,
and a sanity check of the committed table written by ml/yield_risk/train.py."""
from __future__ import annotations

import copy
import json
from datetime import date

import pytest

from app.services import bd_geo
from app.services import yield_risk_service as yrs

HARVEST = date(2027, 5, 5)


def fixture_table(until: int = 2025) -> dict:
    return {"schema": "bb-yield-risk-v1", "method": "M1 gradient boosting", "data_until": until,
            "district_to_area": {"Dhaka": "Dhaka", "Gazipur": "Dhaka", "Sunamganj": "Sylhet"},
            "fall": {"Aus": {"Dhaka": "-0.180", "national": "-0.110"},
                     "Aman": {"Dhaka": "-0.060", "national": "-0.100"},
                     "Boro": {"Dhaka": "-0.030", "Sylhet": "-0.107", "national": "-0.043"}}}


@pytest.fixture(autouse=True)
def restore():
    yield
    yrs._table = yrs._UNSET


def test_lookup_by_season_and_former_district() -> None:
    yrs.set_table(fixture_table())
    assert yrs.yield_shortfall("Rice", "boro", "Dhaka", HARVEST) == {
        "pct": "0.030", "source": "model", "method_version": "bb-yield-risk-v1/M1 gradient boosting",
        "data_until": "2025", "season": "Boro", "area": "Dhaka", "scope": "area_average"}
    assert yrs.yield_shortfall("ধান", "boro", "সুনামগঞ্জ", HARVEST)["pct"] == "0.107"   # haor area
    assert yrs.yield_shortfall("BRRI dhan 29", "aus", "Gazipur", HARVEST)["pct"] == "0.180"
    r = yrs.yield_shortfall("rice", "aman", "Atlantis", HARVEST)
    assert (r["pct"], r["area"]) == ("0.100", "national")
    assert yrs.yield_shortfall("rice", "aman", "Sunamganj", HARVEST)["area"] == "national"  # area not in season


@pytest.mark.parametrize("args", [
    ("Potato", "boro", "Dhaka", HARVEST),                         # not rice
    ("Rice", "winter_vegetables", "Dhaka", HARVEST),              # not a rice season
    ("Rice", "other", "Dhaka", HARVEST),
    (None, None, None, HARVEST),
    ("Rice", "boro", "Dhaka", date(2028, 1, 10)),                 # > data_until + 2
])
def test_uncovered_or_stale_falls_back(args) -> None:
    yrs.set_table(fixture_table())
    assert yrs.yield_shortfall(*args) == {"pct": "0.20", "source": "assumed"}


def test_last_fresh_year_still_uses_model() -> None:
    yrs.set_table(fixture_table())
    assert yrs.yield_shortfall("Rice", "boro", "Dhaka", date(2027, 12, 31))["source"] == "model"


def test_no_table_falls_back() -> None:
    yrs.set_table(None)
    assert yrs.yield_shortfall("Rice", "boro", "Dhaka", HARVEST) == {"pct": "0.20", "source": "assumed"}


def _bad(mutate) -> str:
    t = copy.deepcopy(fixture_table())
    mutate(t)
    return json.dumps(t)


@pytest.mark.parametrize("content", [
    "{",
    _bad(lambda t: t.update(schema="x")),
    _bad(lambda t: t.update(data_until="2025")),
    _bad(lambda t: t["fall"].pop("Aus")),
    _bad(lambda t: t["fall"]["Boro"].pop("national")),
    _bad(lambda t: t["fall"]["Boro"].__setitem__("Dhaka", "0.05")),    # a "fall" must be <= 0
    _bad(lambda t: t["fall"]["Boro"].__setitem__("Dhaka", "-0.95")),   # beyond -80%
])
def test_broken_file_falls_back(tmp_path, monkeypatch, content) -> None:
    f = tmp_path / "t.json"
    f.write_text(content, encoding="utf-8")
    monkeypatch.setattr(yrs, "TABLE_PATH", f)
    yrs._table = yrs._UNSET
    assert yrs.table() is None
    assert yrs.yield_shortfall("Rice", "boro", "Dhaka", HARVEST)["source"] == "assumed"


def test_committed_table_is_sane() -> None:
    yrs._table = yrs._UNSET
    t = yrs.table()
    assert t is not None, "backend/app/data/yield_risk_v1.json missing or invalid"
    assert t["data_until"] >= 2025 and set(t["test_summary"]) >= {"below_bound", "n"}
    # every one of the 64 districts maps to an area the table knows (Boro is grown everywhere)
    assert set(t["district_to_area"]) == set(bd_geo.DISTRICTS)
    assert set(t["district_to_area"].values()) <= set(t["fall"]["Boro"]) - {"national"}
