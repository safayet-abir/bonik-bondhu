"""Yield-risk model: train / validate / test, then write the app's lookup table (SUG-68).

Plan: docs/05_Development/YIELD_RISK_MODEL_PLAN.md (written before this ran). Run from this folder with the
price model's venv (same packages):  ..\\price_risk\\.venv\\Scripts\\python.exe -I train.py

Question learned: in a former district (23 BBS regions), for a rice season (Aus / Aman / Boro), how far below
normal does the area's average yield fall in a bad year, about 1 time in 10?
  normal  = straight-line trend of the previous 8 harvest years (>= 6 present) -> past only
  target  = yield(year) / normal(year) - 1 ;  bound = 0.10 quantile
Split by time: test = harvest years 2016-2025, measured after choosing. Choice: rolling validation, fold year
Y = 2004..2015 fitted only on years < Y; scores pool 2005..2015. Test fit uses years <= 2015.
Outputs: ../../backend/app/data/yield_risk_v1.json and reports/REPORT.md.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import date
from itertools import product
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_pinball_loss

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SHA = {"crops_former_district.csv": "f1a70f8b359212f7d2bc67bee123e3ef2b92bc6bc17874a799310637b1966a28",
       "crops_district.csv": "a0b6b982b1121621c3cf14c1ac57c595155f34eb33c329eade20a3a24895a45d",
       "districts.csv": "8a4b3e9ab0539239478597fbccf22d547dff0e668f5b159f1887f09f26532645"}
# `train.py` = rice (SUG-68); `train.py crops` = potato + jute (SUG-70, same rules, separate model and table,
# plan docs/05_Development/YIELD_RISK_OTHER_CROPS_PLAN.md) so the rice table never changes.
GROUP = sys.argv[1] if len(sys.argv) > 1 else "rice"
SEASONS, OUT_NAME, REPORT_NAME, WHAT = {
    "rice": (["Aus", "Aman", "Boro"], "yield_risk_v1.json", "REPORT.md", "Rice (Aus, Aman, Boro)"),
    "crops": (["Potato", "Jute"], "yield_risk_crops_v1.json", "REPORT_crops.md", "Potato and jute"),
}[GROUP]
OUT_TABLE = HERE.parent.parent / "backend" / "app" / "data" / OUT_NAME
OUT_REPORT = HERE / "reports" / REPORT_NAME
Q = 0.10
FIXED = -0.20                       # today's app (SUG-12)
PAST, MIN_PAST = 8, 6               # trend window
MIN_AREA = 1000                     # acres
ROLL_YEARS = range(2004, 2016)
SCORE_FROM = 2005
TEST_FROM = 2016
CLIP = (-0.8, 0.0)
CATEGORICAL = [True, True, True, False, False, False, False]
# features: season, unit, division, slope_pct, vol_8y, last_dev, worst_8y
GRID = [dict(max_depth=d, learning_rate=lr, max_iter=it, min_samples_leaf=leaf)
        for d, lr, it, leaf in product((3, 5), (0.05, 0.1), (200, 400), (20, 50))]


# --------------------------------------------------------------------------- data
def checked(name: str) -> Path:
    p = DATA / name
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    assert digest == SHA[name], f"{name} changed: {digest} (update SHA on purpose if new data)"
    return p


def load(name: str, key: str) -> dict[tuple[str, str], dict[int, float]]:
    s: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
    with checked(name).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["crop"] in SEASONS and r["yield"] and float(r["area_acres"] or 0) >= MIN_AREA:
                s[(r[key], r["crop"])][int(r["year"])] = float(r["yield"])
    return s


def geo() -> tuple[dict[str, str], dict[str, str]]:
    """district -> former district, former district -> division (must be unique)."""
    to_unit, unit_div = {}, {}
    with checked("districts.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            to_unit[r["district"]] = r["former_district"]
            assert unit_div.setdefault(r["former_district"], r["division"]) == r["division"], r
    return to_unit, unit_div


def deviations(ys: dict[int, float]) -> dict[int, tuple[float, float]]:
    """year -> (deviation from the past-only trend, trend slope as share of the trend value)."""
    out = {}
    for y in sorted(ys):
        pts = [(t, ys[t]) for t in range(y - PAST, y) if t in ys]
        if len(pts) < MIN_PAST:
            continue
        t, v = np.array(pts, dtype=float).T
        b, a = np.polyfit(t, v, 1)
        normal = a + b * y
        if normal > 0:
            out[y] = (ys[y] / normal - 1, b / normal)
    return out


def features(season: str, unit: str, div: str, units: list[str], divs: list[str],
             devs: dict[int, tuple[float, float]], slope: float, y: int) -> list[float]:
    past = [devs[t][0] for t in range(y - PAST, y) if t in devs]
    return [SEASONS.index(season), units.index(unit), divs.index(div), slope,
            float(np.std(past)) if len(past) >= 3 else np.nan,
            devs[y - 1][0] if (y - 1) in devs else np.nan,
            min(past) if past else np.nan]


def make_rows(series, unit_div):
    units, divs = sorted(unit_div), sorted(set(unit_div.values()))
    rows = []  # (x, target, year, unit, season)
    for (u, c), ys in series.items():
        devs = deviations(ys)
        for y, (d, slope) in devs.items():
            rows.append((features(c, u, unit_div[u], units, divs, devs, slope, y), d, y, u, c))
    return rows, units, divs


def xy(rows):
    return np.array([r[0] for r in rows], dtype=float), np.array([r[1] for r in rows], dtype=float)


# --------------------------------------------------------------------------- methods
def exceed(y, pred):
    return float(np.mean(y < pred))


def score(y, pred):
    return {"pinball": float(mean_pinball_loss(y, pred, alpha=Q)), "exceed": exceed(y, pred),
            "mean_bound": float(np.mean(pred)), "n": int(len(y))}


class Hist:
    """B1 (by season) or B2 (by season x unit, >= 10 rows else B1) empirical 10th percentile."""

    def __init__(self, by_unit):
        self.by_unit = by_unit

    def fit(self, X, y):
        g, s = defaultdict(list), defaultdict(list)
        for x, v in zip(X, y):
            g[(int(x[0]), int(x[1]))].append(v)
            s[int(x[0])].append(v)
        self.g = {k: float(np.quantile(v, Q)) for k, v in g.items() if len(v) >= 10}
        self.s = {k: float(np.quantile(v, Q)) for k, v in s.items()}
        self.all = float(np.quantile(y, Q))
        return self

    def predict(self, X):
        out = []
        for x in X:
            k = (int(x[0]), int(x[1]))
            out.append(self.g[k] if self.by_unit and k in self.g else self.s.get(int(x[0]), self.all))
        return np.array(out)


def gbm(params):
    return HistGradientBoostingRegressor(loss="quantile", quantile=Q, categorical_features=CATEGORICAL,
                                         random_state=0, **params)


def conformal_shift(y, pred):
    """One-sided split-conformal: move the bound down so ~10% of cases fall below it."""
    s = pred - y
    n = len(s)
    return -float(np.quantile(s, min(1.0, np.ceil((n + 1) * 0.9) / n), method="higher"))


METHODS = ("B0 fixed -20%", "B1 history by season", "B2 history by season+area",
           "M1 gradient boosting", "M2 gradient boosting + calibration")


def build(name, params, X, y, shift=0.0):
    if name.startswith("B0"):
        return lambda Z: np.full(len(Z), FIXED)
    if name.startswith("B1"):
        return Hist(False).fit(X, y).predict
    if name.startswith("B2"):
        return Hist(True).fit(X, y).predict
    m = gbm(params).fit(X, y)
    return m.predict if name.startswith("M1") else (lambda Z: m.predict(Z) + shift)


def select(rows):
    """Rolling-origin validation (plan §4)."""
    folds = []
    for Y in ROLL_YEARS:
        tr = [r for r in rows if r[2] < Y]
        va = [r for r in rows if r[2] == Y]
        assert tr and va and max(r[2] for r in tr) < Y  # no future in training
        folds.append((Y, *xy(tr), *xy(va)))
    years = np.array([Y for Y, *_, yva in folds for _ in yva])
    y_all = np.concatenate([f[4] for f in folds])
    scored = years >= SCORE_FROM
    preds = {"B0 fixed -20%": np.full(len(y_all), FIXED),
             "B1 history by season": np.concatenate([Hist(False).fit(a, b).predict(c) for _, a, b, c, _ in folds]),
             "B2 history by season+area": np.concatenate([Hist(True).fit(a, b).predict(c) for _, a, b, c, _ in folds])}
    best, best_loss = None, np.inf
    for params in GRID:
        p = np.concatenate([gbm(params).fit(a, b).predict(c) for _, a, b, c, _ in folds])
        loss = mean_pinball_loss(y_all[scored], p[scored], alpha=Q)
        if loss < best_loss:
            best, best_loss, preds["M1 gradient boosting"] = params, loss, p
    m1 = preds["M1 gradient boosting"]
    m2 = m1.copy()
    for Y in ROLL_YEARS:
        if Y >= SCORE_FROM:
            past, cur = years < Y, years == Y
            m2[cur] = m1[cur] + conformal_shift(y_all[past], m1[past])
    preds["M2 gradient boosting + calibration"] = m2
    return {k: score(y_all[scored], v[scored]) for k, v in preds.items()}, best, (y_all, m1)


def winner(scores):
    """Pre-registered rule (plan §5)."""
    ok = {k: v for k, v in scores.items() if 0.05 <= v["exceed"] <= 0.15}
    if ok:
        return min(ok, key=lambda k: ok[k]["pinball"])
    return min(scores, key=lambda k: abs(scores[k]["exceed"] - 0.10))


# --------------------------------------------------------------------------- test + checks
def test_stage(rows, params, oof):
    tr = [r for r in rows if r[2] < TEST_FROM]
    te = [r for r in rows if r[2] >= TEST_FROM]
    assert max(r[2] for r in tr) < min(r[2] for r in te)
    Xtr, ytr = xy(tr)
    Xte, yte = xy(te)
    shift = conformal_shift(*oof)
    preds = {k: build(k, params, Xtr, ytr, shift)(Xte) for k in METHODS}
    return {k: score(yte, p) for k, p in preds.items()}, preds, te


def by_slice(te, pred):
    y = np.array([r[1] for r in te])
    out = {}
    for s in SEASONS:
        m = np.array([r[4] == s for r in te])
        out[s] = (exceed(y[m], pred[m]), float(np.mean(pred[m])), int(m.sum()))
    for lo, hi in ((2016, 2019), (2020, 2022), (2023, 2025)):
        m = np.array([lo <= r[2] <= hi for r in te])
        out[f"{lo}-{hi}"] = (exceed(y[m], pred[m]), float(np.mean(pred[m])), int(m.sum()))
    return out


def district_check(te, pred, to_unit):
    """Extra check (no effect on the choice): the area bound against the 64 districts' own deviations."""
    bound = {(r[3], r[4], r[2]): p for r, p in zip(te, pred)}
    ys, bs = [], []
    for (d, c), series in load("crops_district.csv", "district").items():
        for y, (dev, _) in deviations(series).items():
            k = (to_unit[d], c, y)
            if y >= TEST_FROM and k in bound:
                ys.append(dev)
                bs.append(bound[k])
    ys, bs = np.array(ys), np.array(bs)
    return {"n": int(len(ys)), "shipped": exceed(ys, bs), "fixed": exceed(ys, np.full(len(ys), FIXED))}


# --------------------------------------------------------------------------- final table
def final_table(name, params, rows, series, unit_div, units, divs, oof, test_y, test_m1, next_year):
    X, y = xy(rows)
    shift = conformal_shift(np.concatenate([oof[0], test_y]), np.concatenate([oof[1], test_m1]))
    f = build(name, params, X, y, shift)
    out: dict = {s: {} for s in SEASONS}
    for (u, c), ys in sorted(series.items()):
        devs = deviations(ys)
        pts = [(t, ys[t]) for t in range(next_year - PAST, next_year) if t in ys]
        if len(pts) < MIN_PAST:
            continue
        t, v = np.array(pts, dtype=float).T
        b, a = np.polyfit(t, v, 1)
        x = features(c, u, unit_div[u], units, divs, devs, b / (a + b * next_year), next_year)
        out[c][u] = f"{float(np.clip(f(np.array([x], dtype=float))[0], *CLIP)):.3f}"
    for s in SEASONS:
        out[s]["national"] = f"{float(np.median([float(v) for v in out[s].values()])):.3f}"
    return out


# --------------------------------------------------------------------------- report
def pct(v):
    return f"{v * 100:.1f}%"


def write_report(info, val, test, choice, params, slices, dcheck, data_until):
    L = ["# Yield-risk model — training report", "",
         f"Generated by `ml/yield_risk/train.py` on {date.today().isoformat()} · scikit-learn {sklearn.__version__} · "
         f"numpy {np.__version__} · Python {sys.version.split()[0]}", "",
         "Data: Ifty, Ifaz & Shikder (2026), *A Multi-Decadal Subnational Crop-Climate Dataset for Machine "
         "Learning-Based Yield Prediction in Bangladesh*, Zenodo doi 10.5281/zenodo.24686153 v1.0 (CC BY 4.0), built "
         f"from Bangladesh Bureau of Statistics publications. {WHAT} yield per acre for the former "
         f"districts (BBS regions), harvest years 1983–{data_until}; areas under 1,000 acres skipped. Files pinned by "
         "sha256.", "",
         "Target: yield / normal − 1, where normal = straight-line trend of the previous 8 harvest years (≥ 6 "
         "present; past only). **Bound** = 10th percentile: the area's average yield in a bad year (about 1 in 10). "
         "Good bound: about **10%** of real cases fall below it, with the lowest pinball loss. "
         "This is an **area average**; a single farm can fall further.", "",
         "## Rows", "",
         f"Deviation rows: {info['rows']:,} (harvest years {info['first']}–{info['last']}); used to choose "
         f"(2005–2015): {val[METHODS[0]]['n']:,}; test (2016–2025): {test[METHODS[0]]['n']:,}.", "",
         "## Rolling validation (fold years 2005–2015, each fitted only on earlier years) — used to choose", "",
         "| method | pinball loss | below bound (target 10%) | mean bound | N |", "|---|---|---|---|---|"]
    for k, v in val.items():
        L.append(f"| {k} | {v['pinball']:.4f} | {pct(v['exceed'])} | {pct(v['mean_bound'])} | {v['n']:,} |")
    L += ["", f"**Chosen by the pre-registered rule (plan §5):** {choice}"
          + (f" (params {params})" if choice.startswith("M") else ""), "",
          "## Test (harvest years 2016–2025) — measured once, after choosing", "",
          "| method | pinball loss | below bound (target 10%) | mean bound | N |", "|---|---|---|---|---|"]
    for k, v in test.items():
        mark = " **← shipped**" if k == choice else ""
        L.append(f"| {k}{mark} | {v['pinball']:.4f} | {pct(v['exceed'])} | {pct(v['mean_bound'])} | {v['n']:,} |")
    L += ["", "Test by season / period (shipped method vs fixed −20%):", "",
          "| slice | shipped: below bound | shipped: mean bound | fixed −20%: below | N |", "|---|---|---|---|---|"]
    for k, (e, m, n) in slices["shipped"].items():
        L.append(f"| {k} | {pct(e)} | {pct(m)} | {pct(slices['fixed'][k][0])} | {n:,} |")
    L += ["", "## Extra check — the area bound against the 64 districts (no effect on the choice)", "",
          f"District rows 2016–2025: {dcheck['n']:,}. Below the shipped bound: **{pct(dcheck['shipped'])}**; "
          f"below fixed −20%: {pct(dcheck['fixed'])}. Smaller areas swing more than the former districts the model "
          "was trained on, so expect more cases below the bound there — and more still for a single farm.", "",
          "## Limits (say these out loud)", "",
          "- Area averages from official statistics, not one farm; a single farm can fall further.",
          "- Yearly data; no weather or flood forecast inside — a known flood keeps its own assumed −20% what-if.",
          f"- Former districts, not upazilas. {WHAT} only.",
          "- The test years were calmer than the 1980s–90s; the bound is cautious if bad years return.", ""]
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text("\n".join(L), encoding="utf-8")


# --------------------------------------------------------------------------- main
def main():
    to_unit, unit_div = geo()
    series = load("crops_former_district.csv", "former_district")
    assert set(u for u, _ in series) <= set(unit_div), "unknown former district"
    rows, units, divs = make_rows(series, unit_div)
    years = [r[2] for r in rows]
    data_until = max(y for s in series.values() for y in s)
    info = {"rows": len(rows), "first": min(years), "last": max(years)}
    print(info)

    val, params, oof = select(rows)
    choice = winner(val)
    test, preds, te = test_stage(rows, params, oof)
    slices = {"shipped": by_slice(te, preds[choice]), "fixed": by_slice(te, preds[METHODS[0]])}
    dcheck = district_check(te, preds[choice], to_unit)
    print("chosen:", choice, params)
    for k in METHODS:
        v, w = val[k], test[k]
        print(f"   {k:36} val pin {v['pinball']:.4f} exc {v['exceed']:.3f} | "
              f"test pin {w['pinball']:.4f} exc {w['exceed']:.3f} mean {w['mean_bound']:+.3f}")
    print("district check:", dcheck)

    write_report(info, val, test, choice, params, slices, dcheck, data_until)
    test_y = np.array([r[1] for r in te])
    table = {
        "schema": "bb-yield-risk-v1",
        "method": choice,
        "quantile": str(Q),
        "data_source": "Ifty, Ifaz & Shikder (2026) Bangladesh crop-climate dataset, Zenodo 10.5281/zenodo.24686153 "
                       "(CC BY 4.0), from BBS publications",
        "data_sha256": SHA["crops_former_district.csv"],
        "data_until": data_until,
        "trained_at": date.today().isoformat(),
        "selection": "rolling-origin validation 2005-2015 (plan §4)",
        "test_summary": {"below_bound": f"{test[choice]['exceed']:.3f}", "n": test[choice]["n"],
                         "district_check_below_bound": f"{dcheck['shipped']:.3f}", "district_check_n": dcheck["n"]},
        "seasons": SEASONS,
        "district_to_area": to_unit,
        "fall": final_table(choice, params, rows, series, unit_div, units, divs, oof, test_y,
                            preds["M1 gradient boosting"], data_until + 1),
    }
    OUT_TABLE.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", OUT_TABLE, "and", OUT_REPORT)


if __name__ == "__main__":
    main()
