"""make_data rows -> chat examples for the own advisor LLM + intent examples (OWN_AI_PLAN §4 B2/B5/B5b).
chat_{split}.jsonl: {"step": "tool"|"answer", "messages": [...], "tools": [OpenAI specs]} — the same system prompt
(app/ai/prompts/advisor_own_v1.txt) and tool specs (app/ai/tools.py SPECS) the app will send. Design F trains on both
steps, design S on "answer" only (its intent model picks the tools). intent_{split}.jsonl: {"text", "tools"}.
Usage (from backend/):  .venv\\Scripts\\python.exe -I ..\\ml\\own_ai\\llm\\to_chat.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "backend"
sys.path.insert(0, str(BACKEND))
from app.ai.tools import SPECS  # noqa: E402

PROMPT = (BACKEND / "app" / "ai" / "prompts" / "advisor_own_v1.txt").read_text(encoding="utf-8")


def convert(r: dict) -> tuple[list[dict], dict]:
    assert r["lang"] in ("en", "bn"), r["id"]
    system = PROMPT.format(activity="shop" if r["activity"] == "shop" else "crop farm",
                           language="Bangla" if r["lang"] == "bn" else "English", today=r["today"])
    head = [{"role": "system", "content": system}]
    head += [{"role": h["role"], "content": h["text"]} for h in r.get("history", [])]
    head.append({"role": "user", "content": r["question"]})
    tools = [SPECS[n] for n in r["tool_names"]]
    answer = {"role": "assistant", "content": r["answer"]}
    if not r["tools"]:  # refusals, off-topic: answer straight away
        return [{"step": "tool", "messages": head + [answer], "tools": tools}], {"text": r["question"], "tools": []}
    call = {"role": "assistant", "content": "", "tool_calls": [
        {"type": "function", "function": {"name": t["name"], "arguments": t["arguments"]}} for t in r["tools"]]}
    results = [{"role": "tool", "name": t["name"], "content": o} for t, o in zip(r["tools"], r["tool_outputs"])]
    return ([{"step": "tool", "messages": head + [call], "tools": tools},
             {"step": "answer", "messages": head + [call] + results + [answer], "tools": tools}],
            {"text": r["question"], "tools": sorted({t["name"] for t in r["tools"]})})


def main() -> None:
    for split in ("train", "val"):
        rows = [json.loads(l) for l in (HERE / "data" / f"{split}.jsonl").open(encoding="utf-8")]
        chats, intents = [], []
        for r in rows:
            c, i = convert(r)
            chats += [{"id": r["id"], "intent": r["intent"], "lang": r["lang"], **x} for x in c]
            intents.append(i)
        for name, items in (("chat", chats), ("intent", intents)):
            with (HERE / "data" / f"{name}_{split}.jsonl").open("w", encoding="utf-8") as f:
                f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in items)
        print(split, len(rows), "rows ->", len(chats), "chat examples,", len(intents), "intent examples")


if __name__ == "__main__":
    main()
