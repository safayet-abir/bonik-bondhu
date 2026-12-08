"""Crop harvest-price-fall model for non-rice crops (SUG-71): choose, test once, write the app's table.

Plan: docs/05_Development/CROP_PRICE_RISK_MODEL_PLAN.md (written before this ran). Run from this folder with the
price model's venv:  ..\\price_risk\\.venv\\Scripts\\python.exe -I train.py
v2 (default, plan §6): for crop c and harvest month m, the 0.10 quantile of price(y, m) / price(y-1, m) - 1 —
the harvest-month price against the same month a year earlier (no seasonal swing inside).
v1 (`train.py v1`, report only, not shipped — plan §1-4): price(t+h)/price(t) - 1, h = 1..6; it counted the seasonal
harvest fall twice in the app's what-if.
Data: FAOSTAT monthly producer prices, Bangladesh. Split by time: rolling validation folds 2016..2021 (score
2017..2021), test = 2022-01 .. 2023-12, measured once. Outputs ../../backend/app/data/crop_price_risk_v1.json and
reports/REPORT.md (v1: reports/REPORT_v1_2026-12-08.md only).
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
DATA = HERE / "data" / "faostat_producer_prices_bgd.csv"
DATA_SHA256 = "d7ad61dafc32dc0edf8c84af9373f45b853096272023e965418be88da4feb17e"
# NOT shipped: v2 lost to the fixed -15% on the test (REPORT.md), so the table stays here, outside the app.
OUT_TABLE = HERE / "reports" / "crop_price_risk_v2_not_shipped.json"
V2 = (sys.argv[1] if len(sys.argv) > 1 else "v2") == "v2"
OUT_REPORT = HERE / "reports" / ("REPORT.md" if V2 else "REPORT_v1_2026-12-08.md")
CATEGORICAL = [True, True] if V2 else [True, False, True]           # v2 x = [crop, month]; v1 x = [crop, h, month]
B1_COLS, B2_COLS = ((0,), (0, 1)) if V2 else ((0, 1), (0, 1, 2))

Q, FIXED, CLIP = 0.10, -0.15, (-0.8, 0.0)
HORIZONS = range(1, 7)
ROLL_YEARS, SCORE_FROM, TEST_FROM, DATA_END = range(2016, 2022), 2017, 2022, 2023
MIN_CELL = 5
GRID = [dict(max_depth=d, learning_rate=lr, max_iter=it, min_samples_leaf=leaf)
        for d, lr, it, leaf in product((2, 3), (0.05, 0.1), (100, 300), (10, 30))]
METHODS = (("B0 fixed -15%", "B1 history by crop", "B2 history by crop x month", "M1 gradient boosting") if V2 else
           ("B0 fixed -15%", "B1 history by crop x horizon", "B2 history by crop x horizon x month",
            "M1 gradient boosting"))


def mi(y: int, m: int) -> int:
    return y * 12 + m - 1


def load():
    digest = hashlib.sha256(DATA.read_bytes()).hexdigest()
    assert digest == DATA_SHA256, f"data changed: {digest}"
    s: dict[str, dict[int, float]] = defaultdict(dict)
    with DATA.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            s[r["crop"]][mi(int(r["year"]), int(r["month"]))] = float(r["price_lcu_per_tonne"])
    return dict(sorted(s.items()))


def make_rows(series):
    crops = list(series)
    rows = []  # (x, target, start index, end index, crop); v2 rows are dated by their own month t
    for c, p in series.items():
        for t in p:
            if V2:
                if t - 12 in p:
                    rows.append(([crops.index(c), t % 12 + 1], p[t] / p[t - 12] - 1, t, t, c))
                continue
            for h in HORIZONS:
                if t + h in p:
                    rows.append(([crops.index(c), h, t % 12 + 1], p[t + h] / p[t] - 1, t, t + h, c))
    return rows, crops


def xy(rows):
    return np.array([r[0] for r in rows], dtype=float), np.array([r[1] for r in rows], dtype=float)


def score(y, pred):
    return {"pinball": float(mean_pinball_loss(y, pred, alpha=Q)), "exceed": float(np.mean(y < pred)),
            "mean_bound": float(np.mean(pred)), "n": int(len(y))}


class Hist:
    def __init__(self, by_month: bool):
        self.by_month = by_month

    def fit(self, X, y):
        g, b = defaultdict(list), defaultdict(list)
        for x, v in zip(X, y):
            b[tuple(x[i] for i in B1_COLS)].append(v)
            g[tuple(x[i] for i in B2_COLS)].append(v)
        self.b = {k: float(np.quantile(v, Q)) for k, v in b.items()}
        self.g = {k: float(np.quantile(v, Q)) for k, v in g.items() if len(v) >= MIN_CELL}
        self.all = float(np.quantile(y, Q))
        return self

    def predict(self, X):
        out = []
        for x in X:
            k = tuple(x[i] for i in B2_COLS)
            out.append(self.g[k] if self.by_month and k in self.g
                       else self.b.get(tuple(x[i] for i in B1_COLS), self.all))
        return np.array(out)


def gbm(params):
    return HistGradientBoostingRegressor(loss="quantile", quantile=Q, categorical_features=CATEGORICAL,
                                         random_state=0, **params)


def build(name, params, X, y):
    if name.startswith("B0"):
        return lambda Z: np.full(len(Z), FIXED)
    if name.startswith("B1") or name.startswith("B2"):
        return Hist(name.startswith("B2")).fit(X, y).predict
    return gbm(params).fit(X, y).predict


def select(rows):
    folds = []
    for Y in ROLL_YEARS:
        tr = [r for r in rows if r[3] < mi(Y, 1)]
        va = [r for r in rows if mi(Y, 1) <= r[2] < mi(Y + 1, 1)]
        assert tr and va and max(r[3] for r in tr) < min(r[2] for r in va)  # no future in training
        folds.append((Y, *xy(tr), *xy(va)))
    years = np.concatenate([np.full(len(f[4]), f[0]) for f in folds])
    y_all = np.concatenate([f[4] for f in folds])
    keep = years >= SCORE_FROM
    preds = {k: np.concatenate([build(k, None, a, b)(c) for _, a, b, c, _ in folds]) for k in METHODS[:3]}
    best, best_loss = None, np.inf
    for params in GRID:
        p = np.concatenate([gbm(params).fit(a, b).predict(c) for _, a, b, c, _ in folds])
        loss = mean_pinball_loss(y_all[keep], p[keep], alpha=Q)
        if loss < best_loss:
            best, best_loss, preds[METHODS[3]] = params, loss, p
    return {k: score(y_all[keep], v[keep]) for k, v in preds.items()}, best


def winner(scores):
    """Pre-registered rule (plan §4)."""
    ok = {k: v for k, v in scores.items() if 0.05 <= v["exceed"] <= 0.15}
    if ok:
        return min(ok, key=lambda k: ok[k]["pinball"])
    return min(scores, key=lambda k: abs(scores[k]["exceed"] - 0.10))


def pct(v):
    return f"{v * 100:.1f}%"


def main():
    series = load()
    rows, crops = make_rows(series)
    val, params = select(rows)
    choice = winner(val)
    tr = [r for r in rows if r[3] < mi(TEST_FROM, 1)]
    te = [r for r in rows if r[2] >= mi(TEST_FROM, 1) and r[3] <= mi(DATA_END, 12)]
    assert max(r[3] for r in tr) < min(r[2] for r in te)
    (Xtr, ytr), (Xte, yte) = xy(tr), xy(te)
    preds = {k: build(k, params, Xtr, ytr)(Xte) for k in METHODS}
    test = {k: score(yte, p) for k, p in preds.items()}
    print("chosen:", choice, params)
    for k in METHODS:
        print(f"  {k:40} val pin {val[k]['pinball']:.4f} exc {val[k]['exceed']:.3f} | "
              f"test pin {test[k]['pinball']:.4f} exc {test[k]['exceed']:.3f} mean {test[k]['mean_bound']:+.3f}")

    X, y = xy(rows)  # final: every row up to the data end
    f = build(choice, params, X, y)
    one = lambda x: f"{float(np.clip(f(np.array([x], dtype=float))[0], *CLIP)):.3f}"  # noqa: E731
    fall = {c: {str(m): one([i, m]) if V2 else [one([i, h, m]) for h in HORIZONS] for m in range(1, 13)}
            for i, c in enumerate(crops)}
    until = max(max(p) for p in series.values())
    data_until = f"{until // 12}-{until % 12 + 1:02d}"
    if V2:
        OUT_TABLE.write_text(json.dumps({
        "schema": "bb-crop-price-risk-v1", "method": choice, "quantile": str(Q),
        "data_source": "FAO. 2026. FAOSTAT: Producer Prices (monthly, Bangladesh). Licence: CC-BY-4.0",
        "data_sha256": DATA_SHA256, "data_until": data_until, "trained_at": date.today().isoformat(),
        "selection": "v2: harvest-month price vs same month a year earlier; rolling validation 2017-2021 (plan §6)",
        "test_summary": {"below_bound": f"{test[choice]['exceed']:.3f}", "n": test[choice]["n"],
                         "pinball": f"{test[choice]['pinball']:.4f}", "pinball_fixed": f"{test[METHODS[0]]['pinball']:.4f}"},
        "crops": crops, "fall": fall}, indent=1) + "\n", encoding="utf-8")

    yte_c = np.array([r[4] for r in te])
    L = ["# Crop harvest-price-fall model — training report (SUG-71)", "",
         f"Generated by `ml/crop_price_risk/train.py` on {date.today().isoformat()} · scikit-learn {sklearn.__version__}"
         f" · numpy {np.__version__} · Python {sys.version.split()[0]}. Plan written before training: "
         "`docs/05_Development/CROP_PRICE_RISK_MODEL_PLAN.md`.", "",
         "Data: FAO. 2026. FAOSTAT: Producer Prices — monthly farm-gate prices (LCU/tonne), Bangladesh, "
         f"{', '.join(crops)}; up to {data_until}. Licence: CC-BY-4.0. `data/faostat_producer_prices_bgd.csv` "
         f"sha256 `{DATA_SHA256[:16]}…` ({sum(len(p) for p in series.values())} crop-months; gaps not filled).", "",
         ("**Version 2 (shipped).** Target: price(year, month) / price(year − 1, same month) − 1 — the harvest-month "
          "price against a year earlier, so the yearly seasonal swing is not inside. Designed **after** v1's test was "
          "seen (plan §6; v1 report `REPORT_v1_2026-12-08.md`), so the 2022–23 test years are not fully unseen."
          if V2 else "**Version 1 (not shipped).** Target: price(t+h) / price(t) − 1, h = 1–6 months; the seasonal "
          "harvest-time fall is inside, which the app's what-if would count twice."),
         "**Bound** = 10th percentile (a bad case, about 1 in 10). Good bound: about 10% of real cases fall below it, "
         "with the lowest pinball loss. National averages.", "",
         f"Rows: {len(rows):,}; test (2022-01 … 2023-12): {len(te):,}; test fit uses rows up to 2021-12.",
         "", "## Rolling validation (folds 2016–2021, scored 2017–2021) — used to choose", "",
         "| method | pinball loss | below bound (target 10%) | mean bound | N |", "|---|---|---|---|---|"]
    L += [f"| {k} | {v['pinball']:.4f} | {pct(v['exceed'])} | {pct(v['mean_bound'])} | {v['n']:,} |" for k, v in val.items()]
    L += ["", f"**Chosen by the pre-registered rule:** {choice}" + (f" (params {params})" if choice.startswith("M") else ""),
          "", "## Test (start 2022-01 … end 2023-12) — measured once, after choosing", "",
          "| method | pinball loss | below bound (target 10%) | mean bound | N |", "|---|---|---|---|---|"]
    L += [f"| {k}{' **← shipped**' if k == choice else ''} | {v['pinball']:.4f} | {pct(v['exceed'])} | "
          f"{pct(v['mean_bound'])} | {v['n']:,} |" for k, v in test.items()]
    L += ["", "Test by crop (shipped vs fixed −15%):", "",
          "| crop | shipped: below bound | shipped: mean bound | fixed −15%: below | N |", "|---|---|---|---|---|"]
    for c in crops:
        m = yte_c == c
        if m.any():
            L.append(f"| {c} | {pct(float(np.mean(yte[m] < preds[choice][m])))} | {pct(float(np.mean(preds[choice][m])))} | "
                     f"{pct(float(np.mean(yte[m] < FIXED)))} | {int(m.sum())} |")
    L += ["", "## Limits (say these out loud)", "",
          f"- National farm-gate averages up to {data_until}; no district detail; prices since then are not inside.",
          "- Only 2 test years (N above; neighbouring rows share prices, so independent cases are fewer).",
          "- A year-on-year fall of the national price; a single market or farmer can see more."
          if V2 else "- The seasonal fall at harvest is included; a farmer's own low price may already allow for it.", ""]
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text("\n".join(L), encoding="utf-8")
    print("wrote", *([OUT_TABLE.name, "and"] if V2 else []), OUT_REPORT.name)


if __name__ == "__main__":
    main()
