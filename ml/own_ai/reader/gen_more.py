"""More question wordings for the question reader (SUG-81), from gpt-oss-20b (Apache-2.0) in two rounds, so
the main advisor model's daily quota is not used. -> data/questions_more.json {round: {aspect: {en|bn|bl: [...]}}}. Resumable;
test questions are never read here.
Usage (from backend/):  .venv\\Scripts\\python.exe -I ..\\ml\\own_ai\\reader\\gen_more.py"""
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "llm"))
from gen_questions import BN, PROMPT, A, get_settings, httpx  # noqa: E402

OUT = HERE / "data" / "questions_more.json"
S = get_settings()
GROQ = ("https://api.groq.com/openai/v1", S.GROQ_API_KEY)
SOURCES = {"gpt-oss-20b": (*GROQ, "openai/gpt-oss-20b", {"reasoning_effort": "low"}),
           "second round": (*GROQ, "openai/gpt-oss-20b", {"reasoning_effort": "low"})}
EXTRA = ("\nUse wording an ordinary owner would use and a textbook would not: no-verb questions, everyday words for money, stock, "
         "loan and harvest, a worry instead of a question, a question that starts with the reason.")
done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
lock = threading.Lock()


def work(name: str, part: int, parts: int) -> None:
    url, key, model, extra = SOURCES[name]
    for k, a in list(A.items())[part::parts]:
        if k in done.get(name, {}):
            continue
        who = "shop" if a["who"] == ("shop",) else "farm" if a["who"] == ("farm",) else "shop or farm"
        body = {"model": model, "temperature": 0.9, "max_tokens": 5000, **extra,
                "messages": [{"role": "user", "content": PROMPT.format(d=a["d"], who=who, n=14) + EXTRA}]}
        for attempt in range(5):
            try:
                r = httpx.post(url + "/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"}, timeout=240)
                if r.status_code == 429:
                    time.sleep(20 * (attempt + 1))
                    continue
                t = r.raise_for_status().json()["choices"][0]["message"]["content"]
                d = json.loads(t[t.index("{"):t.rindex("}") + 1])
                got = {st: [q.strip() for q in d.get(st, []) if isinstance(q, str) and 4 <= len(q.strip()) <= 220
                            and bool(BN.search(q)) == (st == "bn")] for st in ("en", "bn", "bl")}
                with lock:
                    done.setdefault(name, {})[k] = got
                    OUT.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
                break
            except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
                print(name, k, type(exc).__name__, flush=True)
                time.sleep(3)


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    ts = [threading.Thread(target=work, args=(n, i, p)) for n, p in (("gpt-oss-20b", 1), ("second round", 2)) for i in range(p)]
    [t.start() for t in ts], [t.join() for t in ts]
    print({n: len(v) for n, v in done.items()}, "wordings", sum(len(q) for v in done.values() for a in v.values() for q in a.values()))
