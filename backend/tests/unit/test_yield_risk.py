"""yield_risk_service (SUG-68 rice, SUG-70 potato/jute): lookup by season or crop and former district, every
fallback to the assumed 20%, and a sanity check of the committed tables written by ml/yield_risk/train.py."""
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
    yrs._table = yrs._crops = yrs._UNSET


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


def crops_fixture() -> dict:
    return {"schema": "bb-yield-risk-v1", "method": "M1 gradient boosting", "data_until": 2025,
            "district_to_area": {"Munshiganj": "Dhaka", "Faridpur": "Faridpur"},
            "fall": {"Potato": {"Dhaka": "-0.016", "national": "-0.092"},
                     "Jute": {"Faridpur": "-0.120", "national": "-0.147"}}}


def test_potato_and_jute_any_season() -> None:
    yrs.set_table(fixture_table(), crops_fixture())
    assert yrs.yield_shortfall("Potato (Diamant)", "winter_vegetables", "Munshiganj", HARVEST) == {
        "pct": "0.016", "source": "model", "method_version": "bb-yield-risk-v1/M1 gradient boosting",
        "data_until": "2025", "crop": "Potato", "area": "Dhaka", "scope": "area_average"}
    assert yrs.yield_shortfall("আলু", "other", "Rangpur", HARVEST)["pct"] == "0.092"         # national
    assert yrs.yield_shortfall("Tossa pat", "aus", "Faridpur", HARVEST)["pct"] == "0.120"
    assert yrs.yield_shortfall("পাট", None, None, HARVEST)["crop"] == "Jute"
    assert yrs.yield_shortfall("Rice", "boro", "Dhaka", HARVEST)["season"] == "Boro"         # rice unchanged


@pytest.mark.parametrize("name", ["patol", "পটল", "আলুবোখারা", "পাটশাক", "Wheat"])
def test_other_words_stay_assumed(name) -> None:
    yrs.set_table(fixture_table(), crops_fixture())
    assert yrs.yield_shortfall(name, "other", "Faridpur", HARVEST)["source"] == "assumed"


def test_no_or_stale_crops_table_falls_back(tmp_path, monkeypatch) -> None:
    yrs.set_table(fixture_table(), crops_fixture())
    assert yrs.yield_shortfall("Potato", "other", "Dhaka", date(2028, 1, 10))["source"] == "assumed"
    f = tmp_path / "c.json"
    f.write_text(_bad(lambda t: t["fall"].pop("Aus")), encoding="utf-8")  # rice keys in the crops file
    monkeypatch.setattr(yrs, "CROPS_PATH", f)
    yrs._crops = yrs._UNSET
    assert yrs.crops_table() is None
    assert yrs.yield_shortfall("Potato", "other", "Dhaka", HARVEST) == {"pct": "0.20", "source": "assumed"}


def test_committed_crops_table_is_sane() -> None:
    yrs._crops = yrs._UNSET
    t = yrs.crops_table()
    assert t is not None, "backend/app/data/yield_risk_crops_v1.json missing or invalid"
    assert t["data_until"] >= 2025 and set(t["fall"]) == {"Potato", "Jute"}
    assert set(t["district_to_area"]) == set(bd_geo.DISTRICTS)
