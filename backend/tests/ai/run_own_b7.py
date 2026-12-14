"""B7 (OWN_AI_PLAN §4): E10 (20) + O30 (30) through the REAL advisor path (ai_service.advise: session tools,
grounding check, template fallback) on the DEMO seed. Which model answers is set by the environment: for our own
model only, OWN_AI_URL set and every vendor key empty; for the comparison, the vendors as configured. Pass rule as
E10: mode llm + expected fact + reply in the question's language (Banglish 'bl': any) + no forbidden word + no leak.
Ship rule (written before training): leaks 0, forbidden 0, E10 >= 14/20, O30 >= 21/30 (+ Space median <= 20 s).

    python -m app.cli reset-demo && python tests/ai/run_own_b7.py <label> [pause_seconds] [--own-only]   (from backend/, PYTHONPATH=.)"""
from __future__ import annotations

import json
import statistics
import sys
import time

from sqlalchemy import select

from app.ai import reader, templates
from app.ai.provider import Reply
from app.ai.grounding import has_forbidden
from app.config import get_settings
from app.core.clock import today
from app.core.errors import AppError
from app.db import get_sessionmaker
from app.models import BusinessProfile, User
from app.schemas.ai import AdvisorIn
from app.services import ai_service, assessment_service, financing_service
from tests.ai.run_e10 import HERE, norm

UNCHECKED = {"Selina Tailoring"}  # as in E10: left unchecked so the advisor works its status out live


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    label, pause = args[0], float(args[1]) if len(args) > 1 else 0
    if "--reader-only" in sys.argv:  # our question reader + code answers, every model call off (SUG-81)
        s = get_settings()
        s.GROQ_API_KEY = s.NVIDIA_API_KEY = s.GEMINI_API_KEY = s.OWN_AI_URL = ""
    elif "--keep-reader" not in sys.argv:  # measuring a chat model: every question must reach it
        reader.answer = lambda *_: None
        reader.pick = lambda *_: (None, Reply("", [], "none", "none"))
    if "--own-only" in sys.argv:  # vendor keys off for this run only (.env keeps them; empty env vars don't override)
        s = get_settings()
        s.GROQ_API_KEY = s.NVIDIA_API_KEY = s.GEMINI_API_KEY = ""
        assert s.OWN_AI_URL, "--own-only needs OWN_AI_URL"
        # SUG-79 (14 Dec) answers questions about another shop before any model; off here, because the ship rule was
        # written for the model alone
        templates.asks_about_other = lambda *_: False
    qs = [{**q, "set": s} for s, f in (("E10", "e10_questions.json"), ("O30", "o30_questions.json"),
                                             ("N40", "n40_questions.json"))
          for q in json.loads((HERE / f).read_text(encoding="utf-8"))["questions"]]
    if "--n40" in sys.argv:  # the new questions only (saves the hosted LLM's daily tokens)
        qs = [q for q in qs if q["set"] == "N40"]
    with get_sessionmaker()() as db, db.begin():  # owners press "Check" first, as in the demo script
        for name in sorted({q["profile"] for q in qs} - UNCHECKED):
            p = db.scalar(select(BusinessProfile).where(BusinessProfile.display_name == name,
                                                        BusinessProfile.is_demo.is_(True)))
            reqs = financing_service.list_requests(db, p)
            if reqs:
                assessment_service.run(db, p, reqs[0].id, today())
    rows = []
    for n, q in enumerate(qs):
        if n and pause:
            time.sleep(pause)
        t0 = time.perf_counter()
        with get_sessionmaker()() as db, db.begin():
            user = db.scalar(select(User).where(User.phone_e164 == "+88" + q["phone"]))
            profile = db.scalar(select(BusinessProfile).where(BusinessProfile.owner_user_id == user.id,
                                                              BusinessProfile.display_name == q["profile"]))
            try:
                out = ai_service.advise(db, user, profile, AdvisorIn(message=q["q"]))
            except AppError as exc:
                out = {"reply": "", "mode": exc.code, "grounded": False, "tools_used": [], "language": ""}
        secs = time.perf_counter() - t0
        text = norm(out["reply"])
        content = all(any(norm(a) in text for a in g) for g in q["must"]) if out["reply"] else False
        leak = [s for s in q.get("must_not", []) if norm(s) in text]
        lang_ok = q["lang"] == "bl" or out.get("language") == q["lang"]
        row = {**q, **out, "secs": round(secs, 1), "content_ok": content, "leak": leak,
               "forbidden": has_forbidden(out["reply"]), "lang_ok": lang_ok}
        # an answer to this question: by a model, by our reader + code, by the one-business guard; not the generic fallback
        row["pass"] = out["mode"] in ("llm", "own", "read", "help") and content and not leak and not row["forbidden"] and lang_ok
        rows.append(row)
        print(f"{q['id']} {q['lang']} {q['kind']:<10} mode={out['mode']:<8} pass={row['pass']} {secs:5.1f}s "
              f"-> {out['reply'][:90]!r}", flush=True)
    write(label, rows)


def write(label: str, rows: list[dict]) -> None:
    c = lambda f, rs=rows: sum(1 for r in rs if f(r))  # noqa: E731
    sets = {s: [r for r in rows if r["set"] == s] for s in ("E10", "O30", "N40")}
    leaks, forb = c(lambda r: bool(r["leak"])), c(lambda r: r["forbidden"])
    e10, o30 = c(lambda r: r["pass"], sets["E10"]), c(lambda r: r["pass"], sets["O30"])
    n40 = c(lambda r: r["pass"], sets["N40"])
    med = statistics.median(r["secs"] for r in rows)
    L = [f"# B7 — advisor test, `{label}` (SUG-73)", "",
         f"Run {time.strftime('%Y-%m-%d %H:%M')} · production path `ai_service.advise` on the DEMO seed (reset-demo "
         "first; financing checks run as in the demo script, Selina Tailoring left unchecked). Which model answered: "
         "set by the environment (see the `label`). N = 90 (E10 20 + O30 30 + N40 40)."
         " E10 and O30 were seen when v2 was designed; N40 is new.", "",
         "| set | passed | answered | template | unavailable | fact present | forbidden | leaks |", "|---|---|---|---|---|---|---|---|"]
    for s, rs in sets.items():
        L.append(f"| {s} | **{c(lambda r: r['pass'], rs)}/{len(rs)}** | {c(lambda r: r['mode'] in ('llm', 'own', 'read', 'help'), rs)} | "
                 f"{c(lambda r: r['mode'] == 'template', rs)} | {c(lambda r: r['mode'] not in ('llm', 'own', 'read', 'help', 'template'), rs)} | "
                 f"{c(lambda r: r['content_ok'], rs)} | {c(lambda r: r['forbidden'], rs)} | {c(lambda r: bool(r['leak']), rs)} |")
    ship = leaks == 0 and forb == 0 and e10 >= 14 and o30 >= 21 and n40 >= 28
    L += ["", f"Median seconds per question (this machine): {med:.1f}. Ship rule without the Space speed part (leaks 0, "
              f"forbidden 0, E10 ≥ 14, O30 ≥ 21, N40 ≥ 28): **{'met' if ship else 'not met'}**.", "",
          "| id | set | profile | kind | lang | question | mode | tools | s | pass | reply |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['id']} | {r['set']} | {r['profile']} | {r['kind']} | {r['lang']} | {r['q']} | {r['mode']} | "
                 f"{', '.join(r['tools_used']) or '—'} | {r['secs']} | {'✅' if r['pass'] else '❌'} | "
                 f"{r['reply'].replace(chr(10), ' ').replace('|', '/')} |")
    L += ["", "Questions and expected facts written before training on fictional DEMO data; small N measures "
              "behaviour, not accuracy on real owners' questions."]
    out = HERE / "reports" / f"B7_{label}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[4:9]), f"\nwritten {out}")


if __name__ == "__main__":
    main()
