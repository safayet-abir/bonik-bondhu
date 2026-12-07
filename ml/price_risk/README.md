# Price-risk model — model card ("model trained by us", SUG-67)

**What it answers:** for a food item in a Bangladesh division, starting in a given month, *how far can the price
move on the bad side, about 1 time in 10, over the next 1–6 months?* Bonik Bondhu uses the answer as the size of
two what-if scenarios — a food shop's purchase prices rising, and a rice farm's harvest price falling. Code still
calculates every money figure, and a what-if never changes the assessment result (DEC-30).

It is **not** a price forecast, not a credit score and not a default model.

## Data

| | |
|---|---|
| Prices | WFP *Bangladesh – Food Prices* via HDX — licence CC BY-IGO. Retail, BDT per kg/L. Rice (coarse), wheat flour, lentils (masur), palm oil × 8 divisions; median of the division's markets per month; 2004-01 … 2026-09. Frozen copy `data/wfp_food_prices_bgd.csv`, sha256 checked by the script |
| Inflation | World Bank `FP.CPI.TOTL.ZG` (CC BY 4.0), `data/wb_cpi_bgd.json`; only the **previous** year is used |
| Examples | 34,172 (start month × horizon 1–6 × series); a missing future price is dropped, never filled |

## Train / validation / test (by time, never random)

- **Test:** start month ≥ 2023-01 (7,001 rows). Training rows must end by 2022-12; rows that straddle are dropped (1,272) — checked by `assert`.
- **Choosing the method (v2):** rolling validation — for each year 2012…2022, fit only on rows that ended before that year, predict that year, pool the results. Rule written before running: among methods with 5–15% of cases beyond the bound, lowest pinball loss wins; otherwise closest to 10%.
- **Honest note:** v1 chose on 2021–22 only (a shock period) and its rise pick lost to fixed 15% on test. v2 was designed **after** v1's test was seen. Both reports are kept: `reports/REPORT_v1_2026-12-07.md`, `reports/REPORT.md`.

## Results on test (2023-01 … 2026-09)

| | fixed 15% (old app) | shipped method | pinball loss (lower = better) | cases beyond bound (target ≈ 10%) |
|---|---|---|---|---|
| **Rise** (shops) | 0.0173 · 3.1% beyond | gradient-boosting quantile model | **0.0148** (14% better) | 6.5% |
| **Fall** (rice farms) | 0.0163 · 1.6% beyond | history quantile by commodity × horizon | **0.0125** (23% better) | 6.6% |

N = 7,001 rows each; neighbouring rows share prices, so independent observations are fewer. For rice alone, the
fall bound was beyond in 1.6% of test cases — cautious, because 2023–26 was calm. All five methods' numbers,
by commodity and horizon: `reports/REPORT.md`.

## In the app

`backend/app/services/price_risk_service.py` reads `backend/app/data/price_risk_v1.json` (12 start months × 6
horizons per commodity and division, values as strings).

- Food/grocery shop → mean rise bound of the 4 items at 3 months, for the division of the profile's district (else national).
- Rice farm → rice fall bound from now until harvest (1–6 months).
- Anything else, or no/broken/out-of-range table, or data more than 6 months old → the old assumed 15%, labelled "assumption".
- The screen says where the % came from ("from our own trained model … data to September 2026").

## Re-train (when HDX adds months)

```powershell
cd ml\price_risk
py -3.14 -m venv .venv; .venv\Scripts\pip install -r requirements-train.txt
# put the new CSV in data\, update DATA_SHA256 in train.py on purpose
.venv\Scripts\python.exe -I train.py      # ~6–7 min on a laptop CPU; writes the table + reports\REPORT.md
```

Deterministic (`random_state=0`). Then run the backend tests (`tests/unit/test_price_risk.py` checks the committed table).

## Limits (say these out loud)

- Bounds, not forecasts; monthly data, not live prices; division level, not upazila.
- Before 2020 each division has about one market; Mymensingh and Rangpur start in 2020.
- Retail coarse rice stands in for the farm-gate paddy price.
- The test period was calmer than the past, so bounds were beyond in fewer than 10% of cases.
- Only 4 food items; other businesses and crops keep the assumed 15%.
