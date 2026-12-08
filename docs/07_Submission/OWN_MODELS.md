# Models we trained ourselves

Written for judges and reviewers. Besides the hosted LLMs (Groq, NVIDIA NIM, Gemini), Bonik Bondhu ships four small
models that the team trained on public Bangladesh data, and one that we tested and did **not** ship.

**What they may do:** set the *size* of a what-if (how far a price or a harvest can move in a bad case, about 1 time
in 10), or put a label on a news headline. **What they never do:** change an assessment status (DEC-30), score a
person, approve anything or estimate default. Code still calculates every taka. If a model file is missing or
broken, the app falls back to its earlier fixed assumption.

**How each was made:** plan written before training → data pinned by sha256 → split by time (never random) →
method chosen on validation years by a rule fixed in advance → test years run once → shipped only if it beat the
old fixed number. N is reported every time.

| Model | Used for | Data (licence) | Test (run once) | Result vs the old fixed number | Status |
|---|---|---|---|---|---|
| Price risk (SUG-67) | Food shop: purchase prices rise · Rice farm: harvest price falls | WFP Bangladesh food prices via HDX, 2004–2026 (CC BY-IGO) + World Bank CPI (CC BY 4.0) | 2023-01 … 2026-09, N = 7,001 | Rise: pinball 0.0148 vs 0.0173 (14 % better) · Fall: 0.0125 vs 0.0163 (23 % better) | **Live** |
| Rice yield risk (SUG-68) | Rice farm: harvest below the low output | Crop-climate dataset from 14 BBS publications, Zenodo doi 10.5281/zenodo.24686153 (CC BY 4.0) | Harvest years 2016–2025, N = 642 | Pinball 0.0114 vs 0.0208 (45 % better); 4.4 % fell below the bound | **Live** |
| Potato & jute yield risk (SUG-70) | Potato / jute farm: harvest below the low output | Same dataset | Harvest years 2016–2025, N = 353 | Pinball 0.0144 vs 0.0222; 7.9 % below the bound | **Live** |
| News headline classifier (SUG-69) | Daily news job when all LLM vendors are off or fail | 4,092 Google News headlines (title, outlet, date only), labels from two LLMs where both agreed (3,358) | 40 real headlines, labels checked by a person | Rules + model 27/40 vs rules alone 26/40; real events found 11/15 vs 4/15; false alarms 9/25 vs 3/25 | **Live** (fallback only) |
| Crop harvest-price fall (SUG-71) | Potato, onion, wheat, maize, lentil, tomato, chilli, garlic | FAOSTAT producer prices, Bangladesh, 2010–2023 (CC BY 4.0) | 2022–2023 | Pinball 0.0732 vs 0.0624 — **lost** | **Not shipped**; app keeps −15 % |

Pinball loss measures a "bad case" bound: lower is better. "Below the bound" should be near 10 %.

**Re-run check (8 Dec 2026):** every model was retrained from the files in the repository and gave the identical
shipped table (only the date changed). The price model's data hash now pins the file as stored in git. Live
scenario tests on new shop and farm profiles used the shipped models (e.g. Sylhet Boro yield −10.7 %, Rangpur
potato −8.3 %, Rajshahi grocery price rise +10.1 %).

## Honest limits

- The yield models give an **area average**; one farm can fall further, and the screen says so.
- The news model learned from LLM labels, not people. It finds many more real events than keyword rules but raises
  more false alarms; each row it adds is labelled "classified by our own trained model, not confirmed". N = 40 is small.
- SUG-71's test years had been seen once by its first version, so they were not fully unseen for the second.
- Still assumed, no good public data yet: supplier delay 7/14 days, crop inputs +15 %, prices for non-food shops,
  news-flood harvest −20 %.

## Where to look

Model cards: `ml/price_risk/README.md`, `ml/yield_risk/README.md`, `ml/news_classifier/README.md`,
`ml/crop_price_risk/README.md`. Plans: `docs/05_Development/*_PLAN.md`. Decisions: SUG-67 … SUG-71 in
`docs/06_Handoff/DECISIONS_ASSUMPTIONS_AND_BACKLOG.md`. News test table: `backend/tests/ai/reports/F7_model_report.md`.
