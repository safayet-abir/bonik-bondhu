# Yield-risk model — model card ("model trained by us", SUG-68)

**What it answers:** for a rice season (Aus, Aman, Boro) in a Bangladesh area, *how far below normal does the
area's average harvest fall in a bad year, about 1 year in 10?* Bonik Bondhu uses the answer as the size of the
rice farm's "harvest below your low output" what-if. Code still calculates every money figure, and a what-if
never changes the assessment result (DEC-30). It is an **area average** — a single farm can fall further, and the
screen says so. Not a credit score, not a default model, not a weather forecast.

Plan written before training: `docs/05_Development/YIELD_RISK_MODEL_PLAN.md`. Report: `reports/REPORT.md`.

## Data

| | |
|---|---|
| Source | Ifty, Ifaz & Shikder (2026), *A Multi-Decadal Subnational Crop-Climate Dataset for Machine Learning-Based Yield Prediction in Bangladesh*, Zenodo, doi [10.5281/zenodo.24686153](https://doi.org/10.5281/zenodo.24686153), v1.0, **CC BY 4.0** — extracted from 14 Bangladesh Bureau of Statistics publications, every value with its source page (`data/SOURCE_README.md`) |
| Used | `data/crops_former_district.csv` — rice yield per acre, 23 former districts (BBS regions), harvest years 1983–2025; areas under 1,000 acres skipped. `data/crops_district.csv` (64 districts, 2006–2025) only for an extra check. `data/districts.csv` — district → former district → division |
| Pinned | sha256 of each file in `train.py`; they match the dataset's own `checksums_sha256.txt` |

## Target, split, choice

- **Normal** = straight-line trend of the previous 8 harvest years (≥ 6 present) — past only.
  **Target** = yield / normal − 1. **Bound** = 10th percentile. 2,424 rows (harvest years 1989–2025).
- **Test:** harvest years 2016–2025 (642 rows), fitted on years ≤ 2015 (`assert`: no test year in training).
- **Choice:** rolling validation — each year 2005–2015 predicted by a model fitted only on earlier years.
  Rule written before running: among methods with 5–15% of cases below the bound, lowest pinball loss wins.

## Results

| method | validation pinball / below bound | **test pinball / below bound** | mean test bound |
|---|---|---|---|
| B0 fixed −20% (old app) | 0.0220 / 2.1% | 0.0208 / 0.2% | −20.0% |
| B1 history by season | 0.0173 / 6.0% | 0.0139 / 3.4% | −11.9% |
| B2 history by season + area | 0.0188 / 10.6% | 0.0142 / 3.0% | −12.4% |
| **M1 gradient-boosting quantile (shipped)** | **0.0158 / 9.7%** | **0.0114 / 4.4%** | −9.4% |
| M2 M1 + calibration | 0.0172 / 4.5% | 0.0118 / 3.3% | −10.0% |

The shipped model is the best on validation **and** on test (pinball 45% lower than fixed −20%).
**Extra check:** against the 64 districts' own yields in 2016–2025 (1,707 rows, smaller areas than it was trained
on), 9.4% fell below the shipped bound — close to the 10% aim; fixed −20% was crossed by 1.1%.

What it learned matches the ground: Sylhet's Boro (haor flash floods) −10.7%; Dhaka's irrigated Boro −2.9%;
Aus is the riskiest season (−5.8% … −26%).

## In the app

`backend/app/services/yield_risk_service.py` reads `backend/app/data/yield_risk_v1.json`.
Rice (crop name has rice / paddy / dhan / ধান / চাল) in Aus/Aman/Boro → the learned % for the former district of
the profile's district (`services/bd_geo.py`), else national. Other crops or seasons, no/broken/out-of-range table,
or a harvest more than 2 years after the data ends → the old assumed 20%, labelled "assumption". A **news flood**
proposal keeps its own assumed 20% — a known flood is not a typical bad year.

## Re-train

```powershell
cd ml\yield_risk
..\price_risk\.venv\Scripts\python.exe -I train.py   # same packages as ml/price_risk/requirements-train.txt; ~2 min
```

Deterministic (`random_state=0`). New data: replace the CSVs, update `SHA` in `train.py` on purpose.

## Limits (say these out loud)

- Area averages from official statistics; one farm can fall further. No farm-level yield data was available.
- Yearly data; no weather or flood forecast inside.
- Former districts (23), not upazilas. Rice only.
- Test years (2016–2025) were calmer than the 1980s–90s: 4.4% of test cases fell below the bound (aim 10%).

## Potato and jute (SUG-70, 8 Dec 2026)

Same data, rules and code (`train.py crops`), a **separate** model so the rice table never changes. Plan written
before training: `docs/05_Development/YIELD_RISK_OTHER_CROPS_PLAN.md`; report `reports/REPORT_crops.md`;
table `backend/app/data/yield_risk_crops_v1.json`.

| Test 2016–2025 (N = 353) | pinball loss | below bound (target ≈ 10%) |
|---|---|---|
| fixed −20% (old app) | 0.0222 | 1.1% |
| **gradient boosting (shipped)** | **0.0144** (35% better) | 7.9% (potato 4.8%, jute 12.3%) |

64-district check: 14.0% below the bound (N = 900) — smaller areas swing more. In the app: a crop name with the
whole word potato / alu / আলু or jute / pat / পাট, any season → the area's figure; anything else → assumed 20%.
