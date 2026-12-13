"""SUG-69 measurement through the production path, offline: the 40 person-checked F7 headlines through
(1) our own model alone (app/ai/news_model.py, the shipped JSON) and (2) rules + our model as shipped when the AI is
off or failed (news_feed.decide with the model's label, places from word lists). Writes
tests/ai/reports/F7_model_report.md. No network, no key, no database; no pass threshold.

    python tests/ai/run_f7_model.py      (from backend/, PYTHONPATH=.)"""
from __future__ import annotations

import json
import sys
import time

from app import news_feed
from app.ai import news_model
from app.services import news_service
from tests.ai.run_f7 import HERE, rules_of, score


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    items = json.loads((HERE / "f7_headlines.json").read_text(encoding="utf-8"))["items"]
    t = news_model.table()
    if t is None:
        sys.exit("no usable app/data/news_model_v1.json")
    rows = []
    for it in items:
        lb = news_model.label(it["title"])
        rule = rules_of(it)
        picked = news_feed.decide({"rule": rule, "lang": it["lang"], "district": it["district"],
                                   "upazila": it["upazila"], "title": it["title"]}, lb, 0.0)
        rows.append({**it, "rules": rule[0] if rule else "none", "model": lb.event_type, "conf": lb.confidence,
                     "places": lb.upazilas + lb.districts, "combined": picked[0][0] if picked else "none",
                     "flagged": bool(picked and picked[1] == news_service.AI_CURATOR)})

    def table_row(name: str, key: str) -> str:
        a, e, b = score(rows, key), score([r for r in rows if r["lang"] == "en"], key), \
            score([r for r in rows if r["lang"] == "bn"], key)
        return f"| {name} | {a['acc']} | {e['acc']} | {b['acc']} | {a['found']} | {a['false']} | {a['wrong']} |"

    mark = lambda v, g: v if v == g else f"**{v}** ✗"  # noqa: E731
    lines = [
        "# F7 headlines — our own model through the production path (SUG-69)", "",
        f"Run {time.strftime('%Y-%m-%d %H:%M')} · `app/data/news_model_v1.json` ({t['method']}, threshold "
        f"{t['threshold']}) · `news_feed.decide` as used when the LLM vendors are off or fail. Offline.", "",
        "Same 40 person-checked headlines as `F7_report.md`. A combined row also needs the searched place in a Bangla "
        "headline (word list) and a known commodity for national price news — so it can be below the model alone.", "",
        "| Method | correct (all) | English | Bangla | real events found | false alarms | wrong type |",
        "|---|---|---|---|---|---|---|",
        table_row("Keyword rules only (SUG-45)", "rules"),
        table_row("Our model alone", "model"),
        table_row("**Rules + our model as shipped (`decide`, AI off)**", "combined"), "",
        "For comparison (`F7_report.md`, LLM on): AI only 31/40, rules + AI 32/40.", "",
        "| id | gold | rules | our model (p, places) | shipped | headline |", "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['id']} | {r['gold']} | {mark(r['rules'], r['gold'])} | {mark(r['model'], r['gold'])} "
                     f"({r['conf']:.2f}, {'/'.join(r['places']) or '—'}) | {mark(r['combined'], r['gold'])}"
                     f"{' 🏷' if r['flagged'] else ''} | {r['title']} |")
    lines += ["", "🏷 = stored as `auto-news-ai`, summary says \"classified by our own trained model, not confirmed\"."]
    out = HERE / "reports" / "F7_model_report.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[8:11]), f"\nwritten {out}")


if __name__ == "__main__":
    main()
