"""Our own question reader (SUG-81): question -> which kind of thing in backend/app/ai/answers.py
is asked; the time it is asked for (week, 60 days) is read by code.
tf-idf (letters 2-5 + words 1-2) + logistic regression, the same file layout and plain-Python runtime as our news model.
Data: wordings written by two open models, gpt-oss-120b and gpt-oss-20b, and short ones written by hand (llm/data/questions_v2.json, reader/data/questions_more.json); no real owner's
question. Every 7th wording of each kind and style is validation only. The test questions (E10, O30, N40) are dropped from
the data and never read for a choice. Ship rule, fixed before the test (OWN_AI_PLAN §11): leaks 0, forbidden 0, E10 >= 14/20,
O30 >= 21/30, N40 >= 28/40.   Usage:  ..\\.venv\\Scripts\\python.exe -X utf8 train_reader.py"""
import json
import random
import re
import unicodedata
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
TIMED = re.compile(r"(?::.*|\d+)$")  # sales:this_week -> sales, fc_low60 -> fc_low: code reads the time (reader.row)
ROOT = HERE.parents[2]
OUT = ROOT / "backend" / "app" / "data" / "reader_v1.json"
BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
WORD = r"[^\s.,:;!?'\"‘’“”()\[\]{}|/\\।–—-]+"
CHAR_MAX, WORD_MAX, TARGET = 9000, 3000, 0.95  # size of the file; wanted accuracy of what it answers itself


def prep(t: str) -> str:
    return unicodedata.normalize("NFC", t.translate(BN)).lower()


def key(t: str) -> str:
    return re.sub(r"[\W_]+", "", t.casefold())


def load() -> tuple[list, list]:
    tested = {key(q["q"]) for f in ("e10", "o30", "n40") for q in json.loads(
        (ROOT / "backend" / "tests" / "ai" / f"{f}_questions.json").read_text(encoding="utf-8"))["questions"]}
    banks = [json.loads((HERE.parent / "llm" / "data" / "questions_v2.json").read_text(encoding="utf-8"))]
    more = HERE / "data" / "questions_more.json"
    banks += list(json.loads(more.read_text(encoding="utf-8")).values()) if more.exists() else []
    other = json.loads((HERE / "data" / "questions_other.json").read_text(encoding="utf-8"))
    banks += [{"other": styles} for styles in other.values()]  # what answers.py has no row for
    for line in (HERE / "data" / "questions_hand.txt").read_text(encoding="utf-8").splitlines():
        if line and line[0] != "#":
            kind, _, qs = line.partition(" = ")
            banks.append({kind: {"hand": [q.strip() for q in qs.split("|")]}})
    banks += [{kind: {"made": qs}} for kind, qs in timed().items()]
    train, val, seen = [], [], set()
    for bank in banks:
        for kind, styles in bank.items():
            kind = TIMED.sub("", kind)
            for qs in styles.values():
                for i, q in enumerate(qs):
                    if key(q) not in tested and (kind, key(q)) not in seen:
                        seen.add((kind, key(q)))
                        (val if i % 7 == 6 else train).append((q, kind))
    held = {key(q) for q, _ in val}
    return [r for r in train if key(r[0]) not in held], val


def timed() -> dict[str, list[str]]:
    """The same money question with different times, so the model learns that the time does not change what is asked."""
    when = {"bn": "আজ|আজকে|গতকাল|এই সপ্তাহে|গত ৭ দিনে|এই মাসে|গত মাসে|দুই মাসে|গত ৮ সপ্তাহে|".split("|"),
            "bl": "aj|ajke|gotokal|ei shoptahe|goto 7 dine|ei mase|ei mash e|goto mase|dui mashe|2 mase|goto 8 shoptahe|".split("|"),
            "en": "today|yesterday|this week|in the last 7 days|this month|last month|in two months|".split("|")}
    core = {"sales": {"bn": "বিক্রি কত|কত বেচলাম|কত টাকার বিক্রি হলো|কত বিক্রি করলাম", "en": "how much did I sell|total sales",
                      "bl": "koto bechlam|bikri koto|koto bikri korlam|koto taka bechsi"},
            "cost": {"bn": "খরচ কত|কত খরচ করলাম|কত টাকা বের হলো|মাল কিনলাম কত টাকার", "en": "how much did I spend|total costs",
                     "bl": "khoroch koto|koto khoroch korlam|koto taka ber holo|mal kinlam koto takar"},
            "net": {"bn": "লাভ কত|কত থাকল|খরচ বাদে কত রইল|কত লাভ করলাম", "en": "what did I make after costs|profit",
                    "bl": "lav koto|koto thaklo|khoroch bade koto roilo|koto lav korlam"},
            "all": {"bn": "হিসাব দেখাও|টাকার হিসাব কেমন", "en": "show my money summary", "bl": "hisab dekhao|takar hisab kemon"}}
    rng = random.Random(7)
    out = {}
    for kind, langs in core.items():
        qs = [f"{t} {c}".strip() for lang, cs in langs.items() for c in cs.split("|") for t in when[lang]]
        out[kind] = rng.sample(qs, min(70, len(qs)))
    return out


def vectorizers():
    return (TfidfVectorizer(preprocessor=prep, analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=CHAR_MAX),
            TfidfVectorizer(preprocessor=prep, analyzer="word", token_pattern=WORD, ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                            max_features=WORD_MAX))


def main() -> None:
    train, val = load()
    vs = vectorizers()
    x = hstack([v.fit_transform([q for q, _ in train]) for v in vs]).tocsr()
    xv, y, yv = hstack([v.transform([q for q, _ in val]) for v in vs]).tocsr(), [k for _, k in train], np.array([k for _, k in val])
    best = None
    for c in (3, 10, 30):
        m = LogisticRegression(C=c, max_iter=4000).fit(x, y)
        p = m.predict_proba(xv)
        # "other" is never answered here, so it counts as not answered, right or wrong
        pred = m.classes_[p.argmax(1)]
        ok, top = pred == yv, np.where(pred == "other", 0, p.max(1))
        cover = [(round(t, 2), (top >= t).mean(), ok[top >= t].mean()) for t in np.arange(.1, .8, .05)]
        t = next((r for r in cover if r[2] >= TARGET), cover[-1])
        print(f"C {c}: validation {ok.mean():.3f}; threshold {t[0]} answers {t[1]:.3f} of the questions, {t[2]:.3f} right")
        if best is None or t[1] > best[1][1]:
            best = (m, t, ok.mean(), c)
    m, t, acc, c = best
    json.dump({"schema": "bb-reader-v1", "classes": m.classes_.tolist(), "threshold": float(t[0]),
               "trained": {"wordings": len(train), "validation": len(val), "C": c, "val_accuracy": round(float(acc), 4),
                           "val_answered": round(float(t[1]), 4), "val_right_when_answered": round(float(t[2]), 4)},
               "vectorizers": [{"analyzer": v.analyzer, "ngram_range": list(v.ngram_range), "token_pattern": v.token_pattern,
                                "vocabulary": {k: int(i) for k, i in v.vocabulary_.items()}, "idf": [round(float(i), 4) for i in v.idf_]}
                               for v in vs],
               "bias": [round(float(b), 4) for b in m.intercept_], "weights": [[round(float(w), 2) for w in row] for row in m.coef_]},
              OUT.open("w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
    print("train", len(train), "val", len(val), "file MB", round(OUT.stat().st_size / 2**20, 1))


if __name__ == "__main__":
    main()
