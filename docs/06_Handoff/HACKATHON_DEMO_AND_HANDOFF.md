# HACKATHON DEMO AND HANDOFF — Bonik Bondhu MVP

**Document ID:** BB-DOC-13 · **Version:** 1.0 (12 Nov 2026)
**Honesty rules for every demo** `[SRC: S5 "Three rules"; S1 §13]`: show only numbers the running system calculates; label everything ("DEMO", "Estimate", "What-if", "Your proposal — not a lender offer"); a working text demo beats a broken voice demo.

---

## 1. Demo goal

Show one honest, working journey: **Registration → Financial entry → Forecast → Financing assessment → Risk explanation → Authorised lender review** `[SRC: MP §15 File 13]` — once for a shop owner and once for a crop farmer, ending with a lender review that the owner controls.

## 2. What is real, what is simulated, what is not built

Fill the "Status on demo day" column only with what the team has verified in P7. Do not claim a row that fails.

| Item | Planned status | Status on demo day |
|---|---|---|
| Register / login / logout / lockout | Working | ✔ local 15 Nov (AT/SEC tests, E2E-1, E2E-4) · deployed ✔ |
| Multi-profile (shop + farm under one user) | Working | ✔ local (P2–P4 walkthroughs) · deployed ✔ |
| Ledger with S1 accounting rules (12 types) | Working, golden-tested | ✔ local (E1 golden, E2E-1 summary) · deployed ✔ |
| Summary, forecast baseline | Working (estimate, not validated on BD data) | ✔ local (D1 golden, E2E-1) · deployed ✔ |
| Funding gap, due-date check, crop check, statuses | Working, golden-tested | ✔ local (D1–D4 golden via API) · deployed ✔ |
| Supplier concentration + delay/price scenarios | Working; severities are **assumptions** | ✔ local (D1/D3 golden, E2E-1 Risks tab) · deployed ✔ |
| Supply graph (Plan Ultra F4) | Working: one business's own suppliers → areas / goods → news, share of purchases per node; shop what-if reuses the supplier-delay scenario (what-if only). **Not** a network across businesses, no graph learning | ✔ local (unit + API tests, golden D1 delay reproduced, `e2e/f4-graph.mjs`) · deployed ✔ 17 Nov (f4-graph on live) |
| Repayment Fit Finder (F1) | Working: a **search** over weekly / monthly / single schedules through the same tested check; up to 3 options, or "none fits". Still "your proposal — not a lender offer" | ✔ local · deployed ✔ |
| Economy context (F2, SUG-58) | Working: World Bank Open Data, yearly Bangladesh figures with year and source; committed fallback copy. **Not live prices**; never changes the result | ✔ local · deployed ✔ |
| Applicant details (F5, SUG-63) | Working: asked at sharing time, NID masked, shared only by consent; "declared by the owner — not verified" | ✔ local (f5-applicant) · deployed ✔ |
| Benchmark proofs (F6, SUG-64) | Working: lender's yes/no questions answered by code + Merkle **commitment** over the entries; no ledger shared. **Not zero-knowledge** | ✔ local + live 6 Dec (f6-benchmark) |
| News signals | Working rule matching on a **curated** list + a daily automatic news search (labelled "collected automatically — not checked by a person", SUG-45); when AI is on, an LLM cross-checks English and Bangla headlines and AI-found rows say "AI-classified — not confirmed" (F7, SUG-65; measured on 40 real headlines, gold labels checked by a person: 32/40 vs rules 26/40, see `backend/tests/ai/reports/F7_report.md`); DEMO events **fictional** | ✔ local · deployed ✔. One whole unseen week (14 Dec): 63/77 real events, 11 false alarms in 563 headlines, labels by AI and not yet checked by a person |
| Government market prices (SUG-77/78) | Working: the Department of Agricultural Marketing's public daily list, with its own date and district; a crop next to the owner's planned price. Display only: never fills a price, never changes a result. **Not live prices**; not checked by us; no written permission from the department yet | ✔ local + ✔ live 14 Dec (`e2e/market-prices.mjs`) |
| Consent, snapshot hash, lender review, revoke/expiry | Working | ✔ local (E2E-3 = p5 walkthrough, SEC-08..13) · deployed ✔ |
| Lender desk, questions and answers, meeting, "own terms", checklist, one page to print for the committee (SUG-75/76/83) | Working. "Own terms" run the same tested check on the shared copy only; not an offer. No SMS or email is sent | ✔ local + ✔ live 13 Dec (lender-talk, lender-terms, lender-login) |
| Receipt photo → draft → confirm | Working if AI on; accuracy = measured E2 numbers only | ✔ local + ✔ live (p6-ai-on). Live order Groq → NVIDIA → Gemini (Gemini answers 400 from the Render region). E2 on **20 synthetic receipts**: Gemini 19/20 fully correct after tuning on the same set; Groq Qwen 19/20 amounts; NVIDIA 16/20 amounts — no real receipts measured |
| Purpose text → item list | Working if AI on | ✔ local + ✔ live (Groq; NVIDIA checked live as fallback) |
| Advisor (bn/en/Banglish) | Working with AI on or off: our own question reader + answers written by code (SUG-81); a hosted LLM only for what the reader is unsure of | ✔ local. 14 Dec: E10 20/20, O30 30/30, N40 31/40; two fresh tests 210/237; with every hosted LLM off 19/20, 30/30, 19/40. 0 forbidden phrases, 0 leaks. Questions are ours, not real owners' |
| Demo users, lender organisations, news events | **Simulated (DEMO)** | — |
| Voice, statements import, Monte Carlo, optimizer, Business Health card, GNN, ZK proof, poultry/fish/cattle, Buy/Sell | **Not built** (backlog) — mention only as roadmap | — |

### What not to say `[SRC: S1 §13.1; MP §17]`
- "We reduce defaults" / "probability of default" / "credit score" / "approved" / "eligible".
- "Live prices", "real-time news", "we know all suppliers".
- "Bank partner", "Bangladesh Bank integration", "CIB check".
- Any accuracy number not measured and reported with N.

---

## 3. Before the demo (setup, T-60 minutes)

1. Deployed URL `/api/v1/health` → `{"status":"ok","db":"ok"}`.
2. `python -m app.cli reset-demo` (fresh relative dates) with `DEMO_PASSWORD` set.
3. Log in once as each demo account (below) to confirm.
4. Decide AI mode: if the provider check fails, set `LLM_PROVIDER=none` and use fallback lines (§7).
5. Open two browsers: **A** = phone-size (owner), **B** = desktop (lender).
6. Play backup recording file locally ready (P7-T07).

Demo accounts (fictional; password = `DEMO_PASSWORD`, never shown on screen):

| Account | Phone | Role | Data |
|---|---|---|---|
| Rahim Uddin (DEMO) | 01900000001 | owner | Rahim Store (shop, D1) + Rahim Rice Farm (farm, D3) |
| Karim Mia (DEMO) | 01900000002 | owner | Karim Variety Store (D2) |
| Selina Akter (DEMO) | 01900000004 | owner | Selina Tailoring (D4) |
| Nasrin Officer (DEMO) | 01900000101 | lender | DEMO Bank Ltd (fictional) |
| Other-Org Officer (DEMO) | 01900000103 | lender | DEMO MFI (fictional) — for isolation proof |

---

## 4. Shop-owner demo (≈ 4 minutes)

| Time | Browser | Action | What the audience sees | Say |
|---|---|---|---|---|
| 0:00 | A | Register a **new** account (name, phone, email, password) | Only 4 fields; note "number not verified yet" | "Registration is deliberately simple." |
| 0:20 | A | Create shop profile → Path A → add cash sale 8,500 + rent 1,500 | Saved; home shows today in/out | "Records first, no loan form needed." |
| 0:40 | A | Logout → login as **Rahim (DEMO)** → Rahim Store | DEMO badge; 8 weeks of weekly records | "This is fictional demo data." |
| 0:55 | A | Money summary (last 8 weeks) | Sales vs operating cash; loan not counted as income | "Accounting rules are enforced in code." |
| 1:10 | A | Forecast | Weekly net low 25,000 / expected 32,312.50; "estimate" label | "A simple estimate from recent weeks, not a guarantee." |
| 1:30 | A | Financing → open DEMO request → step 5 → Check | Status **Ready for lender review**; "not a loan approval" | "Funding gap 1,50,000; he asked 2,00,000 — the app asks why, without accusing." |
| 2:00 | A | How-calculated tab | Formula, inputs, sources | "Every number is explainable." |
| 2:15 | A | Risks tab | 65% Supplier A; 7-day delay → shortfall on day 7 (Tk 9,376.90 below reserve); "what-if only" | "Supplier dependency becomes a concrete date-level risk." |
| 2:35 | A | News tab → DEMO road blockade → Test this risk | Single-source, DEMO label; scenario computed; status unchanged | "News suggests a test; it never judges the borrower." |
| 2:55 | A | (optional, AI on) Advisor: "আগামী সপ্তাহে কিস্তি কত?" | Grounded Bangla answer | "Our own AI reads the question; code writes the answer, so it cannot invent numbers." |
| 3:15 | A | Sharing → show share code | Code + explanation | Hand over to lender part (§6). |

## 5. Farmer demo (≈ 2.5 minutes)

| Time | Browser | Action | What they see | Say |
|---|---|---|---|---|
| 0:00 | A | Switch profile → Rahim Rice Farm | Same user, separate data | "One person, two businesses, no mixing." |
| 0:15 | A | Season: Boro, 150 decimal = 1.5 acres | Unit conversion | "Farmers use their own land units; bigha needs the local value." |
| 0:35 | A | Season summary | Income range 75,600 / 1,05,600 / 1,31,250; break-even 19.70; loan-cover 19.78 Tk/kg | "Owner estimates, clearly labelled." |
| 1:00 | A | Financing → assessment | Single payment after harvest; Ready for lender review | "Repayment follows the harvest in this proposal." |
| 1:25 | A | Risks: yield −20% still covered (+7,080); inputs +15% → pre-harvest shortfall 1,275 | Flags | "Shows a cash crunch before harvest, not just at repayment." |
| 1:50 | A | News: DEMO Dhamrai flood → test | Yield scenario | "Weather-related risk only where an event is recorded." |

Optional contrast (30 s): log in as Karim (D2) → **These terms may cause a cash shortfall** on day 7; or Selina (D4) → **More information needed** with checklist. "The app says no or not-yet honestly."

## 6. Lender part (≈ 1.5 minutes)

| Browser | Action | Shows |
|---|---|---|
| B | Login Nasrin (DEMO) → Request access with Rahim Store code, 5 sections | Generic "if valid" confirmation |
| A | Rahim → Sharing → approve 5 sections, 14 days | Snapshot hash |
| B | Open case | Only approved sections; Supplier 1/2/3 (no names); CIB notice; scenarios labelled what-if |
| B | Request info: "Please share supplier quotation" | — |
| A | Owner sees the request | — |
| B | Record decision "refer" + reason | Banner: demo decision by lender; Bonik Bondhu does not issue loans |
| A | Revoke | — |
| B | Refresh case | "Access revoked" |
| (opt.) | Login other-org officer → case invisible | Isolation |

---

## 7. If something breaks (fallbacks) `[SRC: S5 fallback table]`

| Not working | Show instead | Say |
|---|---|---|
| AI provider | `LLM_PROVIDER=none`: manual entry; our own question reader still answers in the advisor | "AI is optional; the core works without it." |
| News tab | Skip; show supplier scenario only | "News signals come from a small curated list." |
| Deployment | Local run with same seed, or backup recording | "This is a recording of the same build." |
| Lender browser | Show case file via owner's shared snapshot hash + recording | — |

---

## 8. Self-guided path for judges

1. Open the URL → choose language.
2. Log in as Rahim (DEMO) (credentials given privately by the team).
3. Rahim Store → Forecast → Financing → open request → Check → read the three tabs.
4. Switch to Rahim Rice Farm → Season summary → Financing → Check.
5. Log in as Nasrin (DEMO) → Cases → open the case Rahim shared (team pre-approves one consent before judging).
Every screen carries DEMO labels; nothing here represents a real borrower or lender.

---

## 9. Developer handoff checklist

- [ ] Repo README points to this blueprint; TRD §7 local setup works on a clean machine
- [ ] `.env.example` complete; secrets documented (not committed)
- [ ] SUG register outcomes recorded (P0-T01)
- [ ] Migrations reproducible from zero; `seed-demo`/`reset-demo` work
- [ ] Golden tests + SEC tests + DB constraint tests green in CI
- [ ] `reference_calculations.py` and engine agree (golden test)
- [ ] Curated news CSV with source URLs and curator names committed
- [ ] E2/E10 measured results file committed (with N and date)
- [ ] Known limitations (Decisions §6) and backlog (Decisions §7) reviewed
- [ ] Deployment notes: host, env vars, how to rotate keys, how to reset demo
- [ ] Admin CLI usage documented (`create-lender`, `reset-password`, `seed-demo`, `reset-demo`, `import-news`)

## 10. Final demo readiness checklist

- [ ] `/health` OK on deployed URL with HTTPS
- [ ] `reset-demo` run within the last hour
- [ ] All demo logins tested
- [ ] D1–D4 statuses match Testing §4
- [ ] DEMO badges visible on every demo profile, lender and news item
- [ ] AI mode decided (on/off) and the matching script lines rehearsed
- [ ] No API keys visible in screens, terminals or recordings
- [ ] "What is real" table (§2) filled honestly
- [ ] Backup recording available offline
- [ ] Timer rehearsal ≤ 8 minutes total (shop + farm + lender)
- [ ] One team member assigned to answer "what is not built yet" using backlog IDs


## F5 applicant details ? implementation, 18 Nov 2026

Owner Sharing has a three-step optional identity form with a completeness bar.
NID and date of birth stay masked outside the explicitly approved snapshot.
The lender case shows the owner-declared, unverified identity section only with
consent. This is not NID verification, KYC certification or a lending decision.
NID is stored as text without separate field encryption. Demo data is fictional.
See [`docs/archive/F5_RECOVERY.md`](../archive/F5_RECOVERY.md) for release gates and the migration-compatible recovery path.
Live release status is recorded separately; implementation alone is not proof
of deployment. No extra farmer types, bank onboarding or F6/F7 were added.
