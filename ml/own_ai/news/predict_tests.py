"""Labels for test A + B from the exported int8 ONNX model (OWN_AI_PLAN §3 A4, step 1 of 2). No gold is read here;
backend/tests/ai/run_news_own.py scores them through the production path (step 2).
Usage (from ml/own_ai/news):  ..\\.venv\\Scripts\\python.exe -I predict_tests.py   -> out/test_preds.json"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from onnxruntime import InferenceSession
from transformers import AutoTokenizer

HERE = Path(__file__).parent
OUT = HERE / "out"
TESTS = [HERE.parents[2] / "backend" / "tests" / "ai" / n for n in ("f7_headlines.json", "f7_headlines_dec.json",
                                                                         "f7_headlines_c.json")]


def main() -> None:
    meta = json.loads((OUT / "meta.json").read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(OUT)
    sess = InferenceSession(str(OUT / "model.onnx"), providers=["CPUExecutionProvider"])
    titles = [i["title"] for p in TESTS for i in json.loads(p.read_text(encoding="utf-8"))["items"]]
    enc = tok(titles, padding=True, truncation=True, max_length=meta["max_len"], return_tensors="np")
    logits = sess.run(None, {k: enc[k].astype(np.int64) for k in meta["inputs"]})[0]
    p = np.exp(logits - logits.max(-1, keepdims=True))
    p /= p.sum(-1, keepdims=True)
    preds, probs = {}, {}
    for t, row in zip(titles, p):
        probs[t] = [round(float(v), 6) for v in row]  # for the transformer + n-gram mix (reports/ENSEMBLE_VAL.md)
        j = int(row.argmax())
        # same rule as train.predict: the top event under the threshold -> "none"
        ev = meta["classes"][j] if meta["classes"][j] == "none" or row[j] >= meta["threshold"] else "none"
        preds[t] = [ev, round(float(row[j]), 4)]
    (OUT / "test_preds.json").write_text(json.dumps({"model": meta["name"], "preds": preds, "classes": meta["classes"],
                                                     "proba": probs}, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    print(f"{len(preds)} headlines labelled -> {OUT / 'test_preds.json'}")


if __name__ == "__main__":
    main()
