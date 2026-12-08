# News headline classifier — model card (SUG-69)

**What it does:** one headline (Bangla or English) → one of 8 event types or `none`. Used by the daily news job
only when the LLM vendors are off or fail. It labels news; it never changes an assessment status (DEC-30) and a
what-if runs only if the owner confirms it.

| | |
|---|---|
| Method | TF-IDF character n-grams (2–5, ≤ 20,000) + logistic regression (C = 4, balanced), "none" below 0.3 |
| Data | 4,092 Google News RSS headlines, Jan 2024 – Oct 2026 (headline, outlet, date only — no article text) |
| Labels | two LLMs (NVIDIA Nemotron, MiniMax) with the app's prompt `news_v1.txt`; only rows where both agree (3,358 = 82.8%) |
| Split | train ≤ Jun 2026 (2,959) · validation Jul–Oct 2026 (399) · test = 40 person-checked headlines, run once |
| Shipped file | `backend/app/data/news_model_v1.json`, read by `backend/app/ai/news_model.py` (pure Python, no scikit-learn) |

## Results on the 40 person-checked headlines (N is small)

| | correct | real events found /15 | false alarms /25 |
|---|---|---|---|
| Keyword rules (before) | 26 | 4 | 3 |
| Our model alone | 23 | 13 | 15 |
| **Rules + our model, as shipped** | **27** | **11** | **9** |
| LLM + rules (when vendors work) | 32 | 14 | 7 |

Honest reading: it finds far more real events than the rules, but raises more false alarms. Each such row is shown
as "classified by our own trained model, not confirmed". It learned from LLM labels, not from people.

## Re-run

```
cd ml/news_classifier
..\..\backend\.venv\Scripts\python.exe -I collect.py          # headlines (slow, polite)
..\..\backend\.venv\Scripts\python.exe -I label.py sample
..\..\backend\.venv\Scripts\python.exe -I label.py label nvidia minimax   # needs keys in backend/.env
..\price_risk\.venv\Scripts\python.exe -I train.py             # writes the JSON + reports/REPORT.md
cd ../../backend; python tests/ai/run_f7_model.py              # production-path check
```

`data/raw/` is not in git; `data/headlines.csv` and the label files are pinned by sha256 in the report.
Limits: 40-headline test; small classes (market eviction 20 rows, market fire 34); no place names learned —
places come from word lists.
