# News headline classifier — report (SUG-69)

Plan written before training: `docs/05_Development/NEWS_CLASSIFIER_MODEL_PLAN.md`.

## Data

- Headlines: 4092 distinct (Google News RSS, Jan 2024 – Oct 2026, ≤ 3 per query and month).
- Labelled by both LLMs: 4054; **same label from both: 3358 (82.8%)** — only these are used. Labellers: NVIDIA `nemotron-3.5-lightning-30b-a3b` and `minimaxai/minimax-m3.1-flash` (both via NVIDIA NIM, different model families), prompt `news_v1.txt`.
- Check by `Groq qwen/qwen3.8-27b` (partial run, stopped by its free daily quota): on 1236 of the used rows it gave the same label 1178 times; on the 262 event rows, 218 times.
- Check by `Groq gpt-oss-120b` (partial run, stopped by its free daily quota): on 1023 of the used rows it gave the same label 955 times; on the 216 event rows, 165 times.
- Train (≤ 2026-06-30): 2959 · validation (Jul–Oct 2026): 399 · test: 40 person-checked (29 Nov – 6 Dec 2026).
- sha256: headlines.csv `d12db67c401cf5b9…`, labels_nvidia.jsonl `ac8ee6491582e274…`, labels_minimax.jsonl `ce38992d03351a1d…`, labels_qwen.jsonl `7516ae89708fe938…`, labels_groq.jsonl `f89ffeecc1e6241a…`

| class | train | validation |
|---|---|---|
| flood_waterlogging | 103 | 22 |
| market_fire | 29 | 5 |
| hartal_road_blockade | 110 | 32 |
| disease_outbreak | 30 | 10 |
| price_shock | 210 | 31 |
| policy_change | 63 | 10 |
| factory_closure_layoffs | 46 | 15 |
| market_eviction_relocation | 17 | 3 |
| none | 2351 | 271 |

## Choice on validation (macro-F1 over event classes present)

| method | best setting | macro-F1 |
|---|---|---|
| m1 | C=4, threshold=0.3 | 0.722 |
| m2 | C=1, threshold=0.0 | 0.716 |
| m3 | alpha=0.1, threshold=0.0 | 0.620 |

Chosen: **m1**, C=4, threshold=0.3; refit on train + validation.

## Test — 40 person-checked headlines, run once

| method | correct | English | Bangla | events found | false alarms | wrong type |
|---|---|---|---|---|---|---|
| Keyword rules (app today, AI off) | 26/40 | 15/20 | 11/20 | 4/15 | 3/25 | — |
| LLM only (conf >= 0.6) | 31/40 | 16/20 | 15/20 | 14/15 | 8/25 | — |
| LLM + rules as shipped | 32/40 | 15/20 | 17/20 | 14/15 | 7/25 | — |
| **Our model (no internet AI)** | **23/40** | 9/20 | 14/20 | 13/15 | 15/25 | 1 |

N = 40 is small: it measures behaviour, not accuracy in general. The model learned from LLM labels; the test labels are a person's.

| id | gold | our model | p | headline |
|---|---|---|---|---|
| e01 | none | none | 0.60 | 3 of a family burnt in Savar gas leak fire |
| e02 | none | market_fire ✗ | 0.43 | Two parked buses set on fire in Savar |
| e03 | none | none | 0.83 | Savar hospital ordered to suspend all operations after child's death in OT |
| e04 | none | none | 0.79 | Inauguration of Kaliakair Sub-Branch of Citizens Bank |
| e05 | market_fire | market_fire | 0.44 | Youth injured in Sylhet market fire dies |
| e06 | market_fire | none ✗ | 0.43 | Fire breaks out at Sylhet's Al-Hamra Shopping City |
| e07 | market_fire | market_fire | 0.94 | Fire destroys 10 shops at Lohagara market |
| e08 | none | factory_closure_layoffs ✗ | 0.62 | Nine workers burnt in boiler explosion, fire at Gazipur garment factory |
| e09 | factory_closure_layoffs | factory_closure_layoffs | 0.95 | 93 workers laid off from two garment factories in Gazipur |
| e10 | none | none | 0.48 | Parked car catches fire in Gazipur |
| e11 | none | price_shock ✗ | 0.73 | Bangladesh faces import cost risks as global rice prices hit near-two-year high |
| e12 | none | price_shock ✗ | 0.62 | Oil prices fall as record US output eases Gulf supply fears |
| e13 | none | price_shock ✗ | 0.67 | Soybean oil price hike held back after talks with importers: Minister |
| e14 | none | price_shock ✗ | 0.81 | Veggie prices up despite winter supply |
| e15 | none | price_shock ✗ | 0.71 | Winter vegetables arrive in markets, but prices remain high |
| e16 | none | price_shock ✗ | 0.43 | Jamaat blasts govt for repeated energy price hikes |
| e17 | hartal_road_blockade | hartal_road_blockade | 0.93 | Banned Awami League's blockade on Dhaka-Ctg highway in Cumilla leads to vandalism, arson |
| e18 | hartal_road_blockade | hartal_road_blockade | 0.86 | Munshiganj highway blocked with felled trees, police threatened with machetes |
| e19 | none | flood_waterlogging ✗ | 0.71 | Bhabadah region: Tk 300 crore project on card to end waterlogging |
| e20 | none | flood_waterlogging ✗ | 0.80 | Water chestnut farming on waterlogged land lifts incomes in Satkhira |
| b01 | none | none | 0.67 | সাভারে গ্যাস লিকেজে একই পরিবারের ৩ জন দগ্ধ |
| b02 | none | none | 0.66 | সাভারে সাড়ে তিন ঘণ্টার ব্যবধানে দুই বাসে অগ্নিসংযোগ |
| b03 | none | none | 0.38 | গুজবের জেরে কালিয়াকৈরে পোশাক শ্রমিকদের কর্মবিরতি-বিক্ষোভ |
| b04 | hartal_road_blockade | hartal_road_blockade | 0.56 | কালিয়াকৈরে শ্রমিক-পুলিশ সংঘর্ষ, সাত ঘণ্টা পর সড়ক ছাড়লেন শ্রমিকেরা |
| b05 | none | none | 0.84 | কালিয়াকৈরে পৌর বর্জ্য পরিশোধনাগারের উদ্বোধন |
| b06 | none | none | 0.65 | ধামরাইয়ে বিএনপি নেতার বাসসহ দুই বাসে আগুন |
| b07 | factory_closure_layoffs | factory_closure_layoffs | 0.92 | গাজীপুরে দুই পোশাক কারখানায় ৯৩ শ্রমিক ছাঁটাই |
| b08 | factory_closure_layoffs | factory_closure_layoffs | 0.59 | গাজীপুরে এক মাসে দেড় হাজার শ্রমিক ছাঁটাই |
| b09 | none | none | 0.49 | গাজীপুর শিল্পাঞ্চলে ফিরছেন শ্রমিকরা, স্বাভাবিক হচ্ছে উৎপাদন |
| b10 | market_fire | market_fire | 0.92 | লোহাগাড়ায় মার্কেটে আগুন, পুড়ল ১০ দোকান |
| b11 | none | market_fire ✗ | 0.96 | শীতের শুরুতেই পাটকেলঘাটায় সবজির বাজারে আগুন |
| b12 | none | market_fire ✗ | 0.93 | কটিয়াদীতে সবজির বাজারে আগুন, ক্রেতারা দিশেহারা |
| b13 | hartal_road_blockade | hartal_road_blockade | 0.97 | মাদারীপুরে ঢাকা-বরিশাল মহাসড়ক অবরোধ, দুর্ভোগে যাত্রীরা |
| b14 | hartal_road_blockade | hartal_road_blockade | 0.94 | গাছ, খুঁটি ফেলে গোপালগঞ্জে সড়ক–মহাসড়ক অবরোধ কার্যক্রম নিষিদ্ধ আওয়ামী লীগের |
| b15 | flood_waterlogging | flood_waterlogging | 0.72 | প্রভাবশালীদের থাবায় সুন্দরগঞ্জে কৃত্রিম জলাবদ্ধতা, কৃষকদের হাহাকার |
| b16 | price_shock | price_shock | 0.98 | এমনিতেই সংসার চলে না, তার মধ্যে পেঁয়াজের দাম কেজিতে বেড়েছে ১০ টাকা |
| b17 | none | price_shock ✗ | 0.99 | লিটারপ্রতি সয়াবিন তেলের দাম বাড়ল যত |
| b18 | none | price_shock ✗ | 0.71 | রেকর্ড মজুতেও বিশ্ববাজারে চালের দাম ঊর্ধ্বমুখী |
| b19 | none | price_shock ✗ | 0.65 | পেঁয়াজের দাম তলানিতে, তবুও নতুন আশায় ফরিদপুরের চাষিরা |
| b20 | price_shock | market_fire ✗ | 0.68 | সোনার বাজারে আগুন! এক রাতেই ভরিতে বাড়ল ৬৮২৪ টাকা |
