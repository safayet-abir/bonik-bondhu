"""Collect headlines for the news classifier (SUG-69): Google News RSS, month by month, Jan 2024 - Oct 2026.

Keeps headline, outlet, publisher host, Dhaka date, query and language only (never article text).
Resumable: each finished (query, month) is listed in data/raw/headlines_raw.done, so a rerun skips it.
Usage (backend venv has httpx):  ..\\..\\backend\\.venv\\Scripts\\python.exe -I collect.py
"""
from __future__ import annotations

import csv
import time
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

OUT = Path(__file__).parent / "data" / "raw" / "headlines_raw.csv"
DONE = OUT.with_suffix(".done")
FEED = "https://news.google.com/rss/search"
DHAKA = ZoneInfo("Asia/Dhaka")
FIRST, LAST = (2024, 1), (2026, 10)  # nothing from Nov 2026 on: the person-checked test is 29 Nov - 6 Dec 2026
FIELDS = ["title", "outlet", "host", "published", "query", "lang"]

QUERIES = {
    "en": ["market fire Bangladesh", "flood Bangladesh", "waterlogging Bangladesh", "blockade Bangladesh highway",
           "hartal Bangladesh", "factory closed Bangladesh workers", "garment workers laid off", "anthrax Bangladesh",
           "price hike Bangladesh", "rice price Bangladesh", "onion price Bangladesh", "soybean oil price Bangladesh",
           "market eviction Bangladesh", "duty traders Bangladesh", "Gazipur", "Savar", "Dhamrai", "Kaliakair",
           "Sylhet", "Rangpur", "Bogura", "Cumilla"],
    "bn": ["বাজারে আগুন", "বন্যা", "জলাবদ্ধতা", "সড়ক অবরোধ", "হরতাল", "কারখানা বন্ধ", "শ্রমিক ছাঁটাই",
           "অ্যানথ্রাক্স", "দাম বাড়ল", "চালের দাম", "পেঁয়াজের দাম", "সয়াবিন তেলের দাম", "উচ্ছেদ মার্কেট",
           "শুল্ক ব্যবসায়ী", "গাজীপুর", "সাভার", "ধামরাই", "কালিয়াকৈর", "সিলেট", "রংপুর", "বগুড়া", "কুমিল্লা"],
}


def months():
    y, m = FIRST
    while (y, m) <= LAST:
        nxt = (y + (m == 12), m % 12 + 1)
        yield date(y, m, 1), date(*nxt, 1)
        y, m = nxt


def search(client: httpx.Client, q: str, lang: str, start: date, end: date) -> list[dict]:
    for attempt in range(4):
        r = client.get(FEED, params={"q": f"{q} after:{start} before:{end}", "hl": "en-BD" if lang == "en" else "bn",
                                     "gl": "BD", "ceid": f"BD:{lang}"})
        if r.status_code == 200:
            try:
                root = ET.fromstring(r.content)
                break
            except ET.ParseError:
                pass
        time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(f"search failed: {r.status_code}")
    out = []
    for item in root.iter("item"):
        title, outlet = item.findtext("title") or "", (item.findtext("source") or "").strip()
        src = item.find("source")
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone(DHAKA).date()
        except (TypeError, ValueError):
            continue
        if outlet and title.endswith(f" - {outlet}"):
            title = title[: -len(outlet) - 3]
        if title.strip() and start <= published < end:
            out.append({"title": title.strip(), "outlet": outlet, "published": published.isoformat(),
                        "host": httpx.URL(src.get("url", "")).host if src is not None else "", "query": q,
                        "lang": lang})
    return out


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = set(DONE.read_text(encoding="utf-8").splitlines()) if DONE.exists() else set()
    new = not OUT.exists()
    with OUT.open("a", encoding="utf-8", newline="") as f, DONE.open("a", encoding="utf-8") as marks, \
            httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "BonikBondhu-research/1.0"}) as c:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        for start, end in months():
            for lang, qs in QUERIES.items():
                for q in qs:
                    key = f"{q}\t{start.isoformat()[:7]}"
                    if key in done:
                        continue
                    w.writerows(search(c, q, lang, start, end))
                    f.flush()
                    marks.write(key + "\n")
                    marks.flush()
                    time.sleep(0.8)  # polite
            print(start.isoformat()[:7], "done", flush=True)


if __name__ == "__main__":
    main()
