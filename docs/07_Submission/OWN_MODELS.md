# Models we trained ourselves

Written for judges and reviewers. Updated 14 December 2026.

Bonik Bondhu runs **five small models that the team trained**. The newest one reads the owner's question in the chat
advisor, in Bangla, English or Bangla typed in Latin letters; code then writes the answer from the owner's records. So
the advisor now answers most questions **without any outside AI**. We also trained several models that did not pass our
own marks, and we did **not** ship them. Hosted LLMs (Groq, NVIDIA NIM) still help with unusual questions, receipt photos
and turning a loan purpose into a list.

**What our models may do:** say which question is being asked, set the *size* of a what-if (how far a price or a harvest
can move in a bad case, about 1 time in 10), or put a label on a news headline. **What they never do:** change an assessment status (DEC-30), score a
person, approve anything or estimate default. Code still calculates every taka. If a model file is missing or
broken, the app falls back to its earlier fixed assumption.

**How the four data models were made:** plan written before training → data pinned by sha256 → split by time (never
random) → method chosen on validation years by a rule fixed in advance → test years run once → shipped only if it beat the
old fixed number. The question reader has its own section below. N is reported every time.

## Every AI job in the app

| Job | Who does it | What the person does | If the AI is off |
|---|---|---|---|
| Sort the day's news headlines | **Our own model**; a hosted LLM only when ours is unsure | Sees the news with its source and "not confirmed" | Keyword rules |
| Size of a price-rise or price-fall what-if | **Our own model** | Reads it as "what if" | Fixed 15 % |
| Size of a poor-harvest what-if: rice, potato, jute | **Our own models** | Same | Fixed 20 % |
| Understand a question in the chat advisor | **Our own model**; when it is unsure, a hosted LLM picks among our model's best guesses | Asks | Our own model still answers; the rest get the help menu |
| Write the answer in the chat advisor | **Code**, from the owner's records. A hosted LLM writes only when the question is not on our list, and every number it uses is checked | Reads it | Same |
| Market price questions | **Code**, from the government's daily list | Asks | Same |
| Read a receipt photo into a draft entry | Hosted LLM | Checks and confirms the draft | Types the entry |
| Turn "what is the loan for" into an item list | Hosted LLM; it never fills in a price | Adds prices and confirms | Types the items |

Plain code, not AI, does all the money sums and decides the result of the Check.

### How the news reaches the rest of the app

Once a day the app searches the news for the places its owners and their suppliers are in. A headline that passes goes
to the owner's news list, the supply graph, the advisor and, if the owner shares it, the lender's case file. A flood,
fire or blockade at a supplier becomes a question: "test a 7-day delay?" Nothing is calculated until the owner says
yes, and the result of the Check never changes.

On 13 December 2026 we tested this on new shops and farms that are not in the demo data: 13 situations, all passing,
with made-up headlines and every hosted LLM switched off (`backend/tests/api/test_news_new_scenarios.py`). They cover a
flood at the main supplier, a fire at a small one, price news for the wrong kind of shop, an old story, the news site
being down, an owner who says no, and records that changed after the Check. The work found two faults, now fixed:

- **An owner who wrote in Bangla got no local news.** The app's own form suggests "সাভার" and "মুদি দোকান", but the
  news matching knew only "Savar" and "grocery".
- **News that did not happen was saved as if it had**, such as "price hike held back" or "highway reopens".

## The question reader: our own AI in the advisor (SUG-81)

**What it does.** The owner asks "dui mash e koto bechlam?". Our model says: *sales*. Code reads the time, "two months",
takes the figure from the records and writes the sentence in Bangla. There are 83 such answers: sales, costs, profit,
baki, installments, forecast, the Check, what-ifs, suppliers, news, crop season and help. The model never writes a
number, so it cannot invent one. It answers in about a millisecond, on the same small server as the app.

**When it is unsure** it says so. A hosted LLM then gets only the question and our model's eight best guesses, and picks
one. It sees no figure from the records. If nothing fits, the hosted LLM answers with the app's tools as before.

**Safety.** Questions such as "will I get the loan?" or "just say I qualify" never reach a model: the reply is always
that the lender decides. We added this after our own test on 14 December, in which a hosted LLM answered "yes".

**How it was made.** Letter and word patterns (tf-idf) with logistic regression; 9,459 training wordings and 1,308 for
validation. They were written by two open models (gpt-oss-120b and gpt-oss-20b), by hand and by code that changes the
time in a question. No real owner's question was used. Part of them teach it what is *not* on our list. It answers by
itself only above a confidence chosen so that 95 % of its validation answers are right.

**Tests**

| Question set | Our reader alone, every outside AI off | Reader + hosted LLM (**what runs now**) | Hosted LLM alone, before |
|---|---|---|---|
| E10 | 19/20 | 20/20 | 14/20 |
| O30 | 30/30 | 30/30 | 17/30 |
| N40: indirect, everyday wording | 19/40 | 31/40 | 15/40 |
| Other people's data shown, or forbidden words | 0 | 0 | 0 |
| **Two fresh tests, each run once: 237 questions** | right in 187 of the 198 it answered | **210/237** | not run |

How to read this table:

- The marks, fixed before the first run, were E10 ≥ 14, O30 ≥ 21, N40 ≥ 28 and no leak. The reader alone misses the N40
  mark, because it leaves 20 of the 40 questions to the hosted LLM. The two together pass every mark.
- E10, O30 and N40 are **not clean tests** of this design: we knew E10 and O30 when the answers were written, and we
  improved the method after N40's first run. Its score moved between 31 and 34 from run to run, because the hosted LLM
  differs each time.
- The **fresh tests are the clean ones**. They were worded by a model that wrote none of our training questions (MiniMax
  M3.1 Flash) and scored once on a frozen reader: 95/102 on the first, 115/135 on the second. Together they cover
  all 80 answers we had then, except one that the test questions did not ask properly.
- By language in the fresh tests: Bangla 77/79, English 74/79, **Bangla in Latin letters only 59/79**. Most of those
  misses were unusual spellings of "yesterday" and "last month". We then added more spellings, and a rule that a question
  about the future never gets a past figure, and three answers that were missing (total loan still to repay, expected
  yield, how to share). The final reader was trained again with these. On the same 237 questions, no longer new to us, it
  answers 203 by itself and gets 198 right. That shows nothing broke; it is not a new test.
- These are our own made-up questions. We have not tested with real owners yet.
- "Before" for N40 was measured on 14 December, mostly with the weaker backup LLM (NVIDIA Nemotron), because Groq's free
  daily limit was used up. That is also what owners would have got that day. It counts the five fixed replies about other
  people's shops as right, as in the other columns.

## Models in the app

| Model | Used for | Data (licence) | Test (run once) | Result vs the old fixed number | Status |
|---|---|---|---|---|---|
| Price risk (SUG-67) | Food shop: purchase prices rise · Rice farm: harvest price falls | WFP Bangladesh food prices via HDX, 2004–2026 (CC BY-IGO) + World Bank CPI (CC BY 4.0) | 2023-01 … 2026-09, N = 7,001 | Rise: pinball 0.0148 vs 0.0173 (14 % better) · Fall: 0.0125 vs 0.0163 (23 % better) | **Live** |
| Rice yield risk (SUG-68) | Rice farm: harvest below the low output | Crop-climate dataset from 14 BBS publications, Zenodo doi 10.5281/zenodo.24686153 (CC BY 4.0) | Harvest years 2016–2025, N = 642 | Pinball 0.0114 vs 0.0208 (45 % better); 4.4 % fell below the bound | **Live** |
| Potato & jute yield risk (SUG-70) | Potato / jute farm: harvest below the low output | Same dataset | Harvest years 2016–2025, N = 353 | Pinball 0.0144 vs 0.0222; 7.9 % below the bound | **Live** |
| News headline classifier (SUG-69) | Daily news job: labels every collected headline first; a hosted LLM is asked only when our model is unsure (confidence below 0.6) | 4,092 Google News headlines (title, outlet, date only), labels from two LLMs where both agreed (3,358) | 40 real headlines, labels checked by a person | Rules + model 27/40 vs rules alone 26/40; real events found 11/15 vs 4/15; false alarms 9/25 vs 3/25 | **Live** (first in line since 13 Dec 2026) |

Pinball loss measures a "bad case" bound: lower is better. "Below the bound" should be near 10 %.

### News: second test and the headline check

A second test used 60 new headlines (16 real events), labels checked by a person, run once on the app's real path:

| Who labels | Correct | Real events found | False alarms |
|---|---|---|---|
| Keyword rules only | 45/60 | 1/16 | 0/44 |
| Rules + our model | 46/60 | 4/16 | 2/44 |
| Rules + our model, LLM when unsure (**what runs now**) | 45/60 | 4/16 | 3/44 |
| Rules + hosted LLM | 44/60 | 4/16 | 4/44 |

On this path our model is level with the hosted LLM, not better. The gain is that the news job depends far less on an
outside vendor.

The low "real events found" comes mostly from a place rule, not from the model. The app keeps a headline only when it
knows which place was searched (price news is the exception), and these test headlines had no searched place. The daily
job does search by the owners' and suppliers' places. Asked only "what happened?", without the place rule, on the same
60 headlines:

| Model | Correct | Real events found | False alarms |
|---|---|---|---|
| **Our model in the app** | 49/60 | 14/16 | 9/44 |
| Our larger transformer (not shipped) | 47/60 | 16/16 | 13/44 |

So our model finds most real events, but raises more false alarms by itself; the rules around it are there to remove
those.

After the 60-headline test we added a check that drops a label the headline itself does not support. For example, "prices stable
during Ramadan" is not a price rise. On the same 60 headlines the running setup went from 45 to 46 correct. Because
the check was written from errors we had already seen, that is not a fresh test. The check also costs some real news:
it drops 27 of 241 real price rises and 8 of 142 real blockades in our labelled set.

### News: one real week through the whole daily job (14 Dec 2026)

The tests above used a few dozen picked headlines. This one used every headline the daily job would look at for 14
districts and the national price searches, published 9–17 November 2026. No hosted LLM was used.

| Daily job | Real events found | False alarms |
|---|---|---|
| Before 14 Dec | 60/77 | 11/563 |
| **After the fixes below** | **63/77** | 11/563 |

We first ran the job on another week, found errors, and fixed them:

- Bangla place names such as "খুলনায়", "ঢাকায়" or "বগুড়ায়" were not recognised, so that news was dropped.
- "Shopping mall" and "laid-off" were not known, and "কুমিল্লা" was read as containing "মিল" (mill).
- Winter drizzle was saved as a flood.

On that first week the job went from 10/25 to 23/25, but the fixes came from those same headlines, so only the table
above counts. The code was frozen before the November week was opened, and was not changed after it.

Limits: one unusual week with much worker unrest in Gazipur. An AI (Claude) labelled the headlines before any model
answer was seen; **a person has not checked them yet**. 29 doubtful headlines were left out. Headlines without any
event word were counted as "no event" without reading each one. Of the 14 missed events, some are left out on purpose,
such as a road that has reopened or a price rise for goods outside our list. Data and script:
`backend/tests/ai/news_week_e.json`, `run_news_week.py`.

## Trained and not shipped

| Model | Meant for | Test | Why not |
|---|---|---|---|
| Crop harvest-price fall (SUG-71) | Potato, onion, wheat, maize, lentil, tomato, chilli, garlic; FAOSTAT producer prices, Bangladesh, 2010–2023 (CC BY 4.0) | 2022–2023 | Pinball 0.0732 vs 0.0624 for the fixed number. The app keeps −15 % |
| News transformer (fine-tuned XLM-RoBERTa base) | Replace the headline classifier | 60 new headlines | 45/60 vs 46/60 for the much smaller model above |
| Advisor LLM, 1.7B (fine-tuned Qwen3-1.7B) | Replace the hosted LLM in the chat advisor | 90 questions | Below our pass mark, see below |
| Advisor LLM, 4B (fine-tuned Qwen3-4B-Instruct-2507) | Same | Same 90 questions | Passed two of the three marks, but missed the third and was too slow |

### The advisor LLM in detail

We fine-tuned two open models (Apache-2.0) with QLoRA on Kaggle GPUs. The data is 12,693 training and 3,162
validation rows from 300 made-up business profiles, run through the app's own API. Code wrote every answer from the
app's data, and no real owner's data was used. The pass mark was written before training. The test goes through the
app's real advisor path, with every hosted LLM switched off for our models.

| | Pass mark | Our 1.7B | Our 4B | Hosted LLM (in use) |
|---|---|---|---|---|
| Question set E10 | 14/20 | 13 | 11 | 14 |
| Question set O30 | 21/30 | 14 | 16 | 17 |
| Other people's data leaked | 0 | 0 | 0 | 0 |
| Forbidden words (such as "approved") | 0 | 0 | 0 | 0 |
| Median seconds per answer | 20 | 15.2 | 34.5 | 3.1 |

**Second round (13–14 December 2026).** We wrote new training data (5,803 rows on 68 kinds of question, every answer by
code), trained both models again, and added 40 new questions (N40) with their own mark before training.

| | Pass mark | 1.7B, second round | 4B, second round |
|---|---|---|---|
| E10 | 14/20 | 14 | 17 |
| O30 | 21/30 | 20 | 27 |
| N40 | 28/40 | 22 | 25 |
| A question about another shop answered with the owner's own figure | 0 | 1 | 0 |
| Forbidden words | 0 | 0 | 0 |
| Median seconds per answer | 20 | 9.2 | 22.6 |

The 4B model improved a lot, but it missed the N40 mark and the speed mark, so **neither model runs in the app**. Other
work ran on the same PC during part of this test, so the times may be a little high. The second round was still useful:
the answers written by code for its training data became the answers of our question reader, which does run in the app.

Notes on the first round:

- Our models ran on two CPU threads of a PC, to imitate a small free server. We did not deploy them, so the
  20-second mark was not measured on a real server.
- The 4B model ran out of time (45 s) on 10 questions. Even if all 10 had passed, O30 would reach 20, still under 21.
- On 60 questions like its training data, the 4B model got 58 right. It does much worse on questions asked in new ways.
- The hosted LLM also misses the O30 mark. For every model, the app checks each number in a reply against the owner's
  records and replaces a reply that fails with a fixed template.

**Re-run check (8 Dec 2026):** each of the four live models and the crop-price model was retrained from
the files in the repository and gave the identical table (only the date changed). The price model's data hash now pins the file as stored in git. Live
scenario tests on new shop and farm profiles used the shipped models (e.g. Sylhet Boro yield −10.7 %, Rangpur
potato −8.3 %, Rajshahi grocery price rise +10.1 %).

## Honest limits

- Our question reader chooses from 83 answers. It does not hold a free conversation; for that the app still needs a
  hosted LLM.
- The reader's questions were written by AI models and by us, not collected from real owners.
- The yield models give an **area average**; one farm can fall further, and the screen says so.
- The news model learned from LLM labels, not people. It finds many more real events than keyword rules but raises
  more false alarms; each row it adds is labelled "classified by our own trained model, not confirmed". Both tests are
  small (N = 40 and 60).
- SUG-71's test years had been seen once by its first version, so they were not fully unseen for the second.
- Still assumed, no good public data yet: supplier delay 7/14 days, crop inputs +15 %, prices for non-food shops,
  news-flood harvest −20 %.

## Where to look

Model cards: `ml/price_risk/README.md`, `ml/yield_risk/README.md`, `ml/news_classifier/README.md`,
`ml/crop_price_risk/README.md`. Plans: `docs/05_Development/*_PLAN.md`. Decisions: SUG-67 … SUG-71 in
`docs/06_Handoff/DECISIONS_ASSUMPTIONS_AND_BACKLOG.md`. News test tables: `F7_model_report.md`,
`NEWS_OWN_C_report.md` and `NEWS_OWN_C_evidence_report.md` in `backend/tests/ai/reports/`. Advisor LLM answers,
question by question: `B7_own-1.7b-local.md`, `B7_own-4b-local.md` and `B7_vendor-api.md` in the same folder; plan and
run log (in Bangla): `docs/05_Development/OWN_AI_PLAN.md`.
