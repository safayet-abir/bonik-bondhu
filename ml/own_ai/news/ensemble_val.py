"""Can mixing the own transformer and the shipped n-gram model beat the n-gram alone? Validation ONLY (Jul-Oct 2026);
test A+B are spent, test C is run once later. Both models trained on train (<= 2026-06-30) only, with their chosen
settings (TRAIN.md: xlm-roberta-base lr 5e-5, 4 epochs; REPORT.md: m1 C=4). p = w*transformer + (1-w)*n-gram,
w and threshold picked on validation macro-F1. Writes reports/ENSEMBLE_VAL.md.
Usage (from ml/own_ai/news):  ..\\.venv\\Scripts\\python.exe -I ensemble_val.py"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from train_news import CANDIDATES, T_GRID, fit, load, macro_f1, predict, proba  # noqa: E402
from train import TRAIN_END, VAL_END, Model  # noqa: E402  (ml/news_classifier, put on the path by train_news)

W_GRID = [0.0, 0.25, 0.5, 0.75, 1.0]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    data, _ = load()
    train = [d for d in data if d["published"] <= TRAIN_END]
    val = [d for d in data if TRAIN_END < d["published"] <= VAL_END]
    xt, yt = [d["title"] for d in train], [d["y"] for d in train]
    xv, yv = [d["title"] for d in val], [d["y"] for d in val]
    pn = Model("m1", 4).fit(xt, yt).proba(xv)
    model, tok, _ = fit(CANDIDATES["T2"], 5e-5, xt, yt, 4)
    px = proba(model, tok, xv)
    grid = sorted(((macro_f1(yv, predict(w * px + (1 - w) * pn, t)), w, t) for w in W_GRID for t in T_GRID), reverse=True)
    best = {w: max(g for g in grid if g[1] == w) for w in W_GRID}
    L = ["# Transformer + n-gram mix — validation only", "",
         f"Train ≤ {TRAIN_END}: {len(xt)}; validation Jul–Oct 2026: {len(xv)}. w = transformer share.", "",
         "| w | best threshold | validation macro-F1 |", "|---|---|---|"]
    L += [f"| {w} | {best[w][2]} | {best[w][0]:.3f} |" for w in W_GRID]
    L += ["", f"Best: w={grid[0][1]}, threshold {grid[0][2]}, macro-F1 {grid[0][0]:.3f} "
              f"(n-gram alone {best[0.0][0]:.3f}, transformer alone {best[1.0][0]:.3f})."]
    (HERE / "reports" / "ENSEMBLE_VAL.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
