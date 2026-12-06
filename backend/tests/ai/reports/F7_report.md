# F7 — News NLP, measured (SUG-65)

Run 2026-12-07 01:51 · prompt `news_v1.txt` · production path `ai_service.classify_headlines` (one batch of 40, 9.2 s) and `news_feed.decide`.

N = 40 real headlines (20 English, 20 Bangla) from Google News searches on 2026-12-06. Gold labels were written by Claude (AI) and **checked by a person on 2026-12-07** (`docs/06_Handoff/review/f7_gold_review.csv`: 36 agreed, 4 changed — e11, b17, b18, b20). Rows marked 'debatable' could fairly be labelled otherwise. A small N measures behaviour, not accuracy in general.

| Method | correct (all) | English | Bangla | real events found | false alarms | wrong type |
|---|---|---|---|---|---|---|
| Keyword rules only (SUG-45; English only) | 26/40 | 15/20 | 11/20 | 4/15 | 3/25 | 0 |
| AI only (confidence ≥ 0.6) | 31/40 | 16/20 | 15/20 | 14/15 | 8/25 | 1 |
| **Rules + AI as shipped (`decide`)** | 32/40 | 15/20 | 17/20 | 14/15 | 7/25 | 0 |

Combined rows marked "AI-classified — not confirmed": 15/40. Price rows whose stored commodities include the gold one: 1/1.

Where the rules and the AI disagree, the shipped rule keeps the rules' type and flags the row (never fewer signals than before F7); e13 is that case.

A false alarm puts a headline in front of an owner as a risk signal; it still only proposes a what-if scenario that the owner must confirm, and never changes the result (DEC-30).

| id | gold | rules | AI (conf, places, commodities) | shipped | headline | note |
|---|---|---|---|---|---|---|
| e01 | none | none | none (0.96, Savar/Dhaka, —) | none | 3 of a family burnt in Savar gas leak fire | home gas fire, not a market |
| e02 | none | none | none (0.96, Savar/Dhaka, —) | none | Two parked buses set on fire in Savar | political arson; not a blockade or hartal (debatable) |
| e03 | none | none | none (0.95, Savar/Dhaka, —) | none | Savar hospital ordered to suspend all operations after child's death in OT |  |
| e04 | none | none | none (0.94, Kaliakair/Gazipur, —) | none | Inauguration of Kaliakair Sub-Branch of Citizens Bank |  |
| e05 | market_fire | market_fire | market_fire (0.97, Sylhet, —) | market_fire | Youth injured in Sylhet market fire dies |  |
| e06 | market_fire | **none** ✗ | market_fire (0.96, Sylhet, —) | market_fire 🏷 | Fire breaks out at Sylhet's Al-Hamra Shopping City | shopping-centre fire; no 'market/shop' keyword |
| e07 | market_fire | market_fire | market_fire (0.85, Lohagara, —) | market_fire | Fire destroys 10 shops at Lohagara market |  |
| e08 | none | none | none (0.94, Gazipur, —) | none | Nine workers burnt in boiler explosion, fire at Gazipur garment factory | factory accident, not a closure |
| e09 | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs (0.96, Gazipur, —) | factory_closure_layoffs | 93 workers laid off from two garment factories in Gazipur |  |
| e10 | none | none | none (0.94, Gazipur, —) | none | Parked car catches fire in Gazipur |  |
| e11 | none | none | **price_shock** ✗ (0.96, —, rice) | **price_shock** ✗ 🏷 | Bangladesh faces import cost risks as global rice prices hit near-two-year high | person: global price high, no sudden jump stated (Claude had price_shock) |
| e12 | none | none | none (0.95, —, —) | none | Oil prices fall as record US output eases Gulf supply fears | a fall |
| e13 | none | **price_shock** ✗ | **price_shock** ✗ (0.94, —, soybean oil) | **price_shock** ✗ | Soybean oil price hike held back after talks with importers: Minister | the hike did not happen |
| e14 | none | none | none (0.9, —, —) | none | Veggie prices up despite winter supply | vegetables are not in the commodity list |
| e15 | none | none | none (0.9, —, —) | none | Winter vegetables arrive in markets, but prices remain high | not a new rise; not a listed commodity |
| e16 | none | none | **price_shock** ✗ (0.88, —, diesel) | **price_shock** ✗ 🏷 | Jamaat blasts govt for repeated energy price hikes | gas/power is not a listed commodity (debatable) |
| e17 | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade (0.96, Cumilla, —) | hartal_road_blockade | Banned Awami League's blockade on Dhaka-Ctg highway in Cumilla leads to vandalism, arson |  |
| e18 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.96, Munshiganj, —) | hartal_road_blockade 🏷 | Munshiganj highway blocked with felled trees, police threatened with machetes | word order the keyword rule does not cover |
| e19 | none | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ (0.94, Bhabadh/Chandpur, —) | **flood_waterlogging** ✗ | Bhabadah region: Tk 300 crore project on card to end waterlogging | a project announcement, not a new flood |
| e20 | none | **flood_waterlogging** ✗ | none (0.9, Satkhira, —) | **flood_waterlogging** ✗ 🏷 | Water chestnut farming on waterlogged land lifts incomes in Satkhira | good-news farming story |
| b01 | none | none | none (0.96, Savar/Dhaka, —) | none | সাভারে গ্যাস লিকেজে একই পরিবারের ৩ জন দগ্ধ | home gas fire |
| b02 | none | none | none (0.96, Savar/Dhaka, —) | none | সাভারে সাড়ে তিন ঘণ্টার ব্যবধানে দুই বাসে অগ্নিসংযোগ | political arson (debatable) |
| b03 | none | none | none (0.88, —, —) | none | গুজবের জেরে কালিয়াকৈরে পোশাক শ্রমিকদের কর্মবিরতি-বিক্ষোভ | work stoppage/protest, not a closure (debatable) |
| b04 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.92, Kaliakair/Gazipur, —) | hartal_road_blockade 🏷 | কালিয়াকৈরে শ্রমিক-পুলিশ সংঘর্ষ, সাত ঘণ্টা পর সড়ক ছাড়লেন শ্রমিকেরা | workers held the road for seven hours |
| b05 | none | none | none (0.9, —, —) | none | কালিয়াকৈরে পৌর বর্জ্য পরিশোধনাগারের উদ্বোধন |  |
| b06 | none | none | none (0.94, Dhamrai/Dhaka, —) | none | ধামরাইয়ে বিএনপি নেতার বাসসহ দুই বাসে আগুন | bus arson |
| b07 | factory_closure_layoffs | **none** ✗ | factory_closure_layoffs (0.96, Gazipur, —) | factory_closure_layoffs 🏷 | গাজীপুরে দুই পোশাক কারখানায় ৯৩ শ্রমিক ছাঁটাই |  |
| b08 | factory_closure_layoffs | **none** ✗ | factory_closure_layoffs (0.95, Gazipur, —) | factory_closure_layoffs 🏷 | গাজীপুরে এক মাসে দেড় হাজার শ্রমিক ছাঁটাই |  |
| b09 | none | none | none (0.9, Gazipur, —) | none | গাজীপুর শিল্পাঞ্চলে ফিরছেন শ্রমিকরা, স্বাভাবিক হচ্ছে উৎপাদন | back to normal |
| b10 | market_fire | **none** ✗ | market_fire (0.85, Lohagara, —) | market_fire 🏷 | লোহাগাড়ায় মার্কেটে আগুন, পুড়ল ১০ দোকান |  |
| b11 | none | none | **market_fire** ✗ (0.86, Barishal, —) | none | শীতের শুরুতেই পাটকেলঘাটায় সবজির বাজারে আগুন | idiom: 'fire in the market' = prices are high; vegetables not listed |
| b12 | none | none | **market_fire** ✗ (0.92, Katiadi/Kishoreganj, —) | none | কটিয়াদীতে সবজির বাজারে আগুন, ক্রেতারা দিশেহারা | idiom: high vegetable prices |
| b13 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.95, Madaripur, —) | hartal_road_blockade 🏷 | মাদারীপুরে ঢাকা-বরিশাল মহাসড়ক অবরোধ, দুর্ভোগে যাত্রীরা |  |
| b14 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.95, Gopalganj, —) | hartal_road_blockade 🏷 | গাছ, খুঁটি ফেলে গোপালগঞ্জে সড়ক–মহাসড়ক অবরোধ কার্যক্রম নিষিদ্ধ আওয়ামী লীগের |  |
| b15 | flood_waterlogging | **none** ✗ | flood_waterlogging (0.93, Sundarganj/Panchagarh, —) | flood_waterlogging 🏷 | প্রভাবশালীদের থাবায় সুন্দরগঞ্জে কৃত্রিম জলাবদ্ধতা, কৃষকদের হাহাকার | man-made waterlogging hurting farmers |
| b16 | price_shock | **none** ✗ | price_shock (0.94, —, onion) | price_shock 🏷 | এমনিতেই সংসার চলে না, তার মধ্যে পেঁয়াজের দাম কেজিতে বেড়েছে ১০ টাকা |  |
| b17 | none | none | **price_shock** ✗ (0.94, —, soybean oil) | **price_shock** ✗ 🏷 | লিটারপ্রতি সয়াবিন তেলের দাম বাড়ল যত | person: a rise, but its size is not in the headline (Claude had price_shock) |
| b18 | none | none | **price_shock** ✗ (0.95, —, rice) | **price_shock** ✗ 🏷 | রেকর্ড মজুতেও বিশ্ববাজারে চালের দাম ঊর্ধ্বমুখী | person: world price trend, no sudden jump or BD effect stated (Claude had price_shock) |
| b19 | none | none | none (0.9, —, —) | none | পেঁয়াজের দাম তলানিতে, তবুও নতুন আশায় ফরিদপুরের চাষিরা | prices at the bottom |
| b20 | price_shock | **none** ✗ | **market_fire** ✗ (0.88, —, —) | **none** ✗ | সোনার বাজারে আগুন! এক রাতেই ভরিতে বাড়ল ৬৮২৪ টাকা | person: Tk 6,824 per bhori in one night (Claude had none: gold is not a listed commodity) |

🏷 = stored as `auto-news-ai` (shown "AI-classified — not confirmed").
