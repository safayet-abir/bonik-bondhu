"""Training data v2 for the own advisor LLM (OWN_AI_PLAN §10). Fictional profiles through the real app API (as v1,
make_data.py), one row per thing asked (app/ai/answers.py), compact tool view (app/ai/own_view.py), question wordings from
gen_questions.py. Every answer is made by code and must pass the app's grounding and forbidden-word checks.
DEMO profiles, E10, O30 and N40 questions are never used (asserted).
Usage (from backend/):  .venv\\Scripts\\python.exe -I ..\\ml\\own_ai\\llm\\make_data2.py
Writes data/chat2_{train,val}.jsonl + data/STATS2.md. Drops and rebuilds the bonik_bondhu_ml database only."""
from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_data as v1  # noqa: E402  (points the app at the ML database before any app import)
from sqlalchemy import select  # noqa: E402

from app.ai import own_view  # noqa: E402
from app.ai.grounding import grounded, has_forbidden  # noqa: E402
from app.ai.tools import Toolbox  # noqa: E402
from app.core.clock import today  # noqa: E402
from app.ai.answers import A  # noqa: E402

SEED, PROFILES, ROWS_PER_ASPECT, VAL_PER_ASPECT = 11, 340, 46, 6
TESTS = [v1.E10, v1.O30, v1.BACKEND / "tests" / "ai" / "n40_questions.json"]
PROMPT = (v1.BACKEND / "app" / "ai" / "prompts" / "advisor_own_v1.txt").read_text(encoding="utf-8")


def add_news(rng: random.Random) -> int:
    """Real labelled headlines placed in random districts, so every kind of news question has something to find."""
    from app.db import get_sessionmaker
    from app.models import NewsEvent
    rows = [r for r in json.loads((HERE / "data" / "news_labels.json").read_text(encoding="utf-8")) if r["y"] != "none"]
    by = defaultdict(list)
    for r in rows:
        by[r["y"]].append(r)
    n = 0
    with get_sessionmaker()() as db, db.begin():
        for kind, items in by.items():
            for r in rng.sample(items, min(34, len(items))):
                price = kind == "price_shock"
                d = today() - timedelta(days=rng.randrange(1, 26))
                db.add(NewsEvent(
                    headline=r["title"][:300], headline_lang="en" if r["title"].isascii() else "bn", source_name=r["outlet"][:80],
                    source_url="https://example.com/ml", published_date=d, event_type=kind,
                    districts=[] if price else [rng.choice(v1.PLACES)[0]], upazilas=[], source_count=1, is_demo=False,
                    sectors=rng.choice([["grocery"], ["grocery", "tea stall"], ["cloth"], ["fruit"], ["restaurant"]]) if price else [],
                    commodities=rng.choice([["rice"], ["onion"], ["potato"], ["urea"], ["diesel"]]) if price else [],
                    curated_by="ml-data", dedup_key=f"ml-{kind}-{n}"))
                n += 1
    return n


def message(content: str, role: str = "user") -> dict:
    return {"role": role, "content": content}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rng = random.Random(SEED)
    bank = json.loads((HERE / "data" / "questions_v2.json").read_text(encoding="utf-8"))
    assert set(bank) >= set(A), sorted(set(A) - set(bank))
    tested = {v1.norm(q["q"]) for f in TESTS for q in json.loads(f.read_text(encoding="utf-8"))["questions"]}
    v1.reset_db()
    n_news = add_news(rng)
    pids, stats = v1.build_profiles(PROFILES, rng)
    val_p = set(rng.sample(pids, len(pids) // 6))

    from app.db import get_sessionmaker
    from app.models import BusinessProfile
    pool, drop = defaultdict(list), Counter()
    with get_sessionmaker()() as db:
        for pid in pids:
            prof = db.scalar(select(BusinessProfile).where(BusinessProfile.id == pid))
            split = "val" if pid in val_p else "train"
            tb = Toolbox(db, prof, "en")
            cache: dict[str, str] = {}
            for key, a in A.items():
                if ("shop" if tb.shop else "farm") not in a["who"]:
                    continue
                outs = [cache.setdefault(json.dumps(t), own_view.run(tb, *t)) for t in a["tools"]]
                views = {t[0]: json.loads(o) for t, o in zip(a["tools"], outs)}
                if any(v.get("error") for v in views.values()):
                    continue
                for style in ("en", "bn", "bl"):
                    L = "bn" if style == "bn" else "en"
                    got = a["fn"](views, L)
                    if not got or not got[0]:
                        continue
                    if not grounded(got[0], [*outs, tb.today.isoformat()]) or (has_forbidden(got[0])):
                        drop[key] += 1
                        continue
                    pool[key, style, split].append({"pid": pid, "shop": tb.shop, "outs": outs, "answer": got[0], "real": bool(got[1]),
                                                    "names": tb.names()})
    examples = {"train": [], "val": []}
    count = Counter()
    for (key, style, split), items in sorted(pool.items()):
        # every 7th wording is validation-only; wordings in any test set are dropped
        qs = [q for k, q in enumerate(bank[key][style]) if (k % 7 == 6) == (split == "val") and v1.norm(q) not in tested]
        share = {"en": .3, "bn": .42, "bl": .28}[style]
        want = max(1, round((ROWS_PER_ASPECT if split == "train" else VAL_PER_ASPECT) * A[key]["w"] * share))
        real, empty = [i for i in items if i["real"]], [i for i in items if not i["real"]]
        rng.shuffle(real), rng.shuffle(empty)
        # mostly rows with a figure to say; "nothing recorded yet" answers are learnt from a quarter
        picked = (real[:round(want * .75)] + empty + real[round(want * .75):])[:want] if real else empty[:want]
        if not qs:
            continue
        rng.shuffle(qs)
        for n, it in enumerate(picked):
            L, q = "bn" if style == "bn" else "en", qs[n % len(qs)]
            system = PROMPT.format(activity="shop" if it["shop"] else "crop farm", language="Bangla" if L == "bn" else "English",
                                   today=today().isoformat())
            head = [message(system, "system"), message(q)]
            answer = message(it["answer"], "assistant")
            tools = [own_view.SPECS[t] for t in it["names"]]
            base = {"id": hashlib.sha256(f"{it['pid']}{key}{style}".encode()).hexdigest()[:12], "aspect": key,
                    "intent": key.split(":")[0], "lang": L, "style": style, "tools": tools}
            calls = A[key]["tools"]
            if not calls:
                examples[split].append({**base, "step": "tool", "messages": [*head, answer]})
            else:
                call = {"role": "assistant", "content": "", "tool_calls": [
                    {"type": "function", "function": {"name": t, "arguments": args}} for t, args in calls]}
                results = [{"role": "tool", "name": t[0], "content": o} for t, o in zip(calls, it["outs"])]
                examples[split] += [{**base, "step": "tool", "messages": [*head, call]},
                                    {**base, "step": "answer", "messages": [*head, call, *results, answer]}]
            count[split, key] += 1
    for split, rows in examples.items():  # some second turns: an earlier question and its answer come first
        done = [r for r in rows if r["messages"][-1]["content"]]
        for r in rows:
            if rng.random() < .12:
                prev = rng.choice(done)
                if prev["lang"] == r["lang"] and prev["messages"][0] == r["messages"][0]:
                    asked = next(m for m in prev["messages"] if m["role"] == "user")
                    r["messages"] = [r["messages"][0], asked, prev["messages"][-1], *r["messages"][1:]]
        assert not {v1.norm(m["content"]) for r in rows for m in r["messages"] if m["role"] == "user"} & tested
        rng.shuffle(rows)
        with (v1.OUT / f"chat2_{split}.jsonl").open("w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    L = ["# Own advisor LLM — training data v2", "",
         f"Built {today().isoformat()} (seed {SEED}): {len(pids)} fictional profiles ({len(val_p)} validation-only), {n_news} real "
         f"headlines placed at random, {len(A)} things to ask. Question wordings by gpt-oss-120b (Apache-2.0); every answer by "
         "code, checked for grounding and forbidden words.", "",
         f"Examples: train {len(examples['train'])} · validation {len(examples['val'])}.", "", "| asked | train | val | dropped |",
         "|---|---|---|---|"]
    L += [f"| {k} | {count['train', k]} | {count['val', k]} | {drop[k]} |" for k in A] + ["", f"API calls: {dict(stats)}"]
    (v1.OUT / "STATS2.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
