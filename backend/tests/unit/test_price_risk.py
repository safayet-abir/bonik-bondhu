"""price_risk_service (SUG-67): lookup, district -> division, every fallback to the assumed 15%,
and a sanity check of the committed table written by ml/price_risk/train.py."""
from __future__ import annotations

import copy
import json
from datetime import date

import pytest

from app.services import bd_geo
from app.services import price_risk_service as prs

COMMODITIES = ["rice_coarse", "wheat_flour", "lentils_masur", "oil_palm"]


def months(vals: list[str]) -> dict:
    return {str(m): list(vals) for m in range(1, 13)}


def fixture_table(until: str = "2026-09") -> dict:
    rise = {c: {"national": months(["0.010", "0.020", "0.030", "0.040", "0.050", "0.060"])} for c in COMMODITIES}
    rise["rice_coarse"]["Dhaka"] = months(["0.100", "0.110", "0.120", "0.130", "0.140", "0.150"])
    fall = {c: {"national": months(["-0.010", "-0.020", "-0.030", "-0.040", "-0.050", "-0.060"])} for c in COMMODITIES}
    fall["rice_coarse"]["Dhaka"] = months(["-0.011", "-0.022", "-0.033", "-0.044", "-0.055", "-0.066"])
    return {"schema": "bb-price-risk-v1", "method": {"rise": "M1 gradient boosting", "fall": "B1 history"},
            "data_until": until, "commodities": COMMODITIES, "rise": rise, "fall": fall}


@pytest.fixture(autouse=True)
def restore():
    yield
    prs._table = prs._UNSET  # next caller reloads the real file


AS_OF = date(2026, 12, 1)


def test_division_mapping() -> None:
    assert prs.division_of("Dhaka") == "Dhaka"
    assert prs.division_of(" cox's bazar ") == "Chittagong"
    assert prs.division_of("Bogura District") == "Rajshahi"
    assert prs.division_of("ঢাকা") == "Dhaka" and prs.division_of("সিলেট জেলা") == "Sylhet"
    assert prs.division_of("Atlantis") is None and prs.division_of(None) is None
    assert len(bd_geo.DISTRICTS) == 64 and len({d for d, _ in bd_geo.DISTRICTS.values()}) == 8
    assert bd_geo.district("চাঁপাইনবাবগঞ্জ") == "Chapai Nawabganj" and bd_geo.district("Jashore") == "Jessore"


def test_shop_rise_averages_four_commodities_at_three_months() -> None:
    prs.set_table(fixture_table())
    r = prs.shop_price_rise("grocery", "Dhaka", AS_OF)
    # h=3: rice Dhaka 0.120, others national 0.030 -> mean 0.0525 -> 0.053 (half-up)
    assert r == {"pct": "0.053", "source": "model", "method_version": "bb-price-risk-v1/M1 gradient boosting",
                 "data_until": "2026-09", "horizon_months": 3, "division": "Dhaka"}
    assert prs.shop_price_rise("মুদি দোকান", "Rangpur", AS_OF)["pct"] == "0.030"  # Rangpur not in table -> national
    assert prs.shop_price_rise("grocery", "nowhere", AS_OF)["division"] == "national"


def test_harvest_fall_uses_months_to_harvest_capped_at_six() -> None:
    prs.set_table(fixture_table())
    r = prs.harvest_price_fall("Rice", "Dhaka", AS_OF, date(2027, 5, 5))  # 5 months
    assert (r["pct"], r["horizon_months"], r["source"]) == ("0.055", 5, "model")
    assert prs.harvest_price_fall("Boro dhan", "Dhaka", AS_OF, date(2028, 1, 1))["horizon_months"] == 6
    assert prs.harvest_price_fall("ধান", "Dhaka", AS_OF, date(2026, 12, 20))["horizon_months"] == 1
    assert prs.harvest_price_fall("rice", "Khulna", AS_OF, date(2027, 2, 1))["pct"] == "0.020"


@pytest.mark.parametrize("call", [
    lambda: prs.shop_price_rise("tailoring", "Dhaka", AS_OF),             # business not covered
    lambda: prs.shop_price_rise(None, "Dhaka", AS_OF),
    lambda: prs.harvest_price_fall("Potato", "Dhaka", AS_OF, date(2027, 3, 1)),  # crop not covered
    lambda: prs.shop_price_rise("grocery", "Dhaka", date(2027, 4, 1)),     # data older than 6 months
])
def test_uncovered_or_stale_falls_back(call) -> None:
    prs.set_table(fixture_table())
    assert call() == {"pct": "0.15", "source": "assumed"}


def test_last_fresh_month_still_uses_model() -> None:
    prs.set_table(fixture_table())
    assert prs.shop_price_rise("grocery", "Dhaka", date(2027, 3, 31))["source"] == "model"


def test_no_table_falls_back() -> None:
    prs.set_table(None)
    assert prs.shop_price_rise("grocery", "Dhaka", AS_OF) == {"pct": "0.15", "source": "assumed"}
    assert prs.harvest_price_fall("rice", "Dhaka", AS_OF, date(2027, 5, 5)) == {"pct": "0.15", "source": "assumed"}


def _bad(mutate) -> dict:
    t = copy.deepcopy(fixture_table())
    mutate(t)
    return t


@pytest.mark.parametrize("content", [
    "not json",
    json.dumps(_bad(lambda t: t.update(schema="other"))),
    json.dumps(_bad(lambda t: t["rise"]["oil_palm"]["national"]["1"].__setitem__(0, "1.5"))),   # > 100%
    json.dumps(_bad(lambda t: t["fall"]["oil_palm"]["national"]["1"].__setitem__(0, "0.10"))),  # fall must be <= 0
    json.dumps(_bad(lambda t: t["rise"]["oil_palm"]["national"].pop("7"))),                    # month missing
    json.dumps(_bad(lambda t: t["fall"]["rice_coarse"].pop("national"))),
    json.dumps(_bad(lambda t: t.pop("data_until"))),
])
def test_broken_file_falls_back(tmp_path, monkeypatch, content) -> None:
    f = tmp_path / "t.json"
    f.write_text(content, encoding="utf-8")
    monkeypatch.setattr(prs, "TABLE_PATH", f)
    prs._table = prs._UNSET
    assert prs.table() is None
    assert prs.shop_price_rise("grocery", "Dhaka", AS_OF)["source"] == "assumed"


def test_missing_file_falls_back(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(prs, "TABLE_PATH", tmp_path / "absent.json")
    prs._table = prs._UNSET
    assert prs.table() is None


def test_committed_table_is_sane() -> None:
    prs._table = prs._UNSET
    t = prs.table()
    assert t is not None, "backend/app/data/price_risk_v1.json missing or invalid"
    assert t["commodities"] == COMMODITIES and t["data_until"] >= "2026-01"
    assert set(t["method"]) == {"rise", "fall"} and set(t["test_summary"]) == {"rise", "fall"}
    for side in ("rise", "fall"):
        assert set(t[side]) == set(COMMODITIES)
        for by_div in t[side].values():
            assert set(by_div) - {"national"} <= {d for d, _ in bd_geo.DISTRICTS.values()}


def test_an_upazila_is_one_place_in_either_script():  # 14 Dec: a farm in "সিংগাইর" missed the news of Singair
    from app.services.news_service import canon

    for bn, en in (("সিংগাইর", "Singair"), ("সিঙ্গাইর", "Singair Upazila"), ("লাকসাম", "Laksam"), ("সাভার", "Savar"),
                   ("কালিয়াকৈর", "Kaliakoir"), ("ফুলবাড়ি", "Fulbari"), ("নারায়ণগঞ্জ সদর", "Narayanganj Sadar")):
        assert canon(bn) == canon(en) != "", (bn, canon(bn), canon(en))
    assert canon("অজানা গ্রাম") == "অজানা গ্রাম"
