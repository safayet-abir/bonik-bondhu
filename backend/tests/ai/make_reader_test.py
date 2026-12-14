"""Writes tests/ai/reader_questions{,_2}.json: a fresh test for the question reader (SUG-81), worded by MiniMax M3.1 Flash (NVIDIA NIM), a model
that wrote none of the training wordings. kind + time are what it was told to ask about. Run once, after the reader was frozen.
The second file (--second) has the rows the first one did not draw, for the final reader.
(from backend/, PYTHONPATH=.)  python tests/ai/make_reader_test.py"""
import json
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from app.ai.answers import A
from app.config import get_settings

OUT = Path(__file__).parent / "reader_questions.json"
ASK = """You are an ordinary {who} owner in Bangladesh, not a technical person. You want to know: {d}.
Write 3 questions you would type to your bookkeeping app: one in simple English ("en"), one in everyday spoken Bangla script ("bn"),
one in Banglish, Bangla typed in Latin letters ("bl"). Each must be clear on its own, ask ONLY this, keep the time period if one is given,
and sound like a real person, not a textbook. Reply with JSON only: {{"en": "...", "bn": "...", "bl": "..."}}"""


def one(key):
    a = A[key]
    who = "farm" if a["who"] == ("farm",) else "shop"
    body = {"model": "minimaxai/minimax-m3.1-flash", "temperature": 0.8, "max_tokens": 6000,
            "messages": [{"role": "user", "content": ASK.format(who=who, d=a["d"])}]}
    for n in range(4):
        try:
            r = httpx.post("https://integrate.api.nvidia.com/v1/chat/completions", json=body, timeout=200,
                           headers={"Authorization": f"Bearer {get_settings().NVIDIA_API_KEY}"})
            t = r.raise_for_status().json()["choices"][0]["message"]["content"]
            d = json.loads(re.search(r"\{.*\}", t, re.S)[0])
            print(key, flush=True)
            return [{"key": key, "who": who, "lang": st, "q": d[st].strip()} for st in ("en", "bn", "bl")]
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            print(key, type(exc).__name__, flush=True)
            time.sleep(10 * (n + 1))
    return []


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    out = OUT
    if "--second" in sys.argv:
        used = {q["key"] for q in json.loads(OUT.read_text(encoding="utf-8"))["questions"]}
        keys, out = sorted(set(A) - used), OUT.with_name("reader_questions_2.json")
    else:
        keys = random.Random(1214).sample(sorted(A), 34)  # half of the rows, drawn at random
    with ThreadPoolExecutor(4) as ex:
        rows = [r for rs in ex.map(one, keys) for r in rs]
    out.write_text(json.dumps({"about": __doc__.split("\n")[0], "questions": rows}, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    print(len(rows))
