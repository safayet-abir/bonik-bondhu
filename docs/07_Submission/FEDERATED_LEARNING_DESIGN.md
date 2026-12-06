# Federated learning — design only (challenge prompt 4)

**Status: not built. No code, no model, no data collected.** This page describes how Bonik Bondhu could learn
across lenders later without pooling anyone's records. Everything that runs today is deterministic code
(see the "what is real" table in `docs/06_Handoff/HACKATHON_DEMO_AND_HANDOFF.md` §2).

## 1. What would be learned — and what never

| Would learn | Never |
|---|---|
| A better **weekly cash-flow forecast** for small shops (today: average and weakest of the last 8 weeks) | A credit score, a probability of default, or an approve/decline signal — the lender decides (hard boundary) |
| Seasonal patterns, e.g. Eid weeks for clothing shops, harvest months for farms | Anything about a named person; supplier names; NID or applicant details |

The learned forecast would only ever **replace the "low / expected" weekly numbers** that the affordability check
already uses, and only after it beats today's rule on held-out weeks. The check itself stays code.

## 2. Who holds the data

- Each **lender organisation** (bank, MFI, samity) that runs a Bonik Bondhu node keeps its own owners' consented
  records. Owners on the public app are one more participant, run by us.
- Raw entries never leave a participant. Only model updates do.

## 3. One training round

1. The coordinator (Bonik Bondhu) sends the current forecast model to each participant.
2. Each participant trains a few steps on its own owners' weekly series (only owners who ticked
   "help improve the forecast" — a separate, revocable consent, off by default).
3. Each participant clips its update and adds noise (**differential privacy**), then sends it through
   **secure aggregation**, so the coordinator sees only the sum, never one lender's update.
4. The coordinator averages (FedAvg), tests the new model on each participant's held-out weeks (they report the
   error only), and keeps it only if it beats the current rule everywhere.

## 4. Why federated here

- Lenders will not pool borrower records with competitors, and should not.
- A samity with 40 members cannot train a model alone; together they can, without sharing members.
- Bangladesh data law and lender policy need review first (GAP-10, legal review) — this is a precondition.

## 5. Risks and how they are handled

| Risk | Handling |
|---|---|
| Model updates leak a person's data | Clipping + differential privacy + secure aggregation; minimum participants per round |
| A participant sends a poisoned update | Robust aggregation (median / trimmed mean); per-round validation; drop outliers |
| The model is worse for small or rural shops | Report error per group (shop type, district, farm vs shop); ship only if no group gets worse |
| "AI decided my loan" | The output is a forecast line with the "Estimate" label; status rules and the lender decision do not change |

## 6. What it would take

Legal review; at least 3 lender participants; a federated-learning framework (e.g. Flower) behind the existing
forecast interface; a measured comparison against today's rule before any switch. Until then the forecast stays
the tested weekly baseline.
