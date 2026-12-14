"""Design S intent model (OWN_AI_PLAN §4 B5b): question -> the tool calls (names + arguments) to make.
tf-idf (char 2-5 + word 1-2) + logistic regression over whole tool-call sets, trained on make_data's train.jsonl,
measured on val.jsonl (other profiles + validation-only wordings). Writes out/intent.joblib + reports/INTENT.md.
Usage (ML venv, from ml/own_ai/llm):  ..\\.venv\\Scripts\\python.exe -I train_intent.py"""
import json
from collections import Counter
from pathlib import Path

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = Path(__file__).parent


def rows(split: str) -> tuple[list[str], list[str]]:
    rs = [json.loads(l) for l in (HERE / "data" / f"{split}.jsonl").open(encoding="utf-8")]
    lab = lambda r: json.dumps(sorted([t["name"], t["arguments"]] for t in r["tools"]), sort_keys=True)  # noqa: E731
    return [r["question"].lower() for r in rs], [lab(r) for r in rs]


def main() -> None:
    xt, yt = rows("train")
    xv, yv = rows("val")
    model = make_pipeline(make_union(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2),
                                     TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
                          LogisticRegression(C=10, max_iter=3000))
    model.fit(xt, yt)
    pred = model.predict(xv)
    acc = sum(p == y for p, y in zip(pred, yv)) / len(yv)
    names = lambda s: sorted({t[0] for t in json.loads(s)})  # noqa: E731
    acc_names = sum(names(p) == names(y) for p, y in zip(pred, yv)) / len(yv)
    misses = Counter((y, p) for p, y in zip(pred, yv) if p != y).most_common(8)
    (HERE / "out").mkdir(exist_ok=True)
    joblib.dump(model, HERE / "out" / "intent.joblib")
    L = ["# Design S intent model — validation (SUG-73, B5b)", "",
         f"tf-idf + logistic regression; train {len(xt)} questions, validation {len(xv)} (other profiles + "
         f"validation-only wordings). Labels: {len(set(yt))} tool-call sets.", "",
         f"Exact tool calls (names + arguments): **{acc:.3f}** · tool names only: **{acc_names:.3f}**", "",
         "Most common misses (gold → predicted):", ""] + [f"- {n}× `{y}` → `{p}`" for (y, p), n in misses]
    (HERE / "reports").mkdir(exist_ok=True)
    (HERE / "reports" / "INTENT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
