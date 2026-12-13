"""F7 measurement (SUG-65): 40 real headlines (20 en, 20 bn, tests/ai/f7_headlines.json) through
(1) the keyword rules alone (SUG-45), (2) the production AI classifier alone (ai_service.classify_headlines:
LLM_PROVIDER first, then groq → nvidia → gemini, strict JSON) and (3) the production combination news_feed.decide.
Writes tests/ai/reports/F7_report.md. Not a pytest test (needs network + key); no pass threshold.

    python tests/ai/run_f7.py      (from backend/, PYTHONPATH=.)

No database. Sends only headline, outlet, date and language (as production). Prints no keys."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from app import news_feed
from app.ai import news_classify
from app.services import ai_service, news_service

HERE = Path(__file__).parent
FETCHED = "2026-12-06"


def rules_of(it: dict):
    rule = news_feed.classify(it["title"]) if it["lang"] == "en" else None
    return None if rule and it["district"] is None and rule[0] != "price_shock" else rule  # as collect()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    items = json.loads((HERE / "f7_headlines.json").read_text(encoding="utf-8"))["items"]
    if not ai_service.news_ai_on():
        sys.exit("AI is off (LLM_PROVIDER=none or no key): nothing to measure")
    t0 = time.time()
    labels = ai_service.classify_headlines(
        [{"title": it["title"], "outlet": it["outlet"], "date": FETCHED, "lang": it["lang"]} for it in items])
    secs = time.time() - t0
    if labels is None:
        sys.exit("AI call failed (see log); production would fall back to the keyword rules")
    rows = []
    for it, lb in zip(items, labels):
        rule = rules_of(it)
        picked = news_feed.decide({"rule": rule, "lang": it["lang"], "district": it["district"],
                                   "upazila": it["upazila"], "title": it["title"]}, lb)
        ai = lb.event_type if lb and lb.confidence >= news_classify.MIN_CONFIDENCE else "none"
        row = {**it, "rules": rule[0] if rule else "none", "ai": ai,
               "ai_conf": lb.confidence if lb else None, "ai_places": (lb.upazilas + lb.districts) if lb else [],
               "ai_comm": lb.commodities if lb else [],
               "combined": picked[0][0] if picked else "none",
               "comb_comm": picked[0][2] if picked else [],
               "flagged": bool(picked and picked[1] == news_service.AI_CURATOR)}
        rows.append(row)
        print(f"{it['id']} gold={it['gold']:<24} rules={row['rules']:<24} ai={ai:<24} "
              f"combined={row['combined']:<24} {'AI-flag' if row['flagged'] else ''}")
    write_report(rows, secs)


def score(rows: list[dict], key: str) -> dict:
    n = len(rows)
    ok = sum(r[key] == r["gold"] for r in rows)
    pos = [r for r in rows if r["gold"] != "none"]
    neg = [r for r in rows if r["gold"] == "none"]
    return {"acc": f"{ok}/{n}", "found": f"{sum(r[key] == r['gold'] for r in pos)}/{len(pos)}",
            "false": f"{sum(r[key] != 'none' for r in neg)}/{len(neg)}",
            "wrong": sum(r[key] not in ("none", r["gold"]) and r["gold"] != "none" for r in pos)}


def write_report(rows: list[dict], secs: float) -> None:
    def table_row(name: str, key: str) -> str:
        a, e, b = score(rows, key), score([r for r in rows if r["lang"] == "en"], key), \
            score([r for r in rows if r["lang"] == "bn"], key)
        return (f"| {name} | {a['acc']} | {e['acc']} | {b['acc']} | {a['found']} | {a['false']} | {a['wrong']} |")

    price = [r for r in rows if r["gold"] == "price_shock" and r["combined"] == "price_shock"]
    comm_ok = sum(set(r["commodities"]) <= set(r["comb_comm"]) for r in price)  # soybean oil + edible oil is fine
    n = len(rows)
    lines = [
        "# F7 — News NLP, measured (SUG-65)", "",
        f"Run {time.strftime('%Y-%m-%d %H:%M')} · prompt `news_v1.txt` · production path "
        f"`ai_service.classify_headlines` (one batch of {n}, {secs:.1f} s) and `news_feed.decide`.", "",
        f"N = {n} real headlines (20 English, 20 Bangla) from Google News searches on {FETCHED}. "
        "Gold labels were written by Claude (AI) and **checked by a person on 2026-12-07** "
        "(`docs/06_Handoff/review/f7_gold_review.csv`: 36 agreed, 4 changed — e11, b17, b18, b20). Rows marked "
        "'debatable' could fairly be labelled otherwise. A small N measures behaviour, not accuracy in general.", "",
        "| Method | correct (all) | English | Bangla | real events found | false alarms | wrong type |",
        "|---|---|---|---|---|---|---|",
        table_row("Keyword rules only (SUG-45; English only)", "rules"),
        table_row("AI only (confidence ≥ 0.6)", "ai"),
        table_row("**Rules + AI as shipped (`decide`)**", "combined"), "",
        f"Combined rows marked \"AI-classified — not confirmed\": {sum(r['flagged'] for r in rows)}/{n}. "
        f"Price rows whose stored commodities include the gold one: {comm_ok}/{len(price)}.", "",
        "Where the rules and the AI disagree, the shipped rule keeps the rules' type and flags the row "
        "(never fewer signals than before F7); e13 is that case.", "",
        "A false alarm puts a headline in front of an owner as a risk signal; it still only proposes a "
        "what-if scenario that the owner must confirm, and never changes the result (DEC-30).", "",
        "| id | gold | rules | AI (conf, places, commodities) | shipped | headline | note |",
        "|---|---|---|---|---|---|---|",
    ]
    mark = lambda v, g: v if v == g else f"**{v}** ✗"
    for r in rows:
        ai = f"{mark(r['ai'], r['gold'])} ({r['ai_conf']}, {'/'.join(r['ai_places']) or '—'}, " \
             f"{'/'.join(r['ai_comm']) or '—'})"
        lines.append(f"| {r['id']} | {r['gold']} | {mark(r['rules'], r['gold'])} | {ai} | "
                     f"{mark(r['combined'], r['gold'])}{' 🏷' if r['flagged'] else ''} | {r['title']} | {r['note']} |")
    lines += ["", "🏷 = stored as `auto-news-ai` (shown \"AI-classified — not confirmed\")."]
    out = HERE / "reports" / "F7_report.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nwritten {out}")


if __name__ == "__main__":
    main()
