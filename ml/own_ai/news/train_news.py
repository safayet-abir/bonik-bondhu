"""Own news transformer (SUG-72; plan docs/05_Development/OWN_AI_PLAN.md §3, written before training).

Same data and split as SUG-69 (ml/news_classifier/train.py: two-LLM-agree labels, train <= 2026-06-30, validation
Jul-Oct 2026). Candidates fine-tuned for classification; choice on validation only (macro-F1 over the 8 event classes,
ties within 0.01 -> smaller model); refit on train + validation with the chosen setting; export ONNX + int8.
The test (test A + test B) is NOT run here: eval_news.py runs it once, after the person check of test B.
Usage (from ml/own_ai/news):  ..\\.venv\\Scripts\\python.exe -I train_news.py [--quick]
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "news_classifier"))
from train import CLASSES, EVENTS, TRAIN_END, VAL_END, load, macro_f1, norm, predict  # noqa: E402  (SUG-69 rules)

ROOT = HERE.parents[2]
TESTS = [ROOT / "backend" / "tests" / "ai" / "f7_headlines.json", ROOT / "backend" / "tests" / "ai" / "f7_headlines_dec.json"]
OUT = HERE / "out"
REPORT = HERE / "reports" / "TRAIN.md"
# licence checked 8 Dec 2026 (all MIT); BanglaBERT excluded (CC BY-NC-SA)
CANDIDATES = {"T1": "intfloat/multilingual-e5-small", "T2": "FacebookAI/xlm-roberta-base",
              "T3": "sagorsarker/bangla-bert-base"}
LRS, MAX_EPOCHS, T_GRID = [2e-5, 5e-5], 4, [0.0, 0.3, 0.4, 0.5, 0.6, 0.7]
MAX_LEN, BATCH, SEED = 64, 32, 42
DEV = "cuda" if torch.cuda.is_available() else "cpu"


def seed_all() -> None:
    random.seed(SEED), np.random.seed(SEED), torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)


def class_weights(y: list[str]) -> torch.Tensor:
    c = Counter(y)
    return torch.tensor([len(y) / (len(CLASSES) * c[k]) if c[k] else 0.0 for k in CLASSES], dtype=torch.float)


def batches(tok, texts, labels=None, shuffle=False):
    idx = list(range(len(texts)))
    if shuffle:
        random.shuffle(idx)
    for i in range(0, len(idx), BATCH):
        part = idx[i:i + BATCH]
        enc = tok([texts[j] for j in part], padding=True, truncation=True, max_length=MAX_LEN, return_tensors="pt")
        enc = {k: v.to(DEV) for k, v in enc.items()}
        yield enc, (torch.tensor([CLASSES.index(labels[j]) for j in part], device=DEV) if labels else None)


@torch.no_grad()
def proba(model, tok, texts) -> np.ndarray:
    model.eval()
    out = [torch.softmax(model(**enc).logits, -1).float().cpu().numpy() for enc, _ in batches(tok, texts)]
    return np.concatenate(out) if out else np.zeros((0, len(CLASSES)))


def fit(name: str, lr: float, xt, yt, epochs: int, xv=None, yv=None):
    """Train; with validation data returns [(epoch, best macro-F1, threshold)] per epoch."""
    seed_all()
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModelForSequenceClassification.from_pretrained(name, num_labels=len(CLASSES)).to(DEV)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = epochs * ((len(xt) + BATCH - 1) // BATCH)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / (0.1 * steps)) * max(0.0, 1 - s / steps))
    loss_fn = torch.nn.CrossEntropyLoss(weight=class_weights(yt).to(DEV))
    per_epoch = []
    for ep in range(1, epochs + 1):
        model.train()
        for enc, lab in batches(tok, xt, yt, shuffle=True):
            loss = loss_fn(model(**enc).logits, lab)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
        if xv is not None:
            p = proba(model, tok, xv)
            per_epoch.append(max((macro_f1(yv, predict(p, t)), ep, t) for t in T_GRID))
            print(f"  {name} lr={lr} epoch {ep}: macro-F1 {per_epoch[-1][0]:.3f} (t={per_epoch[-1][2]})", flush=True)
    return model, tok, per_epoch


def export(model, tok, xv, yv, chosen: dict) -> dict:
    """ONNX fp32 -> dynamic int8; check the int8 model against torch on validation."""
    from onnxruntime import InferenceSession
    from onnxruntime.quantization import QuantType, quantize_dynamic
    OUT.mkdir(exist_ok=True)
    model.eval().to("cpu")
    enc = tok(["sample headline"], return_tensors="pt")
    names = [k for k in ("input_ids", "attention_mask", "token_type_ids") if k in enc]
    fp32, int8 = OUT / "model_fp32.onnx", OUT / "model.onnx"
    # dynamo exporter: the old TorchScript one ran out of memory on this PC (8 Dec 2026)
    torch.onnx.export(model, tuple(enc[k] for k in names), fp32, input_names=names, output_names=["logits"],
                      dynamic_axes={**{k: {0: "b", 1: "s"} for k in names}, "logits": {0: "b"}}, opset_version=18,
                      dynamo=True, external_data=False)
    quantize_dynamic(fp32, int8, weight_type=QuantType.QInt8)
    fp32.unlink()  # only the int8 file ships
    tok.save_pretrained(OUT)
    sess = InferenceSession(str(int8), providers=["CPUExecutionProvider"])
    rows, t0 = [], time.perf_counter()
    for i in range(0, len(xv), 40):
        e = tok(xv[i:i + 40], padding=True, truncation=True, max_length=MAX_LEN, return_tensors="np")
        logits = sess.run(None, {k: e[k].astype(np.int64) for k in names})[0]
        rows.append(np.exp(logits - logits.max(-1, keepdims=True)) / np.exp(logits - logits.max(-1, keepdims=True)).sum(-1, keepdims=True))
    sec_per_40 = (time.perf_counter() - t0) / max(1, len(rows))
    p8 = np.concatenate(rows)
    pt = proba(model.to(DEV), tok, xv)
    meta = {**chosen, "classes": CLASSES, "max_len": MAX_LEN, "inputs": names, "data_until": VAL_END,
            "int8_val_macro_f1": round(macro_f1(yv, predict(p8, chosen["threshold"])), 4),
            "int8_vs_torch_same_label": round(float(np.mean(p8.argmax(1) == pt.argmax(1))), 4),
            "int8_seconds_per_40_headlines": round(sec_per_40, 3), "size_mb": round(int8.stat().st_size / 2**20, 1)}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def main() -> None:
    quick = "--quick" in sys.argv  # smoke run: 1 candidate, 1 lr, 1 epoch, small data — never for the real choice
    data, stats = load()
    test_norm = {norm(i["title"]) for p in TESTS for i in json.loads(p.read_text(encoding="utf-8"))["items"]}
    assert not any(norm(d["title"]) in test_norm for d in data), "a test headline is in train/validation"
    train = [d for d in data if d["published"] <= TRAIN_END]
    val = [d for d in data if TRAIN_END < d["published"] <= VAL_END]
    xt, yt = [d["title"] for d in train], [d["y"] for d in train]
    xv, yv = [d["title"] for d in val], [d["y"] for d in val]
    cands, lrs, epochs = (({"T1": CANDIDATES["T1"]}, LRS[:1], 1) if quick else (CANDIDATES, LRS, MAX_EPOCHS))
    if quick:
        xt, yt = xt[:300], yt[:300]
    print(f"device {DEV}; train {len(xt)}, validation {len(xv)}", flush=True)

    results, sizes = [], {}
    for key, name in cands.items():
        for lr in lrs:
            t0 = time.time()
            model, _, per_epoch = fit(name, lr, xt, yt, epochs, xv, yv)
            sizes[key] = sum(p.numel() for p in model.parameters())
            f1, ep, t = max(per_epoch)
            results.append({"key": key, "name": name, "lr": lr, "epochs": ep, "threshold": t, "val_macro_f1": round(f1, 4),
                            "params_m": round(sizes[key] / 1e6, 1), "minutes": round((time.time() - t0) / 60, 1)})
            del model
            torch.cuda.empty_cache()
    # rule: highest validation macro-F1; within 0.01 of the best -> the smaller model
    top = max(r["val_macro_f1"] for r in results)
    chosen = min((r for r in results if r["val_macro_f1"] >= top - 0.01), key=lambda r: (r["params_m"], -r["val_macro_f1"]))
    print("chosen:", chosen, flush=True)

    model, tok, _ = fit(chosen["name"], chosen["lr"], xt + xv, yt + yv, chosen["epochs"])
    meta = export(model, tok, xv, yv, chosen)
    print("exported:", meta, flush=True)

    L = ["# Own news transformer — training report (SUG-72)", "",
         "Plan written before training: `docs/05_Development/OWN_AI_PLAN.md` §3. Test results: `EVAL.md` (run once, later).",
         "", f"Data: SUG-69 set — {stats['agree']} two-LLM-agree headlines; train ≤ {TRAIN_END}: {len(xt)} · "
         f"validation Jul–Oct 2026: {len(xv)}. Device: {DEV}. {'QUICK SMOKE RUN — not a real choice.' if quick else ''}",
         "", "| candidate | model | lr | best epoch | threshold | validation macro-F1 | params (M) | minutes |",
         "|---|---|---|---|---|---|---|---|"]
    L += [f"| {r['key']} | `{r['name']}` | {r['lr']} | {r['epochs']} | {r['threshold']} | {r['val_macro_f1']:.3f} | "
          f"{r['params_m']} | {r['minutes']} |" for r in results]
    L += ["", "Old n-gram model (SUG-69, shipped) validation macro-F1: see `ml/news_classifier/reports/REPORT.md`.", "",
          f"**Chosen:** {chosen['key']} `{chosen['name']}`, lr {chosen['lr']}, {chosen['epochs']} epoch(s), threshold "
          f"{chosen['threshold']} — refit on train + validation.", "",
          f"Export: ONNX int8 {meta['size_mb']} MB; int8 validation macro-F1 {meta['int8_val_macro_f1']} "
          f"(validation was in the refit, so this only checks the export); int8 = torch label on "
          f"{meta['int8_vs_torch_same_label'] * 100:.1f}% of validation rows; {meta['int8_seconds_per_40_headlines']} s "
          "per 40 headlines on this PC's CPU."]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", REPORT)


if __name__ == "__main__":
    main()
