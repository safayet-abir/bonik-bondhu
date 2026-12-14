# Deck notes — mapped to the judging criteria

Written for the team presenting Bonik Bondhu. One slide per criterion, in this order. Weights are from Plan Ultra §1.
Live app: https://bonik-bondhu.onrender.com (open it 2–3 minutes early; the free host sleeps). Run `reset-demo`
within the hour before. All people and lenders shown are DEMO (fictional).

Pitch line: *"Loans that move with your money — checked against cash flow, explained in Bangla, shared with proof
instead of paperwork."* Never say "reduces defaults", "approved", "eligible", "credit score", "live prices",
"real-time news".

## 1. Innovation and problem clarity (25)

- **Say:** shop owners and farmers borrow without anyone checking whether each installment fits their own cash —
  weekly sales for a shop, one harvest for a farmer. Private credit is 34.5 % of GDP (World Bank, 2025).
- **Show:** landing slider turning red; Nasima's request "Ready for lender review" with 12 dates checked.
- **Proof:** clip `seg3a`; golden case D1 (12 weekly dates, lowest balance after a payment Tk 21,626.22).

## 2. Feasibility and working execution (25–30)

- **Say:** it is live, and every money figure comes from tested code.
- **Show:** Fit Finder suggesting schedules that fit; farm repayment after harvest (Rokeya); lender case with
  SHA-256 fingerprint.
- **Proof:** 330 backend tests, 12 browser walkthroughs, golden numbers D1–D4 matched to the paisa; live tests
  re-run on 6 Dec (news, supply graph, lender flow, benchmark proofs).

## 3. Business potential and thoughtful AI (20–25)

- **Say:** AI reads, drafts and explains; code calculates every taka; the owner confirms. Everything works with AI off.
- **Show:** receipt photo → draft → owner saves; Bangla advisor answer with "numbers checked against your
  records"; news labelled "AI-classified — not confirmed".
- **Proof:** receipts 19/20 amounts on 20 **synthetic** receipts (Groq, the live first choice; NVIDIA backup
  16/20); the advisor reads questions with **our own model** and code writes the answer: 210/237 on two
  fresh tests (14 Dec; Bangla 77/79), and 19/20 and 29/30 on two older sets with every outside AI off. The questions are
  ours, not real owners'. Outside AI (Groq → NVIDIA) helps when our model is unsure; the app still works with it off.
  News headlines: 32/40 with rules + AI vs 26/40 with keyword rules alone (40 real headlines, gold labels
  checked by a person, Groq; `backend/tests/ai/reports/F7_report.md`).
- **Models we trained ourselves** (`OWN_MODELS.md`): price risk (test N 7,001: 14 % / 23 % better than the
  fixed 15 %), rice yield risk (N 642: 45 % better than fixed −20 %), potato & jute yield risk (N 353), and a
  news classifier (one whole week: 63 of 77 real events, 11 false alarms in 563 headlines; labels by AI, not yet checked by
  a person), and the question reader above. None of them changes the result of the Check. One more (crop price fall) lost to the fixed −15 % on test, so we did **not** ship it — say so.

## 4. Scalability and originality (15)

- **Say:** risk traced through the owner's own supply graph; proof to a lender without handing over the ledger.
- **Show:** Rahim Store → Kaliakair 65 % → "stops 7 days" → shortfall date; lender's yes/no benchmark answers
  with a Merkle root.
- **Name it right:** a supply graph of one business (not a cross-business network); a hash **commitment**
  (not zero-knowledge). Next step for learning across lenders: `FEDERATED_LEARNING_DESIGN.md` (design only).

## 5. Responsible and inclusive AI (15)

- **Say:** Bangla first; consent per section with 7/14/30 days and revoke; suppliers shown as Supplier 1/2/3;
  NID masked and shared only by consent; "How was this calculated?" on numbers; no score, no approval.
- **Show:** owner Sharing page with revoke; lender "access revoked".
- **Proof:** axe 0 accessibility violations on the tested screens; 1,058 interface texts in both languages.

## Close

Pilot ask: 2–3 lenders (one samity/MFI, one bank), 30–50 owners. KPIs are **targets**: time to a lender-ready case,
share of installment dates covered by the owner's own cash, days to a lender decision. "The lender decides."
