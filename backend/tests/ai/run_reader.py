"""Scores the question reader (SUG-81) on tests/ai/reader_questions.json: is the right answers.py row chosen, time included?
"right when it answers" is what an owner sees; unsure questions go to a hosted model that picks among our best guesses.
(from backend/, PYTHONPATH=.)  python tests/ai/run_reader.py [--hosted]      writes reports/READER_report.md"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from app.ai import reader
from app.ai.provider import AIUnavailable, providers

HERE = Path(__file__).parent


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    second = "_2" if "--second" in sys.argv else ""
    qs = json.loads((HERE / f"reader_questions{second}.json").read_text(encoding="utf-8"))["questions"]
    qs = [q for q in qs if "excluded" not in q]
    hosted, rows = "--hosted" in sys.argv, []
    for q in qs:
        shop = q["who"] == "shop"
        base, p = reader.guesses(q["q"], shop)[0]
        by, got = "ours", None
        if reader.APPROVAL.search(q["q"]):
            got = "prohibited"
        elif base != "other" and p >= reader.table()["threshold"]:
            got = reader.row(base, q["q"])
        if got is None:
            by = "nobody"
            for v in providers("advisor") if hosted else []:
                try:
                    picked, r = reader.pick(v, q["q"], shop, [])
                except AIUnavailable:
                    continue
                by, got = f"hosted ({r.model})", reader.row(picked, q["q"]) if picked else None
                break
        rows.append({**q, "p": p, "by": by, "got": got, "ok": got in (q["key"], q.get("also", q["key"]))})
    ours = [r for r in rows if r["by"] == "ours"]
    L = ["# Question reader: fresh test (SUG-81)", "",
         f"Run {time.strftime('%Y-%m-%d %H:%M')}. {len(rows)} questions on {len({r['key'] for r in rows})} of the {len(reader.A)} answer rows, worded by MiniMax M3.1 Flash, which wrote "
         "none of the training wordings; read by Claude before scoring (questions that did not ask what was meant were left out then). Run once on the frozen reader.", "",
         f"- Our reader alone answered **{len(ours)}/{len(rows)}**; **{sum(r['ok'] for r in ours)}/{len(ours)}** of those were the right row and time.",
         f"- All together{' with a hosted model for the rest' if hosted else ''}: **{sum(r['ok'] for r in rows)}/{len(rows)}** right."]
    for lang, name in (("en", "English"), ("bn", "Bangla"), ("bl", "Bangla in Latin letters")):
        x = [r for r in rows if r["lang"] == lang]
        L.append(f"  - {name}: {sum(r['ok'] for r in x)}/{len(x)}")
    L += ["", "| asked | question | chosen | by |", "|---|---|---|---|"] + [
        f"| {r['key']} | {r['q'].replace('|', '/')} | {'✅' if r['ok'] else r['got'] or 'unsure'} | {r['by']} |" for r in rows]
    (HERE / "reports" / f"READER_report{second}.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(L[4:9]))
    for r in rows:
        if not r["ok"]:
            print(r["key"], "->", r["got"], r["by"], round(r["p"], 2), "|", r["q"][:100])


if __name__ == "__main__":
    main()
