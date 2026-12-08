"""News headline classifier (SUG-69): our own model, trained on weak LLM labels, tested on person-checked gold.

Plan written before training: docs/05_Development/NEWS_CLASSIFIER_MODEL_PLAN.md.
Data: data/headlines.csv (Google News headlines Jan 2024 - Oct 2026) + data/labels_{nvidia,minimax}.jsonl; a row is
used only when both vendors gave the same event type. Split by date: train <= 2026-06-30, validation Jul-Oct 2026;
test = the 40 person-checked headlines of backend/tests/ai/f7_headlines.json (29 Nov - 6 Dec 2026), run once.
Output: backend/app/data/news_model_v1.json (weights for the pure-Python runtime) + reports/REPORT.md.
Usage:  ..\\price_risk\\.venv\\Scripts\\python.exe -I train.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.naive_bayes import ComplementNB

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
GOLD = ROOT / "backend" / "tests" / "ai" / "f7_headlines.json"
OUT = ROOT / "backend" / "app" / "data" / "news_model_v1.json"
REPORT = HERE / "reports" / "REPORT.md"
EVENTS = ["flood_waterlogging", "market_fire", "hartal_road_blockade", "disease_outbreak", "price_shock",
          "policy_change", "factory_closure_layoffs", "market_eviction_relocation"]
CLASSES = EVENTS + ["none"]
TRAIN_END, VAL_END = "2026-06-30", "2026-10-31"
# Two full labellers (NVIDIA Nemotron, Qwen on Groq); Groq gpt-oss-120b ran out of its free daily quota after
# 1,240 headlines and is kept as an independent check on that subset (see label.py).
LABELLERS, CHECKERS = ("nvidia", "minimax"), ("qwen", "groq")  # checkers: partial runs, stopped by free daily quotas
WORD = r"[^\s\d.,:;!?'\"‘’“”()\[\]{}|/\\।–—-]+"  # split on space/punctuation/danda only: keeps Bangla vowel signs
CHAR_MAX, WORD_MAX = 20000, 5000
C_GRID, ALPHA_GRID, T_GRID = [1, 4, 16], [0.1, 0.3, 1.0], [0.0, 0.3, 0.4, 0.5, 0.6, 0.7]
# F7 report (tests/ai/reports/F7_report.md, same 40 person-checked headlines)
F7 = {"Keyword rules (app today, AI off)": (26, 15, 11, 4, 3), "LLM only (conf >= 0.6)": (31, 16, 15, 14, 8),
      "LLM + rules as shipped": (32, 15, 17, 14, 7)}


def prep(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def norm(title: str) -> str:
    return re.sub(r"[\W_]+", "", title.casefold())


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load():
    rows = {r["id"]: r for r in csv.DictReader((HERE / "data" / "headlines.csv").open(encoding="utf-8", newline=""))}
    lab = {}
    for v in LABELLERS + CHECKERS:
        lab[v] = {d["id"]: d["event_type"] for d in map(json.loads, (HERE / "data" / f"labels_{v}.jsonl")
                                                         .open(encoding="utf-8"))}
    a, b = (lab[v] for v in LABELLERS)
    both = [i for i in rows if i in a and i in b]
    agree = [i for i in both if a[i] == b[i]]
    data = [{**rows[i], "y": a[i]} for i in agree]
    stats = {"headlines": len(rows), "labelled_by_both": len(both), "agree": len(agree), "checks": {}}
    for v in CHECKERS:
        checked = [i for i in agree if i in lab[v]]
        ev = [i for i in checked if a[i] != "none"]
        stats["checks"][v] = (len(checked), sum(lab[v][i] == a[i] for i in checked),
                              len(ev), sum(lab[v][i] == a[i] for i in ev))
    return data, stats


def vectorizers():
    return (TfidfVectorizer(preprocessor=prep, analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True,
                            max_features=CHAR_MAX, dtype=np.float64),
            TfidfVectorizer(preprocessor=prep, analyzer="word", token_pattern=WORD, ngram_range=(1, 2), min_df=2,
                            sublinear_tf=True, max_features=WORD_MAX, dtype=np.float64))


class Model:
    """kind m1 = char LR, m2 = char+word LR, m3 = char+word Complement NB. proba = softmax(X W^T + b)."""

    def __init__(self, kind: str, param: float):
        self.kind, self.param = kind, param
        self.vecs = vectorizers()[: 1 if kind == "m1" else 2]

    def _x(self, texts, fit=False):
        return hstack([v.fit_transform(texts) if fit else v.transform(texts) for v in self.vecs]).tocsr()

    def fit(self, texts, y):
        x = self._x(texts, fit=True)
        self.clf = (ComplementNB(alpha=self.param) if self.kind == "m3" else
                    LogisticRegression(C=self.param, class_weight="balanced", max_iter=5000))
        self.clf.fit(x, y)
        return self

    def proba(self, texts) -> np.ndarray:
        """columns in CLASSES order (a class missing from training gets 0)."""
        p = self.clf.predict_proba(self._x(texts))
        out = np.zeros((len(texts), len(CLASSES)))
        for j, c in enumerate(self.clf.classes_):
            out[:, CLASSES.index(c)] = p[:, j]
        return out

    def weights(self):
        """(W, b) such that softmax(X W^T + b) == predict_proba, rows in clf.classes_ order."""
        if self.kind == "m3":  # ComplementNB: jll = X @ feature_log_prob_.T, normalised (no prior with >1 class)
            return self.clf.feature_log_prob_, np.zeros(len(self.clf.classes_))
        return self.clf.coef_, self.clf.intercept_


def predict(p: np.ndarray, t: float) -> list[str]:
    out = []
    for row in p:
        j = int(row.argmax())
        out.append("none" if CLASSES[j] == "none" or row[j] < t else CLASSES[j])
    return out


def macro_f1(y, pred) -> float:
    present = [c for c in EVENTS if c in y]
    return f1_score(y, pred, labels=present, average="macro", zero_division=0)


def test_table(gold, pred):
    ok = [g["gold"] == p for g, p in zip(gold, pred)]
    en = sum(o for o, g in zip(ok, gold) if g["lang"] == "en")
    bn = sum(o for o, g in zip(ok, gold) if g["lang"] == "bn")
    events = [(g, p) for g, p in zip(gold, pred) if g["gold"] != "none"]
    nones = [(g, p) for g, p in zip(gold, pred) if g["gold"] == "none"]
    found = sum(p == g["gold"] for g, p in events)
    false_alarm = sum(p != "none" for g, p in nones)
    wrong_type = sum(p not in ("none", g["gold"]) for g, p in events)
    return sum(ok), en, bn, found, len(events), false_alarm, len(nones), wrong_type


def main() -> None:
    data, stats = load()
    gold = json.loads(GOLD.read_text(encoding="utf-8"))["items"]
    gold_norm = {norm(g["title"]) for g in gold}
    train = [d for d in data if d["published"] <= TRAIN_END]
    val = [d for d in data if TRAIN_END < d["published"] <= VAL_END]
    assert not any(d["published"] > VAL_END for d in data), "nothing after Oct 2026 in training data"
    assert not any(norm(d["title"]) in gold_norm for d in data), "a test headline leaked into train/validation"
    xt, yt = [d["title"] for d in train], [d["y"] for d in train]
    xv, yv = [d["title"] for d in val], [d["y"] for d in val]

    # ---- choice on validation only
    results = []
    for kind, grid in (("m1", C_GRID), ("m2", C_GRID), ("m3", ALPHA_GRID)):
        for param in grid:
            p = Model(kind, param).fit(xt, yt).proba(xv)
            for t in T_GRID:
                results.append((macro_f1(yv, predict(p, t)), kind, param, t))
    best = max(results)
    best_per_kind = {k: max(r for r in results if r[1] == k) for k in ("m1", "m2", "m3")}
    _, kind, param, t = best
    print("validation best:", best)

    # ---- final fit on train + validation, then the single test run
    model = Model(kind, param).fit(xt + xv, yt + yv)
    pg = model.proba([g["title"] for g in gold])
    pred = predict(pg, t)
    tab = test_table(gold, pred)
    print("test:", tab)

    # ---- export for the pure-Python runtime (backend/app/services/news_model_service.py)
    w, b = model.weights()
    order = [list(model.clf.classes_).index(c) for c in CLASSES if c in model.clf.classes_]
    vec_out = []
    for v in model.vecs:
        vec_out.append({"analyzer": v.analyzer, "ngram_range": list(v.ngram_range),
                        "token_pattern": v.token_pattern if v.analyzer == "word" else None,
                        "vocabulary": {k: int(i) for k, i in v.vocabulary_.items()},
                        "idf": [round(float(x), 6) for x in v.idf_]})
    checks = [{"title": g["title"], "proba": [round(float(x), 6) for x in row]} for g, row in zip(gold[:6], pg[:6])]
    OUT.write_text(json.dumps({
        "schema": "bb-news-model-v1", "method": {"m1": "char tf-idf + logistic regression",
                                                 "m2": "char+word tf-idf + logistic regression",
                                                 "m3": "char+word tf-idf + complement naive bayes"}[kind],
        "param": param, "threshold": t, "data_until": VAL_END, "trained_rows": len(xt) + len(xv),
        "classes": [c for c in CLASSES if c in model.clf.classes_], "vectorizers": vec_out,
        "weights": [[round(float(x), 6) for x in w[i]] for i in order],
        "bias": [round(float(b[i]), 6) for i in order], "checks": checks,
        "test": {"n": len(gold), "correct": tab[0], "events_found": f"{tab[3]}/{tab[4]}",
                 "false_alarms": f"{tab[5]}/{tab[6]}"},
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- report
    def counts(rows):
        return Counter(r["y"] for r in rows)
    ct, cv = counts(train), counts(val)
    L = ["# News headline classifier — report (SUG-69)", "",
         f"Plan written before training: `docs/05_Development/NEWS_CLASSIFIER_MODEL_PLAN.md`.", "",
         "## Data", "",
         f"- Headlines: {stats['headlines']} distinct (Google News RSS, Jan 2024 – Oct 2026, ≤ 3 per query and month).",
         f"- Labelled by both LLMs: {stats['labelled_by_both']}; **same label from both: {stats['agree']} "
         f"({100 * stats['agree'] / max(1, stats['labelled_by_both']):.1f}%)** — only these are used. Labellers: "
         "NVIDIA `nemotron-3.5-lightning-30b-a3b` and `minimaxai/minimax-m3.1-flash` (both via NVIDIA NIM, "
         "different model families), prompt `news_v1.txt`.",
         *[f"- Check by `{name}` (partial run, stopped by its free daily quota): on {c[0]} of the used rows it gave the "
           f"same label {c[1]} times; on the {c[2]} event rows, {c[3]} times."
           for v, name in (("qwen", "Groq qwen/qwen3.8-27b"), ("groq", "Groq gpt-oss-120b"))
           for c in [stats["checks"][v]]],
         f"- Train (≤ {TRAIN_END}): {len(train)} · validation (Jul–Oct 2026): {len(val)} · "
         f"test: {len(gold)} person-checked (29 Nov – 6 Dec 2026).",
         "- sha256: " + ", ".join(f"{p} `{sha(HERE / 'data' / p)[:16]}…`" for p in
                                  ["headlines.csv"] + [f"labels_{v}.jsonl" for v in LABELLERS + CHECKERS]),
         "", "| class | train | validation |", "|---|---|---|"]
    L += [f"| {c} | {ct[c]} | {cv[c]} |" for c in CLASSES]
    L += ["", "## Choice on validation (macro-F1 over event classes present)", "",
          "| method | best setting | macro-F1 |", "|---|---|---|"]
    L += [f"| {k} | {'C' if k != 'm3' else 'alpha'}={r[2]}, threshold={r[3]} | {r[0]:.3f} |"
          for k, r in best_per_kind.items()]
    L += ["", f"Chosen: **{kind}**, {'C' if kind != 'm3' else 'alpha'}={param}, threshold={t}; refit on train + validation.",
          "", "## Test — 40 person-checked headlines, run once", "",
          "| method | correct | English | Bangla | events found | false alarms | wrong type |", "|---|---|---|---|---|---|---|"]
    L += [f"| {n} | {a}/40 | {e}/20 | {bb}/20 | {f}/15 | {fa}/25 | — |" for n, (a, e, bb, f, fa) in F7.items()]
    L += [f"| **Our model (no internet AI)** | **{tab[0]}/40** | {tab[1]}/20 | {tab[2]}/20 | {tab[3]}/{tab[4]} | "
          f"{tab[5]}/{tab[6]} | {tab[7]} |", "",
          "N = 40 is small: it measures behaviour, not accuracy in general. The model learned from LLM labels; "
          "the test labels are a person's.", "", "| id | gold | our model | p | headline |", "|---|---|---|---|---|"]
    for g, p, row in zip(gold, pred, pg):
        mark = "" if p == g["gold"] else " ✗"
        L.append(f"| {g['id']} | {g['gold']} | {p}{mark} | {row.max():.2f} | {g['title']} |")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", OUT.name, f"({OUT.stat().st_size // 1024} KB)", "and", REPORT.name)


if __name__ == "__main__":
    main()
