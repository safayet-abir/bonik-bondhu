"""Weak labels for the news classifier (SUG-69): the app's own prompt (news_v1) sent to two vendors separately.

1. sample: data/raw/headlines_raw.csv -> data/headlines.csv (one row per distinct headline, at most PER_CELL per
   query and month, seed 0; nothing that matches a person-checked test headline).
2. label:  every row of data/headlines.csv by Groq and by NVIDIA -> data/labels_<vendor>.jsonl (resumable).
Only event_type and confidence are kept. Keys come from backend/.env via the app's settings; never printed.
Usage:  ..\\..\\backend\\.venv\\Scripts\\python.exe -I label.py sample|label
"""
from __future__ import annotations

import csv
import dataclasses
import json
import random
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
BACKEND = HERE.parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
RAW, SAMPLE = HERE / "data" / "raw" / "headlines_raw.csv", HERE / "data" / "headlines.csv"
GOLD = BACKEND / "tests" / "ai" / "f7_headlines.json"
PER_CELL = 3
FIELDS = ["id", "title", "lang", "outlet", "host", "published", "query"]


def norm(title: str) -> str:
    return re.sub(r"[\W_]+", "", title.casefold())


def sample() -> None:
    gold = {norm(i["title"]) for i in json.loads(GOLD.read_text(encoding="utf-8"))["items"]}
    seen, cells = set(gold), {}
    with RAW.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["published"] >= "2026-11-01":
                continue
            cells.setdefault((r["query"], r["published"][:7]), []).append(r)
    rng, rows = random.Random(0), []
    for key in sorted(cells):
        pool = cells[key][:]
        rng.shuffle(pool)
        took = 0
        for r in pool:
            if took == PER_CELL or norm(r["title"]) in seen:
                continue
            seen.add(norm(r["title"]))
            rows.append(r)
            took += 1
    rows.sort(key=lambda r: (r["published"], r["title"]))
    with SAMPLE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        for n, r in enumerate(rows):
            w.writerow({**r, "id": f"h{n:05d}"})
    print(len(rows), "headlines ->", SAMPLE.name)


def lenient(news_classify, raw: dict, n: int) -> list:
    """Like news_classify.parse, but item by item: an invalid item (e.g. a made-up type "fire") gets no label
    instead of sinking the whole batch. Training data only — the app keeps the strict all-or-nothing parse."""
    items = raw.get("items") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        raise ValueError("schema")
    out: list = [None] * n
    for it in items:
        try:
            lb = news_classify.Label.model_validate(it)
        except ValueError:
            continue
        if lb.i < n and out[lb.i] is None:
            out[lb.i] = lb
    return out


def label() -> None:
    from app.ai import news_classify
    from app.ai.provider import AIUnavailable, json_object, providers

    rows = list(csv.DictReader(SAMPLE.open(encoding="utf-8", newline="")))
    vendors = {p.name: p for p in providers("news_classify") if p.name in ("groq", "nvidia")}
    assert set(vendors) == {"groq", "nvidia"}, "need GROQ_API_KEY and NVIDIA_API_KEY in backend/.env"
    # Groq's gpt-oss-120b free tier stops at 200,000 tokens a day (1,240 headlines on 8 Dec 2026), so the second
    # full labeller is Qwen on Groq (its own quota); the gpt-oss labels stay as a check on a subset.
    vendors["qwen"] = dataclasses.replace(vendors["groq"], name="qwen", model="qwen/qwen3.8-27b", timeout=90)
    # Qwen's daily quota also ran out (1,494 headlines, all from 2024), so the second full labeller became MiniMax
    # on the NVIDIA key (a different model family from Nemotron; Mistral Large/GLM timed out, Kimi broke the JSON);
    # qwen + gpt-oss labels stay as checks.
    vendors["minimax"] = dataclasses.replace(vendors["nvidia"], name="minimax", model="minimaxai/minimax-m3.1-flash",
                                             timeout=150, extra={})
    only = sys.argv[2:]  # e.g. `label groq` -> run the two vendors as two processes in parallel
    for name, p in vendors.items():
        if only and name not in only:
            continue
        out = HERE / "data" / f"labels_{name}.jsonl"
        done = {json.loads(line)["id"] for line in out.open(encoding="utf-8")} if out.exists() else set()
        todo = [r for r in rows if r["id"] not in done]
        print(name, "to label:", len(todo), flush=True)
        with out.open("a", encoding="utf-8") as f:
            size, max_out = (20, 3500) if name in ("qwen", "minimax") else (news_classify.MAX_HEADLINES, 6000)  # qwen: 8k tokens/min
            for b in range(0, len(todo), size):
                batch = todo[b:b + size]
                payload = json.dumps([{"i": n, "title": r["title"], "outlet": r["outlet"], "date": r["published"],
                                       "lang": r["lang"]} for n, r in enumerate(batch)], ensure_ascii=False)
                messages = [{"role": "system", "content": news_classify.PROMPT}, {"role": "user", "content": payload}]
                for attempt in range(20):
                    try:
                        labels = lenient(news_classify, json_object(p.chat(messages, max_tokens=max_out).text), len(batch))
                        break
                    except (AIUnavailable, ValueError) as exc:
                        print(f"  {name} batch {b}: {exc} (retry {attempt + 1})", flush=True)
                        time.sleep(30)  # per-minute token limit refills; a daily limit makes it give up, a rerun resumes
                else:
                    sys.exit(f"{name}: giving up at batch {b}; rerun later to resume")
                for r, lb in zip(batch, labels):
                    if lb is not None:
                        f.write(json.dumps({"id": r["id"], "event_type": lb.event_type,
                                            "confidence": lb.confidence}) + "\n")
                f.flush()
                print(f"  {name} {b + len(batch)}/{len(todo)}", flush=True)


if __name__ == "__main__":
    {"sample": sample, "label": label}[sys.argv[1]]()
