"""Test E: how much of one real week the daily news job finds (our own model and the rules, no vendor, no network).
Not a pytest test.   PYTHONPATH=. python tests/ai/run_news_week.py   (from backend/)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from app import news_feed as f
from app.ai import news_model


def saved(item: dict) -> str:
    """The event the job would save, over every search that returned this headline (news_feed.collect's own steps)."""
    title, label = item["title"], news_model.label(item["title"])
    for district in item["places"]:
        rule = f.classify(title) if item["lang"] == "en" else f.classify_bn(title, district, None) if district else None
        if rule and district is None and rule[0] != "price_shock":
            rule = None
        got = f.decide({"title": title, "lang": item["lang"], "district": district, "upazila": None, "named": False,
                        "rule": rule}, label, 0.0)
        if got:
            return got[0][0]
    return "none"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    items = json.loads((Path(__file__).parent / "news_week_e.json").read_text(encoding="utf-8"))["items"]
    rows = [(i["gold"], saved(i)) for i in items if i["gold"] != ["debatable"]]
    events = [(g, s) for g, s in rows if g != ["none"]]
    print(f"headlines {len(rows)} | real events found {sum(s in g for g, s in events)}/{len(events)} | "
          f"false alarms {sum(g == ['none'] and s != 'none' for g, s in rows)}/{len(rows) - len(events)}")


if __name__ == "__main__":
    main()
