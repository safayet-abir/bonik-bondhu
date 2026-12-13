"""Test C for the news models (9 Dec 2026, after test A+B were spent): seeded draws from data/test_b_candidates.csv
(Google News RSS, 1-28 Nov + 7-8 Dec 2026; never in training, validation, test A or test B). Same method as test B,
larger N: (1) random 15 event-search + 15 place/price-search headlines per language (seed 2028) -> 60;
(2) top-up pool: 80 more event-search draws (seed 2029), from which real events are kept in draw order until test C
has 20 events. Claude labels BEFORE any model sees them; a person checks. Writes data/test_c_random.csv and
data/test_c_topup_pool.csv.  Usage (any Python 3.11+):  python -I draw_test_c.py"""
import csv
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
EVENT_Q = {"market fire Bangladesh", "flood Bangladesh", "waterlogging Bangladesh", "blockade Bangladesh highway",
           "hartal Bangladesh", "factory closed Bangladesh workers", "garment workers laid off", "anthrax Bangladesh",
           "market eviction Bangladesh", "duty traders Bangladesh", "বাজারে আগুন", "বন্যা", "জলাবদ্ধতা", "সড়ক অবরোধ",
           "হরতাল", "কারখানা বন্ধ", "শ্রমিক ছাঁটাই", "অ্যানথ্রাক্স", "উচ্ছেদ মার্কেট", "শুল্ক ব্যবসায়ী"}
norm = lambda t: " ".join(t.casefold().split())  # noqa: E731


def main() -> None:
    used = {norm(i["title"]) for f in ("f7_headlines.json", "f7_headlines_dec.json")
            for i in json.loads((ROOT / "backend" / "tests" / "ai" / f).read_text(encoding="utf-8"))["items"]}
    with (HERE / "data" / "test_b_candidates.csv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if norm(r["title"]) not in used]
    rng = random.Random(2028)
    picked = []
    for lang in ("en", "bn"):
        for is_event in (True, False):
            pool = [r for r in rows if r["lang"] == lang and (r["query"] in EVENT_Q) == is_event]
            picked += rng.sample(pool, 15)
    taken = {norm(r["title"]) for r in picked}
    rest = [r for r in rows if r["query"] in EVENT_Q and norm(r["title"]) not in taken]
    topup = random.Random(2029).sample(rest, 80)
    for name, items in (("test_c_random.csv", picked), ("test_c_topup_pool.csv", topup)):
        with (HERE / "data" / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(items[0]))
            w.writeheader()
            w.writerows(items)
    print(len(rows), "unused candidates ->", len(picked), "random +", len(topup), "top-up pool")


if __name__ == "__main__":
    main()
