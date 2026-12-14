"""Question wordings for the v2 training data (OWN_AI_PLAN §10), written by gpt-oss-120b (Apache-2.0, on Groq)
-> data/questions_v2.json {aspect: {en|bn|bl: [...]}}. The fresh test (backend/tests/ai/n40_questions.json) is written
by hand from another source; make_data2.py drops any wording that also occurs in the test, E10 or O30.
Tried first and rejected for broken Bangla: NVIDIA Nemotron lightning 30B, Qwen3.8 27B. Resumable.
Usage (from backend/):  .venv\\Scripts\\python.exe -I ..\\ml\\own_ai\\llm\\gen_questions.py"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "backend"
sys.path[:0] = [str(BACKEND), str(HERE)]
import os  # noqa: E402

os.chdir(BACKEND)  # .env
import httpx  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.ai.answers import A  # noqa: E402

BN = re.compile("[ঀ-৿]")
PROMPT = """You write realistic questions that owners of small shops and farms in Bangladesh type into the chat of a \
bookkeeping app. The owner wants to know: {d}.
The owner runs a {who}. Write {n} DIFFERENT questions in each of three styles:
"en": simple English; "bn": everyday spoken Bangla in Bangla script; "bl": Banglish (Bangla typed in Latin letters, e.g. \
"amar bikri koto holo").
Vary them a lot: very short and long, polite and blunt, with small spelling mistakes, with a reason ("karon ..."), \
indirect wording, different words for the same thing. Every question must ask ONLY this and must be clear on its own \
(keep the time period or number of days if one is given above). Do not put amounts of money in the questions.
Reply with JSON only: {{"en": [...], "bn": [...], "bl": [...]}}"""


def ask(key: str, n: int) -> dict[str, list[str]]:
    s, a = get_settings(), A[key]
    who = "shop" if a["who"] == ("shop",) else "farm" if a["who"] == ("farm",) else "shop or farm"
    url, k, model, extra = "https://api.groq.com/openai/v1", s.GROQ_API_KEY, s.GROQ_MODEL, {"reasoning_effort": "low"}
    body = {"model": model, "temperature": 0.9, "max_tokens": 6000,
            "messages": [{"role": "user", "content": PROMPT.format(d=a["d"], who=who, n=n)}], **extra}
    for attempt in range(6):
        try:
            r = httpx.post(url + "/chat/completions", json=body, headers={"Authorization": f"Bearer {k}"}, timeout=180)
            if r.status_code == 429:
                time.sleep(20 * (attempt + 1))
                continue
            r.raise_for_status()
            t = r.json()["choices"][0]["message"]["content"]
            d = json.loads(t[t.index("{"):t.rindex("}") + 1])
            out = {}
            for st in ("en", "bn", "bl"):
                qs = dict.fromkeys(q.strip() for q in d.get(st, []) if isinstance(q, str) and 5 <= len(q.strip()) <= 220)
                out[st] = [q for q in qs if bool(BN.search(q)) == (st == "bn")]
            if min(map(len, out.values())) >= max(1, n // 3):
                return out
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            print(key, type(exc).__name__, flush=True)
        time.sleep(3)
    return {}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    path = HERE / "data" / "questions_v2.json"
    done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for k in A:
        if k in done:
            continue
        got = ask(k, 13)  # one call at a time: the free tier allows 8,000 tokens a minute
        if got:
            done[k] = got
            path.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
        print(k, {st: len(q) for st, q in got.items()}, flush=True)
    print("aspects", len(done), "of", len(A))


if __name__ == "__main__":
    main()
