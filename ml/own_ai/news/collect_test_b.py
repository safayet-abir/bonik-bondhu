"""Test B candidates for the news transformer (OWN_AI_PLAN §3 A2): Google News RSS, 1-28 Nov 2026 and 7 Dec 2026 on.
Training data ends Oct 2026; test A (f7_headlines.json) is 29 Nov - 6 Dec. Keeps headline, outlet, date, searched
place only (never article text); drops any title already in the training CSV or in test A.
Usage (backend venv has httpx):  ..\\..\\..\\backend\\.venv\\Scripts\\python.exe -I collect_test_b.py
Writes data/test_b_candidates.csv; Claude then picks and labels 40, a person checks them."""
from __future__ import annotations

import csv
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "news_classifier"))
import httpx  # noqa: E402
from collect import QUERIES, search  # noqa: E402  (same search as the training data)

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).parent / "data" / "test_b_candidates.csv"
TRAIN = ROOT / "ml" / "news_classifier" / "data" / "headlines.csv"
TEST_A = ROOT / "backend" / "tests" / "ai" / "f7_headlines.json"
WINDOWS = [(date(2026, 11, 1), date(2026, 11, 29)), (date(2026, 12, 7), date.today() + timedelta(days=1))]
# searched place -> (district, upazila), as the app's news job would store it
PLACES = {"Gazipur": ("Gazipur", None), "Savar": ("Dhaka", "Savar"), "Dhamrai": ("Dhaka", "Dhamrai"),
          "Kaliakair": ("Gazipur", "Kaliakair"), "Sylhet": ("Sylhet", None), "Rangpur": ("Rangpur", None),
          "Bogura": ("Bogura", None), "Cumilla": ("Cumilla", None),
          "গাজীপুর": ("Gazipur", None), "সাভার": ("Dhaka", "Savar"), "ধামরাই": ("Dhaka", "Dhamrai"),
          "কালিয়াকৈর": ("Gazipur", "Kaliakair"), "সিলেট": ("Sylhet", None), "রংপুর": ("Rangpur", None),
          "বগুড়া": ("Bogura", None), "কুমিল্লা": ("Cumilla", None)}


def norm(t: str) -> str:
    return " ".join(t.lower().split())


def main() -> None:
    with TRAIN.open(encoding="utf-8") as f:
        seen = {norm(r["title"]) for r in csv.DictReader(f)}
    seen |= {norm(i["title"]) for i in json.loads(TEST_A.read_text(encoding="utf-8"))["items"]}
    rows, kept = [], set()
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "BonikBondhu-research/1.0"}) as c:
        for start, end in WINDOWS:
            for lang, qs in QUERIES.items():
                for q in qs:
                    for r in search(c, q, lang, start, end):
                        k = norm(r["title"])
                        if k in seen or k in kept:
                            continue
                        kept.add(k)
                        district, upazila = PLACES.get(q, (None, None))
                        rows.append({**r, "district": district or "", "upazila": upazila or ""})
                    time.sleep(0.8)  # polite
            print(start, "done", len(rows), flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["title", "lang", "outlet", "host", "published", "query", "district", "upazila"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} candidates -> {OUT}")


if __name__ == "__main__":
    main()
