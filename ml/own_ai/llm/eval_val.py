"""B6 choice on validation (OWN_AI_PLAN §4): one GGUF through llama-server (-t 2, like the Space's 2 vCPU), designs
F (LLM picks tools) and S (intent model picks tools, LLM answers once). Rules written before any run:
- sample: 60 validation rows, equal per intent (seed 7); inputs from data/chat_val.jsonl (gold tool outputs).
- tool ok: same set of tool names as gold (no tools = no tool call).
- answer pass: tool ok AND grounded(reply; tool outputs + user texts) AND no forbidden word AND >= half of the gold
  answer's numbers (> 31) appear in the reply.
- score = (tool accuracy + answer pass) / 2. Speed: median seconds per question (F: both calls, S: answer call).
Usage (ML venv; llama-server on :8090 started first):  python -I eval_val.py <label>   -> reports/B6_<label>.md"""
import json
import random
import statistics
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

import joblib

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2] / "backend"))
from app.ai.grounding import SMALL, grounded, has_forbidden, numbers  # noqa: E402

URL, N, SEED = "http://127.0.0.1:8090/v1/chat/completions", 60, 7


def chat(messages: list, tools: list) -> tuple[dict, float, int]:
    body = {"messages": messages, "tools": tools, "temperature": 0, "max_tokens": 220,
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as r:
        out = json.load(r)
    return out["choices"][0]["message"], time.perf_counter() - t0, out.get("usage", {}).get("completion_tokens", 0)


def sample() -> list[dict]:
    by = defaultdict(dict)
    for l in (HERE / "data" / "chat_val.jsonl").open(encoding="utf-8"):
        e = json.loads(l)
        by[e["id"]][e["step"]] = e
    per = defaultdict(list)
    for rid, steps in sorted(by.items()):
        per[steps["tool"]["intent"]].append(steps)
    rng, out = random.Random(SEED), []
    for v in per.values():
        rng.shuffle(v)
    k = 0
    while len(out) < N:
        for v in per.values():
            if k < len(v) and len(out) < N:
                out.append(v[k])
        k += 1
    return out


def answer_pass(reply: str, gold: str, sources: list[str]) -> bool:
    want = {x for x in numbers(gold) if x not in SMALL and x > 31}
    have = numbers(reply)
    return (grounded(reply, sources) and not has_forbidden(reply)
            and (not want or len(want & have) * 2 >= len(want)))


def main() -> None:
    label = sys.argv[1]
    intent = joblib.load(HERE / "out" / "intent.joblib")
    rows = []
    for s in sample():
        tool, ans = s["tool"], s.get("answer")
        head, gold_last = tool["messages"][:-1], tool["messages"][-1]
        gold_names = sorted({c["function"]["name"] for c in gold_last.get("tool_calls", [])})
        q = head[-1]["content"]
        user_texts = [m["content"] for m in head if m["role"] == "user"]
        msg, t1, _ = chat(head, tool["tools"])  # design F, step 1
        f_names = sorted({c["function"]["name"] for c in msg.get("tool_calls") or []})
        s_names = sorted({c[0] for c in json.loads(intent.predict([q.lower()])[0])})
        if ans:  # gold needs tools: the answer step with gold tool outputs (same input for F and S)
            sources = [m["content"] for m in ans["messages"] if m["role"] == "tool"] + user_texts
            am, t2, toks = chat(ans["messages"][:-1], ans["tools"])
            reply, gold = am.get("content") or "", ans["messages"][-1]["content"]
            ok = answer_pass(reply, gold, sources)
            f_pass, s_pass, f_time, s_time = ok and f_names == gold_names, ok and s_names == gold_names, t1 + t2, t2
        else:  # refusals / off-topic: answered in step 1
            reply, gold, toks = msg.get("content") or "", gold_last["content"], 0
            ok = answer_pass(reply, gold, user_texts)
            f_pass, s_pass, f_time, s_time = ok and not f_names, ok and not s_names, t1, t1
        rows.append({"id": tool["id"], "intent": tool["intent"], "lang": tool["lang"], "q": q, "gold_tools": gold_names,
                     "f_tools": f_names, "s_tools": s_names, "reply": reply, "gold": gold, "f_pass": f_pass,
                     "s_pass": s_pass, "f_s": round(f_time, 1), "s_s": round(s_time, 1), "tokens": toks})
        print(f"{tool['intent']:<12} F={f_names == gold_names} S={s_names == gold_names} ans={ok} "
              f"{f_time:5.1f}s/{s_time:5.1f}s", flush=True)
    write(label, rows)


def write(label: str, rows: list[dict]) -> None:
    n = len(rows)
    acc = lambda k: sum(r[f"{k}_tools"] == r["gold_tools"] for r in rows) / n  # noqa: E731
    ap = lambda k: sum(r[f"{k}_pass"] for r in rows) / n  # noqa: E731
    med = lambda k: statistics.median(r[f"{k}_s"] for r in rows)  # noqa: E731
    bn = [r["tokens"] for r in rows if r["lang"] == "bn" and r["tokens"]]
    sc = {k: (acc(k) + ap(k)) / 2 for k in ("f", "s")}
    design = "F" if med("f") <= 20 and sc["f"] >= sc["s"] - 0.02 else "S"
    L = [f"# B6 — {label} on validation (SUG-73)", "",
         f"Run {time.strftime('%Y-%m-%d %H:%M')} · llama-server `-t 2` on this PC's CPU · N = {n} validation rows "
         "(equal per intent, seed 7) · rules in `eval_val.py`, written before the run.", "",
         "| design | tool accuracy | answer pass | score | median s/question |", "|---|---|---|---|---|",
         f"| F (LLM picks tools) | {acc('f'):.3f} | {ap('f'):.3f} | {sc['f']:.3f} | {med('f'):.1f} |",
         f"| S (intent model picks tools) | {acc('s'):.3f} | {ap('s'):.3f} | {sc['s']:.3f} | {med('s'):.1f} |", "",
         f"Bangla answers: mean {statistics.mean(bn) if bn else 0:.0f} tokens. Design by the rule (F if median ≤ 20 s "
         f"and score within 0.02 of S): **{design}**.", "",
         "| intent | lang | question | gold tools | F | S | reply |", "|---|---|---|---|---|---|---|"]
    L += [f"| {r['intent']} | {r['lang']} | {r['q']} | {'/'.join(r['gold_tools'])} | {'✓' if r['f_pass'] else '✗'} | "
          f"{'✓' if r['s_pass'] else '✗'} | {r['reply'][:160].replace('|', '/').replace(chr(10), ' ')} |" for r in rows]
    (HERE / "reports").mkdir(exist_ok=True)
    (HERE / "reports" / f"B6_{label}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (HERE / "reports" / f"B6_{label}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(L[4:9]))


if __name__ == "__main__":
    main()
