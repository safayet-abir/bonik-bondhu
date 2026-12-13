"""Own news transformer, test run (SUG-72; OWN_AI_PLAN §3 A4-A5, run ONCE after the person check of test B).
Test A (f7_headlines.json, 40) + test B (f7_headlines_dec.json, 49) through the production combination
news_feed.decide with four labellers: keyword rules only · rules + old n-gram model (SUG-69, shipped) · rules + new
transformer (labels from ml/own_ai/news/predict_tests.py) · rules + LLM (ai_service.classify_headlines, if AI is on).
Ship rules (written before training): rules+new correct > rules+old correct, false alarms <= old + 2; and if
rules+new >= rules+LLM, the own model goes first in the news job. Writes tests/ai/reports/NEWS_OWN_report.md.

    python tests/ai/run_news_own.py      (from backend/, PYTHONPATH=.)"""
from __future__ import annotations

import json
import sys
import time

from app import news_feed
from app.ai import news_model
from app.services import ai_service
from tests.ai.run_f7 import FETCHED, HERE, rules_of, score

PREDS = HERE.parents[2] / "ml" / "own_ai" / "news" / "out" / "test_preds.json"


def own_label(title: str, event: str, conf: float):
    """The new model's event + the shipped word lists for places and commodities (as news_model.label)."""
    base = news_model.label(title)  # places from the word lists; its own event is replaced
    comm = list(dict.fromkeys(n for n, rx in news_model._COMM_BN + news_model._COMM_EN if rx.search(title)))
    return base.model_copy(update={"event_type": event, "confidence": conf,
                                   "commodities": comm[:5] if event == "price_shock" else []})


MIX_W, MIX_T = 0.25, 0.3  # transformer share and threshold, best on validation (0.750 vs n-gram 0.722)


def mix(title: str, preds: dict) -> tuple[str, float]:
    """0.25 x transformer + 0.75 x shipped n-gram probabilities (classes matched by name); top event under
    MIX_T -> none, as train.predict."""
    t = news_model.table()
    pn = dict(zip(t["classes"], news_model.proba(title, t)))
    p = {cl: MIX_W * px + (1 - MIX_W) * pn.get(cl, 0.0) for cl, px in zip(preds["classes"], preds["proba"][title])}
    top = max(p, key=p.get)
    return (top if top == "none" or p[top] >= MIX_T else "none"), round(p[top], 4)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    test_c = sys.argv[1:] == ["C"]  # test C (9 Dec 2026): run once after the person check of f7_testc_review.csv
    files = (("C", "f7_headlines_c.json"),) if test_c else (("A", "f7_headlines.json"), ("B", "f7_headlines_dec.json"))
    items = [{**i, "test": t} for t, f in files for i in json.loads((HERE / f).read_text(encoding="utf-8"))["items"]]
    if test_c:
        assert "checked by a person" in json.loads((HERE / files[0][1]).read_text(encoding="utf-8"))["labelled_by"]
    preds = json.loads(PREDS.read_text(encoding="utf-8"))
    assert news_model.table() is not None, "old model file missing"
    llm = None
    if ai_service.news_ai_on():
        llm = []
        for k in range(0, len(items), 40):
            llm += ai_service.classify_headlines([{"title": i["title"], "outlet": i["outlet"], "date": FETCHED,
                                                   "lang": i["lang"]} for i in items[k:k + 40]]) or []
        llm = llm if len(llm) == len(items) else None  # a failed batch: no LLM column, said in the report
    rows = []
    MIN = news_feed.news_classify.MIN_CONFIDENCE
    for k, it in enumerate(items):
        c = {"rule": rules_of(it), "lang": it["lang"], "district": it["district"], "upazila": it["upazila"],
             "title": it["title"]}
        pick = lambda lb, mc=0.0: (news_feed.decide(c, lb, mc) or (("none",),))[0][0]  # noqa: E731
        old = news_model.label(it["title"])
        row = {**it, "rules": pick(None), "old": pick(old),
               "new": pick(own_label(it["title"], *preds["preds"][it["title"]]))}
        if test_c:  # settings fixed on validation before test C (ml/own_ai/news/reports/ENSEMBLE_VAL.md)
            row["mix"] = pick(own_label(it["title"], *mix(it["title"], preds)))
        if llm:
            row["llm"] = pick(llm[k], MIN)
            # own-first (news_feed.collect with fallback): the vendor only where our model is unsure
            row["hyb"] = pick(llm[k], MIN) if old.confidence < MIN else pick(old)
        rows.append(row)
    write(rows, preds["model"], llm is not None, test_c)


def write(rows: list[dict], model: str, has_llm: bool, test_c: bool = False) -> None:
    keys = [k for k in [("rules", "Keyword rules only (SUG-45)"), ("old", "Rules + old n-gram model (SUG-69, shipped)"),
                        ("new", f"**Rules + new transformer** (`{model}`)"),
                        ("mix", "Rules + 0.25 transformer / 0.75 n-gram mix"),
                        ("llm", "Rules + LLM (F7, vendors)"),
                        ("hyb", "Rules + n-gram, LLM only where n-gram confidence < 0.6 (own-first)")]
            if k[0] in rows[0]]
    sets = ([("C", rows)] if test_c else
            [("A+B", rows), ("A", [r for r in rows if r["test"] == "A"]), ("B", [r for r in rows if r["test"] == "B"])])
    L = ["# Own news transformer — test result (SUG-72)", "",
         f"Run {time.strftime('%Y-%m-%d %H:%M')}, once, after the person check. Production path `news_feed.decide`. "
         + (f"N = {len(rows)} (test C)" if test_c else f"N = {len(rows)} (test A 40 + test B {len(rows) - 40})")
         + "; small N measures behaviour, not general accuracy.", "",
         "| Method | set | correct | real events found | false alarms | wrong type |", "|---|---|---|---|---|---|"]
    for key, name in keys:
        for s, rs in sets:
            sc = score(rs, key)
            L.append(f"| {name} | {s} | {sc['acc']} | {sc['found']} | {sc['false']} | {sc['wrong']} |")
    ok = lambda k: sum(r[k] == r["gold"] for r in rows)  # noqa: E731
    fa = lambda k: sum(r[k] != "none" for r in rows if r["gold"] == "none")  # noqa: E731
    ship = ok("new") > ok("old") and fa("new") <= fa("old") + 2
    first = has_llm and ship and ok("new") >= ok("llm")
    L += ["", f"Ship rule 1 (new > old: {ok('new')} vs {ok('old')}; false alarms {fa('new')} ≤ {fa('old')} + 2): "
              f"**{'met — ship' if ship else 'not met — keep the old model'}**.",
          f"Ship rule 2 (new ≥ LLM: {ok('new')} vs {ok('llm') if has_llm else 'n/a'}): "
          f"**{'met — own model first in the news job' if first else 'not met — LLM first, own model as fallback'}**."]
    if "mix" in rows[0]:  # written before test C: the mix needs a separate server, so it must beat the n-gram
        mship = ok("mix") > ok("old") and fa("mix") <= fa("old") + 2
        L.append(f"Mix rule (mix > old: {ok('mix')} vs {ok('old')}; false alarms {fa('mix')} ≤ {fa('old')} + 2): "
                 f"**{'met — serve the mix' if mship else 'not met — keep the in-app n-gram'}**.")
    L += ["", "| id | test | gold | " + " | ".join(k for k, _ in keys) + " | headline |",
          "|---|---|---|" + "---|" * len(keys) + "---|"]
    mark = lambda v, g: v if v == g else f"**{v}** ✗"  # noqa: E731
    for r in rows:
        L.append(f"| {r['id']} | {r['test']} | {r['gold']} | " + " | ".join(mark(r[k], r["gold"]) for k, _ in keys)
                 + f" | {r['title']} |")
    out = HERE / "reports" / ("NEWS_OWN_C_report.md" if test_c else "NEWS_OWN_report.md")
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[4:L.index("| id | test | gold | " + " | ".join(k for k, _ in keys) + " | headline |")]),
          f"\nwritten {out}")


if __name__ == "__main__":
    main()
