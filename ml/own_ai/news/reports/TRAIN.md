# Own news transformer — training report (SUG-72)

Plan written before training: `docs/05_Development/OWN_AI_PLAN.md` §3. Test results: `EVAL.md` (run once, later).

Data: SUG-69 set — 3358 two-LLM-agree headlines; train ≤ 2026-06-30: 2959 · validation Jul–Oct 2026: 399. Device: cuda. 

| candidate | model | lr | best epoch | threshold | validation macro-F1 | params (M) | minutes |
|---|---|---|---|---|---|---|---|
| T1 | `intfloat/multilingual-e5-small` | 2e-05 | 3 | 0.0 | 0.525 | 117.7 | 1.5 |
| T1 | `intfloat/multilingual-e5-small` | 5e-05 | 4 | 0.0 | 0.610 | 117.7 | 1.4 |
| T2 | `FacebookAI/xlm-roberta-base` | 2e-05 | 4 | 0.7 | 0.610 | 278.1 | 16.2 |
| T2 | `FacebookAI/xlm-roberta-base` | 5e-05 | 4 | 0.7 | 0.638 | 278.1 | 13.5 |
| T3 | `sagorsarker/bangla-bert-base` | 2e-05 | 3 | 0.0 | 0.458 | 164.4 | 7.4 |
| T3 | `sagorsarker/bangla-bert-base` | 5e-05 | 4 | 0.3 | 0.468 | 164.4 | 5.1 |

Old n-gram model (SUG-69, shipped) validation macro-F1: see `ml/news_classifier/reports/REPORT.md`.

**Chosen:** T2 `FacebookAI/xlm-roberta-base`, lr 5e-05, 4 epoch(s), threshold 0.7 — refit on train + validation.

Export: ONNX int8 267.1 MB; int8 validation macro-F1 0.8162 (validation was in the refit, so this only checks the export); int8 = torch label on 96.7% of validation rows; 1.345 s per 40 headlines on this PC's CPU.
