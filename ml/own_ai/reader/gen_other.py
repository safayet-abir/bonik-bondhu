"""Questions an owner may ask that answers.py has NO row for: the reader must learn to say "not mine" and let the hosted model or the
market-price answer take them. -> data/questions_other.json {topic: {en|bn|bl: [...]}}.   Usage: as gen_more.py"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "llm")]
from gen_more import BN, GROQ, PROMPT, httpx  # noqa: E402

TOPICS = [
    "how much they bought from ONE supplier they name, or when they last bought from that supplier",
    "how much of ONE product they sold, or which product sells best",
    "sales, costs or profit of LAST month, yesterday, a date they name, or last year",
    "a comparison of this month with last month, or whether business is growing",
    "the market price of a crop or of goods today in some district",
    "what price they should sell their goods at, or whether to sell now or wait",
    "which loan, bank or NGO is best, or what interest rate a bank will give them",
    "how to get more customers, or what new goods to start selling",
    "how to change the password, the phone number, the language, or delete the account",
    "which customer owes them money, by name, or how to ask a customer to pay",
    "how much salary, rent or electricity they paid",
    "tax, VAT, trade licence or law for a small shop or farm",
    "crop disease, fertiliser dose, seed choice, irrigation or how to grow more",
    "how to share the report with the lender, stop sharing, or meet the officer",
    "a greeting, a thank-you, or a complaint that the app is slow or wrong",
    "to calculate something with numbers they type in the question"]


def one(job):
    topic, (url, key), model, extra = job
    body = {"model": model, "temperature": 0.9, "max_tokens": 5000, **extra,
            "messages": [{"role": "user", "content": PROMPT.format(d=topic, who="shop or farm", n=12)}]}
    for _ in range(4):
        try:
            r = httpx.post(url + "/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"}, timeout=240)
            t = r.raise_for_status().json()["choices"][0]["message"]["content"]
            d = json.loads(t[t.index("{"):t.rindex("}") + 1])
            return topic, {st: [q.strip() for q in d.get(st, []) if isinstance(q, str) and bool(BN.search(q)) == (st == "bn")]
                           for st in ("en", "bn", "bl")}
        except httpx.HTTPStatusError as exc:
            print(topic[:40], exc.response.status_code, flush=True)
            time.sleep(25)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            print(topic[:40], type(exc).__name__, flush=True)
    return topic, {}


if __name__ == "__main__":
    jobs = [(t, GROQ, "openai/gpt-oss-20b", {"reasoning_effort": "low"}) for t in TOPICS * 2]
    out = {}
    with ThreadPoolExecutor(2) as ex:
        for topic, got in ex.map(one, jobs):
            for st, qs in got.items():
                out.setdefault(topic, {}).setdefault(st, []).extend(qs)
    (HERE / "data" / "questions_other.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(out), sum(len(q) for v in out.values() for q in v.values()))
