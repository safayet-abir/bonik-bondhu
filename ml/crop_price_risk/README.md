# Crop harvest-price-fall model — model card (SUG-71) — **tested, NOT shipped**

**Question:** for potato, onion, wheat, maize, lentil, tomato, green chilli and garlic farms, how far can the
harvest price fall in a bad case (about 1 in 10)? The app uses an assumed −15% for these crops (SUG-12).

**Result:** our model did **not** beat the assumed −15% on the test years, so the app keeps −15%. Nothing in
`backend/` reads this model.

| | |
|---|---|
| Data | FAO. 2026. FAOSTAT: Producer Prices — monthly farm-gate prices, Bangladesh, 8 crops, 2010–2023 (1,057 crop-months). Accessed 8 December 2026 from https://bulks-faostat.fao.org/production/ . Licence: CC-BY-4.0. `data/faostat_producer_prices_bgd.csv`, sha256 checked by `train.py` |
| Plan | `docs/05_Development/CROP_PRICE_RISK_MODEL_PLAN.md` (written before training; §6 = v2, written after v1's test) |
| Split | rolling validation 2017–2021 (choice by a fixed rule), test 2022–2023, measured once per version |

## v1 — price now → price at harvest (h = 1–6 months)

Report `reports/REPORT_v1_2026-12-08.md`. Gradient boosting chosen; test pinball 0.0567 vs fixed 0.0630. **Not
shipped**: the numbers include the yearly seasonal harvest fall (tomato from November −80%), but the app applies the
what-if to the farmer's own *harvest-time* low price — that would count the seasonal fall twice.

## v2 — harvest-month price vs the same month a year earlier

Report `reports/REPORT.md`. Gradient boosting chosen on validation (pinball 0.0761 vs fixed 0.1038 — in 2017–21
the fixed −15% was beaten 33% of the time). **Test 2022–23: pinball 0.0732 vs fixed 0.0624; 4.8% below the bound
vs fixed 12.2%** — the model was too cautious for two years of rising prices. Lost → **not shipped**. The test years
had been seen once in v1, so they were not fully unseen for v2; we did not try a v3 on them.

## Re-run

```
cd ml/crop_price_risk
..\price_risk\.venv\Scripts\python.exe -I prepare.py "<path>\Prices_E_All_Data_(Normalized).csv"
..\price_risk\.venv\Scripts\python.exe -I train.py v1     # reports/REPORT_v1_2026-12-08.md
..\price_risk\.venv\Scripts\python.exe -I train.py        # v2: reports/REPORT.md + reports/crop_price_risk_v2_not_shipped.json
```

What would change this: more recent farm-gate data (after 2023), or district-level prices.
