"""Price-risk model: train / validate / test, then write the app's lookup table.

Plan: docs/05_Development/PRICE_RISK_MODEL_PLAN.md (SUG-67). Run from this folder:
    .venv\\Scripts\\python.exe train.py

Question learned: for commodity c in division d, starting month t, horizon h (1..6 months),
how far can the price move on the bad side 1 time in 10?
  rise bound = 0.90 quantile of price(t+h)/price(t) - 1   (shop input-price scenario)
  fall bound = 0.10 quantile of the same                   (farm harvest-price scenario, rice)
Split by time (never random): test t >= 2023-01, measured once. Method choice (v2, plan §8a): rolling-origin
validation, fold year Y = 2011..2022 fitted only on rows with t+h < Jan Y; scores pool 2012..2022.
Final test fit uses train+val (t+h <= 2022-12, straddling rows dropped).
Outputs: ../../backend/app/data/price_risk_v1.json and reports/REPORT.md.
"""
from __future__ import annotations

import csv
import hashlib
import json
import statistics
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
DATA_CSV = HERE / "data" / "wfp_food_prices_bgd.csv"
# sha256 of the file as stored in git (LF endings). The first model (7 Dec) was trained on the same rows with
# CRLF endings (2f0090107e98…); retraining on this file gives the identical table (checked 8 Dec).
DATA_SHA256 = "df294285457a7b62f148cccb10e137033c1462cd9cd77822aafeab9f157a1a22"
CPI_JSON = HERE / "data" / "wb_cpi_bgd.json"
OUT_TABLE = HERE.parent.parent / "backend" / "app" / "data" / "price_risk_v1.json"
OUT_REPORT = HERE / "reports" / "REPORT.md"

COMMODITIES = {  # WFP name -> our key (retail, BDT, per KG / L)
    "Rice (coarse)": "rice_coarse",
    "Wheat flour": "wheat_flour",
    "Lentils (masur)": "lentils_masur",
    "Oil (palm)": "oil_palm",
}
DIVISIONS = ["Barisal", "Chittagong", "Dhaka", "Khulna", "Mymensingh", "Rajshahi", "Rangpur", "Sylhet"]
HORIZONS = range(1, 7)
SIDES = {"rise": 0.90, "fall": 0.10}
FIXED = {"rise": 0.15, "fall": -0.15}          # today's app (SUG-09/12)
CATEGORICAL = [True, True, False, False, False, False, False, False, False, False]
# features: commodity, division, month, horizon, chg_1m, chg_3m, chg_6m, vol_12m, level_vs_12m, cpi_prev_year
GRID = [dict(max_depth=d, learning_rate=lr, max_iter=it, min_samples_leaf=leaf)
        for d, lr, it, leaf in product((3, 5), (0.05, 0.1), (200, 400), (20, 50))]
CLIP = {"rise": (0.0, 1.0), "fall": (-0.8, 0.0)}  # same sanity range the app enforces


def mi(ym_: str) -> int:
    """'YYYY-MM[-DD]' -> month index."""
    y, m = ym_.split("-")[:2]
    return int(y) * 12 + int(m) - 1


def ym(i: int) -> str:
    return f"{i // 12}-{i % 12 + 1:02d}"


TRAIN_END, VAL_START, VAL_END, TEST_START = mi("2020-12"), mi("2021-01"), mi("2022-12"), mi("2023-01")
ROLL_YEARS = range(2011, 2023)  # v2 rolling validation folds (plan §8a)
SCORE_FROM = 2012               # the 2011 fold only seeds M2's calibration


# --------------------------------------------------------------------------- 1-2. load + monthly series
def load_series() -> dict[tuple[str, str], dict[int, float]]:
    digest = hashlib.sha256(DATA_CSV.read_bytes()).hexdigest()
    assert digest == DATA_SHA256, f"CSV changed: {digest} (update DATA_SHA256 on purpose if new data)"
    cells: dict[tuple[str, str, int], list[float]] = defaultdict(list)
    with DATA_CSV.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        need = {"date", "admin1", "commodity", "pricetype", "currency", "price", "unit"}
        assert need <= set(reader.fieldnames or []), reader.fieldnames
        for r in reader:
            if r["date"].startswith("#") or r["pricetype"] != "Retail" or r["currency"] != "BDT":
                continue
            key = COMMODITIES.get(r["commodity"])
            if key is None or r["admin1"] not in DIVISIONS:
                continue
            assert r["unit"] in ("KG", "L"), r["unit"]
            price = float(r["price"])
            if price > 0:
                cells[(key, r["admin1"], mi(r["date"]))].append(price)
    series: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
    for (c, d, m), prices in cells.items():
        series[(c, d)][m] = statistics.median(prices)
    return series


def load_cpi() -> dict[int, float]:
    return {int(y): v for y, v in json.loads(CPI_JSON.read_text(encoding="utf-8"))["values"].items()}


# --------------------------------------------------------------------------- 3. examples
def state_features(s: dict[int, float], t: int) -> list[float]:
    """Features known at month t (only prices up to t)."""
    p = s[t]
    chg = [p / s[t - k] - 1 if (t - k) in s else np.nan for k in (1, 3, 6)]
    window = [s[m] for m in range(t - 11, t + 1) if m in s]
    steps = [s[m] / s[m - 1] - 1 for m in range(t - 10, t + 1) if m in s and (m - 1) in s]
    vol = float(np.std(steps)) if len(steps) >= 6 else np.nan
    level = p / float(np.mean(window)) - 1 if len(window) >= 6 else np.nan
    return [*chg, vol, level]


def make_rows(series, cpi):
    ckeys = list(COMMODITIES.values())
    rows = []  # (features, target, t, h, commodity, division)
    for (c, d), s in series.items():
        for t in sorted(s):
            st = state_features(s, t)
            cp = cpi.get(t // 12 - 1, np.nan)  # previous calendar year: never the same year
            for h in HORIZONS:
                if t + h not in s:
                    continue  # missing future price: drop, never fill
                x = [ckeys.index(c), DIVISIONS.index(d), t % 12 + 1, h, *st, cp]
                rows.append((x, s[t + h] / s[t] - 1, t, h, c, d))
    return rows


# --------------------------------------------------------------------------- 4. split
def split(rows):
    out = {"train": [], "val": [], "test": []}
    for r in rows:
        t, h = r[2], r[3]
        if t + h <= TRAIN_END:
            out["train"].append(r)
        elif t >= VAL_START and t + h <= VAL_END:
            out["val"].append(r)
        elif t >= TEST_START:
            out["test"].append(r)
        # else: the row straddles two periods -> dropped (embargo, no leakage)
    assert all(r[2] + r[3] <= TRAIN_END for r in out["train"])
    assert all(VAL_START <= r[2] and r[2] + r[3] <= VAL_END for r in out["val"])
    assert all(r[2] >= TEST_START for r in out["test"])
    return out


def xy(rows):
    return np.array([r[0] for r in rows], dtype=float), np.array([r[1] for r in rows], dtype=float)


# --------------------------------------------------------------------------- 5. methods
def exceed(side, y, pred):
    return float(np.mean(y > pred) if side == "rise" else np.mean(y < pred))


def score(side, y, pred):
    return {"pinball": float(mean_pinball_loss(y, pred, alpha=SIDES[side])), "exceed": exceed(side, y, pred),
            "mean_bound": float(np.mean(pred)), "n": int(len(y))}


class Hist:
    """B1 (by commodity x horizon) or B2 (by commodity x start-month x horizon) empirical quantile."""

    def __init__(self, q, by_month):
        self.q, self.by_month = q, by_month

    def _key(self, x):
        return (int(x[0]), int(x[2]) if self.by_month else 0, int(x[3]))

    def fit(self, X, y):
        groups, coarse, by_h = defaultdict(list), defaultdict(list), defaultdict(list)
        for x, v in zip(X, y):
            groups[self._key(x)].append(v)
            coarse[(int(x[0]), int(x[3]))].append(v)
            by_h[int(x[3])].append(v)
        self.table = {k: float(np.quantile(v, self.q)) for k, v in groups.items() if len(v) >= 10}
        self.coarse = {k: float(np.quantile(v, self.q)) for k, v in coarse.items()}
        self.by_h = {k: float(np.quantile(v, self.q)) for k, v in by_h.items()}  # commodity unseen in early folds
        return self

    def predict(self, X):
        return np.array([self.table.get(self._key(x), self.coarse.get((int(x[0]), int(x[3])), self.by_h[int(x[3])]))
                         for x in X])


def gbm(q, params):
    return HistGradientBoostingRegressor(loss="quantile", quantile=q, categorical_features=CATEGORICAL,
                                         random_state=0, **params)


def conformal_shift(side, y, pred):
    """One-sided split-conformal correction so that ~10% of cases exceed the bound."""
    s = (y - pred) if side == "rise" else (pred - y)
    n = len(s)
    level = min(1.0, np.ceil((n + 1) * 0.9) / n)
    c = float(np.quantile(s, level, method="higher"))
    return c if side == "rise" else -c


def select(side, rows):
    """v2 rolling-origin validation (plan §8a). Fold year Y: fit on rows with t+h < Jan Y, predict rows
    with t in Y (and t+h <= VAL_END). Scores pool folds SCORE_FROM..2022.
    Returns (scores, best_gbm_params, (y_oof, pred_oof) of M1 over all folds for M2's calibration)."""
    q = SIDES[side]
    pool = [r for r in rows if r[2] + r[3] <= VAL_END]
    folds = []
    for Y in ROLL_YEARS:
        tr = [r for r in pool if r[2] + r[3] < Y * 12]
        va = [r for r in pool if Y * 12 <= r[2] < Y * 12 + 12]
        assert tr and va and max(r[2] + r[3] for r in tr) < min(r[2] for r in va)  # no future in training
        folds.append((Y, *xy(tr), *xy(va)))
    years = np.array([Y for Y, *_, yva in folds for _ in yva])
    y_all = np.concatenate([f[4] for f in folds])
    scored = years >= SCORE_FROM
    preds = {"B0 fixed 15%": np.full(len(y_all), FIXED[side]),
             "B1 history by commodity": np.concatenate([Hist(q, False).fit(a, b).predict(c) for _, a, b, c, _ in folds]),
             "B2 history by commodity+month":
                 np.concatenate([Hist(q, True).fit(a, b).predict(c) for _, a, b, c, _ in folds])}
    best, best_loss = None, np.inf
    for params in GRID:
        p = np.concatenate([gbm(q, params).fit(a, b).predict(c) for _, a, b, c, _ in folds])
        loss = mean_pinball_loss(y_all[scored], p[scored], alpha=q)
        if loss < best_loss:
            best, best_loss, preds["M1 gradient boosting"] = params, loss, p
    m1 = preds["M1 gradient boosting"]
    m2 = m1.copy()
    for Y in ROLL_YEARS:  # shift for year Y learned only from earlier folds' errors
        if Y >= SCORE_FROM:
            past, cur = years < Y, years == Y
            m2[cur] = m1[cur] + conformal_shift(side, y_all[past], m1[past])
    preds["M2 gradient boosting + calibration"] = m2
    scores = {k: score(side, y_all[scored], v[scored]) for k, v in preds.items()}
    return scores, best, (y_all, m1)


def winner(scores):
    """Pre-registered rule (plan §8): exceedance 5-15% -> lowest pinball; else closest to 10%."""
    ok = {k: v for k, v in scores.items() if 0.05 <= v["exceed"] <= 0.15}
    if ok:
        return min(ok, key=lambda k: ok[k]["pinball"])
    return min(scores, key=lambda k: abs(scores[k]["exceed"] - 0.10))


def build(name, side, params, X_fit, y_fit, shift=0.0):
    """Return a predict(X) function for the named method fitted on X_fit (M2 = M1 + given shift)."""
    q = SIDES[side]
    if name.startswith("B0"):
        return lambda X: np.full(len(X), FIXED[side])
    if name.startswith("B1"):
        return Hist(q, False).fit(X_fit, y_fit).predict
    if name.startswith("B2"):
        return Hist(q, True).fit(X_fit, y_fit).predict
    model = gbm(q, params).fit(X_fit, y_fit)
    return model.predict if name.startswith("M1") else (lambda X: model.predict(X) + shift)


METHODS = ("B0 fixed 15%", "B1 history by commodity", "B2 history by commodity+month",
           "M1 gradient boosting", "M2 gradient boosting + calibration")


# --------------------------------------------------------------------------- 6. test
def test_stage(side, parts, params, oof):
    """Every method: fit on train+val (M2 shift from all rolling folds' errors), score once on test."""
    Xtr, ytr = xy(parts["train"])
    Xva, yva = xy(parts["val"])
    Xte, yte = xy(parts["test"])
    Xtv, ytv = np.vstack([Xtr, Xva]), np.concatenate([ytr, yva])
    shift = conformal_shift(side, *oof)
    out, preds = {}, {}
    for name in METHODS:
        f = build(name, side, params, Xtv, ytv, shift)
        preds[name] = f(Xte)
        out[name] = score(side, yte, preds[name])
    return out, preds


def breakdown(side, rows, pred):
    """Test exceedance per commodity and per horizon for one method."""
    y = np.array([r[1] for r in rows])
    res = {}
    for c in COMMODITIES.values():
        m = np.array([r[4] == c for r in rows])
        res[c] = (exceed(side, y[m], pred[m]), int(m.sum())) if m.any() else (None, 0)
    for h in (1, 3, 6):
        m = np.array([r[3] == h for r in rows])
        res[f"h={h}"] = (exceed(side, y[m], pred[m]), int(m.sum()))
    return res


# --------------------------------------------------------------------------- 7-8. final fit + table
def final_table(side, name, params, parts, series, cpi, oof, test_pred_m1):
    """Refit on all data and predict from the latest observed state of every series."""
    Xtr, ytr = xy(parts["train"])
    Xva, yva = xy(parts["val"])
    Xte, yte = xy(parts["test"])
    Xall, yall = np.vstack([Xtr, Xva, Xte]), np.concatenate([ytr, yva, yte])
    # M2 shift: every out-of-sample error we have (rolling folds + test, which is already reported)
    shift = conformal_shift(side, np.concatenate([oof[0], yte]), np.concatenate([oof[1], test_pred_m1]))
    f = build(name, side, params, Xall, yall, shift)
    ckeys = list(COMMODITIES.values())
    lo, hi = CLIP[side]
    table: dict = {}
    for (c, d), s in sorted(series.items()):
        t0 = max(s)
        st = state_features(s, t0)
        cp = cpi.get(t0 // 12 - 1, np.nan)  # same rule as training: year before the state month
        X = np.array([[ckeys.index(c), DIVISIONS.index(d), month, h, *st, cp]
                      for month in range(1, 13) for h in HORIZONS], dtype=float)
        p = np.clip(f(X), lo, hi).reshape(12, len(HORIZONS))
        table.setdefault(c, {})[d] = {str(m + 1): [f"{v:.3f}" for v in p[m]] for m in range(12)}
    for c, by_div in table.items():  # national = median over divisions
        stack = np.array([[[float(v) for v in by_div[d][str(m)]] for m in range(1, 13)] for d in by_div])
        med = np.median(stack, axis=0)
        by_div["national"] = {str(m + 1): [f"{v:.3f}" for v in med[m]] for m in range(12)}
    return table


# --------------------------------------------------------------------------- report
def pct(v):
    return "—" if v is None else f"{v * 100:.1f}%"


def write_report(info, val, test, choice, params, bdowns, data_until):
    L = ["# Price-risk model — training report", "",
         f"Generated by `ml/price_risk/train.py` on {date.today().isoformat()} · scikit-learn {sklearn.__version__} · "
         f"numpy {np.__version__} · Python {sys.version.split()[0]}", "",
         "Data: WFP *Bangladesh – Food Prices* via HDX (CC BY-IGO), retail, 4 commodities × 8 divisions, "
         f"monthly median across markets. CSV sha256 `{DATA_SHA256}`. Data until **{data_until}**. "
         "Inflation: World Bank FP.CPI.TOTL.ZG (CC BY 4.0), previous year only.", "",
         "Target: price(t+h)/price(t) − 1, h = 1..6 months. **Rise bound** = 90th percentile (shop input-price "
         "scenario), **fall bound** = 10th percentile (farm harvest-price scenario). Good bound: about **10%** of "
         "real cases go beyond it, with the lowest pinball loss.", "",
         "## Version note (honest)", "",
         "This is **v2**. v1 chose on 2021–2022 only (a shock period); its pick for the rise bound (M2) lost to "
         "fixed 15% on test. v2 changes only how the method is chosen — rolling validation over 2012–2022 "
         "(plan §8a) — and **was designed after v1's test result was seen**. v1's report is kept unchanged in "
         "`REPORT_v1_2026-12-07.md`. Data, features, methods, grid, test split and the selection rule are the same.",
         "",
         "## Rows per split", "", "| split | rule | rows | of which h = 3 |", "|---|---|---|---|"]
    for k, rule in (("train", "t+h ≤ 2020-12"), ("val", "2021-01 ≤ t, t+h ≤ 2022-12"), ("test", "t ≥ 2023-01")):
        L.append(f"| {k} | {rule} | {info[k]['rows']:,} | {info[k]['h3']:,} |")
    L += ["", f"Rows that straddle two periods are dropped ({info['dropped']:,}). Neighbouring rows share prices "
          "(overlapping horizons), so the number of independent observations is smaller than the row count.", ""]
    for side in SIDES:
        L += [f"## {side.capitalize()} bound (q = {SIDES[side]})", "",
              "### Rolling validation (fold years 2012–2022, each fitted only on earlier years) — used to choose", "",
              "| method | pinball loss | exceedance (target 10%) | mean bound | N |", "|---|---|---|---|---|"]
        for k, v in val[side].items():
            L.append(f"| {k} | {v['pinball']:.4f} | {pct(v['exceed'])} | {pct(v['mean_bound'])} | {v['n']:,} |")
        L += ["", f"**Chosen by the pre-registered rule:** {choice[side]}"
              + (f" (params {params[side]})" if choice[side].startswith("M") else ""), "",
              "### Test (2023–2026) — measured after choosing (v1's test result was seen earlier; see version note)", "",
              "| method | pinball loss | exceedance (target 10%) | mean bound | N |", "|---|---|---|---|---|"]
        for k, v in test[side].items():
            mark = " **← shipped**" if k == choice[side] else ""
            L.append(f"| {k}{mark} | {v['pinball']:.4f} | {pct(v['exceed'])} | {pct(v['mean_bound'])} | {v['n']:,} |")
        L += ["", "Test exceedance by commodity / horizon (shipped method vs fixed 15%):", "",
              "| slice | shipped | fixed 15% | N |", "|---|---|---|---|"]
        for k, (e, n) in bdowns[side]["shipped"].items():
            L.append(f"| {k} | {pct(e)} | {pct(bdowns[side]['fixed'][k][0])} | {n:,} |")
        L.append("")
    L += ["## Limits (say these out loud)", "",
          "- Bounds, not price forecasts. Monthly data, not live prices. Division level, not upazila.",
          "- Before 2020 each division has one market; Mymensingh and Rangpur start in 2020.",
          "- Retail coarse rice stands in for the farm-gate paddy price.",
          "- The test period (2023–2026) was calmer than 2007–2011; a bound tuned on the past can be cautious.",
          "- The app table uses the latest observed month per series; the app refuses it as stale 6 months after "
          "`data_until`.", ""]
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text("\n".join(L), encoding="utf-8")


# --------------------------------------------------------------------------- main
def main():
    series = load_series()
    cpi = load_cpi()
    rows = make_rows(series, cpi)
    parts = split(rows)
    info = {k: {"rows": len(v), "h3": sum(r[3] == 3 for r in v)} for k, v in parts.items()}
    info["dropped"] = len(rows) - sum(len(v) for v in parts.values())
    print(info)
    data_until = ym(max(max(s) for s in series.values()))
    data_from = ym(min(min(s) for s in series.values()))

    val, test, choice, params, bdowns, oof, m1_test = {}, {}, {}, {}, {}, {}, {}
    for side in SIDES:
        val[side], params[side], oof[side] = select(side, rows)
        choice[side] = winner(val[side])
        test[side], preds = test_stage(side, parts, params[side], oof[side])
        m1_test[side] = preds["M1 gradient boosting"]
        bdowns[side] = {"shipped": breakdown(side, parts["test"], preds[choice[side]]),
                        "fixed": breakdown(side, parts["test"], preds["B0 fixed 15%"])}
        print(side, "chosen:", choice[side], params[side])
        for k in METHODS:
            v, w = val[side][k], test[side][k]
            print(f"   {k:36} val pin {v['pinball']:.4f} exc {v['exceed']:.3f} | "
                  f"test pin {w['pinball']:.4f} exc {w['exceed']:.3f} mean {w['mean_bound']:+.3f}")

    write_report(info, val, test, choice, params, bdowns, data_until)
    table = {
        "schema": "bb-price-risk-v1",
        "method": {s: choice[s] for s in SIDES},
        "quantile": {s: str(q) for s, q in SIDES.items()},
        "data_source": "WFP Bangladesh Food Prices via HDX (CC BY-IGO); World Bank CPI (CC BY 4.0)",
        "data_sha256": DATA_SHA256,
        "data_from": data_from,
        "data_until": data_until,
        "trained_at": date.today().isoformat(),
        "test_summary": {s: {"exceedance": f"{test[s][choice[s]]['exceed']:.3f}", "n": test[s][choice[s]]["n"]}
                         for s in SIDES},
        "horizons": list(HORIZONS),
        "commodities": list(COMMODITIES.values()),
        "divisions": DIVISIONS,
        "selection": "v2 rolling-origin validation 2012-2022 (plan §8a)",
        **{s: final_table(s, choice[s], params[s], parts, series, cpi, oof[s], m1_test[s]) for s in SIDES},
    }
    OUT_TABLE.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", OUT_TABLE, "and", OUT_REPORT)


if __name__ == "__main__":
    main()
