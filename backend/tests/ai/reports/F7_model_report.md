# F7 headlines — our own model through the production path (SUG-69)

Run 2026-12-08 12:21 · `app/data/news_model_v1.json` (char tf-idf + logistic regression, threshold 0.3) · `news_feed.decide` as used when the LLM vendors are off or fail. Offline.

Same 40 person-checked headlines as `F7_report.md`. A combined row also needs the searched place in a Bangla headline (word list) and a known commodity for national price news — so it can be below the model alone.

| Method | correct (all) | English | Bangla | real events found | false alarms | wrong type |
|---|---|---|---|---|---|---|
| Keyword rules only (SUG-45) | 26/40 | 15/20 | 11/20 | 4/15 | 3/25 | 0 |
| Our model alone | 23/40 | 9/20 | 14/20 | 13/15 | 15/25 | 1 |
| **Rules + our model as shipped (`decide`, AI off)** | 27/40 | 13/20 | 14/20 | 11/15 | 9/25 | 0 |

For comparison (`F7_report.md`, LLM on): AI only 31/40, rules + AI 32/40.

| id | gold | rules | our model (p, places) | shipped | headline |
|---|---|---|---|---|---|
| e01 | none | none | none (0.60, —) | none | 3 of a family burnt in Savar gas leak fire |
| e02 | none | none | **market_fire** ✗ (0.43, —) | **market_fire** ✗ 🏷 | Two parked buses set on fire in Savar |
| e03 | none | none | none (0.83, —) | none | Savar hospital ordered to suspend all operations after child's death in OT |
| e04 | none | none | none (0.79, —) | none | Inauguration of Kaliakair Sub-Branch of Citizens Bank |
| e05 | market_fire | market_fire | market_fire (0.44, —) | market_fire | Youth injured in Sylhet market fire dies |
| e06 | market_fire | **none** ✗ | **none** ✗ (0.43, —) | **none** ✗ | Fire breaks out at Sylhet's Al-Hamra Shopping City |
| e07 | market_fire | market_fire | market_fire (0.94, —) | market_fire | Fire destroys 10 shops at Lohagara market |
| e08 | none | none | **factory_closure_layoffs** ✗ (0.62, —) | **factory_closure_layoffs** ✗ 🏷 | Nine workers burnt in boiler explosion, fire at Gazipur garment factory |
| e09 | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs (0.95, —) | factory_closure_layoffs | 93 workers laid off from two garment factories in Gazipur |
| e10 | none | none | none (0.48, —) | none | Parked car catches fire in Gazipur |
| e11 | none | none | **price_shock** ✗ (0.73, —) | **price_shock** ✗ 🏷 | Bangladesh faces import cost risks as global rice prices hit near-two-year high |
| e12 | none | none | **price_shock** ✗ (0.62, —) | none | Oil prices fall as record US output eases Gulf supply fears |
| e13 | none | **price_shock** ✗ | **price_shock** ✗ (0.67, —) | **price_shock** ✗ | Soybean oil price hike held back after talks with importers: Minister |
| e14 | none | none | **price_shock** ✗ (0.81, —) | none | Veggie prices up despite winter supply |
| e15 | none | none | **price_shock** ✗ (0.71, —) | none | Winter vegetables arrive in markets, but prices remain high |
| e16 | none | none | **price_shock** ✗ (0.43, —) | none | Jamaat blasts govt for repeated energy price hikes |
| e17 | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade (0.93, —) | hartal_road_blockade | Banned Awami League's blockade on Dhaka-Ctg highway in Cumilla leads to vandalism, arson |
| e18 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.86, —) | hartal_road_blockade 🏷 | Munshiganj highway blocked with felled trees, police threatened with machetes |
| e19 | none | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ (0.71, —) | **flood_waterlogging** ✗ | Bhabadah region: Tk 300 crore project on card to end waterlogging |
| e20 | none | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ (0.80, —) | **flood_waterlogging** ✗ | Water chestnut farming on waterlogged land lifts incomes in Satkhira |
| b01 | none | none | none (0.67, Savar) | none | সাভারে গ্যাস লিকেজে একই পরিবারের ৩ জন দগ্ধ |
| b02 | none | none | none (0.66, Savar) | none | সাভারে সাড়ে তিন ঘণ্টার ব্যবধানে দুই বাসে অগ্নিসংযোগ |
| b03 | none | none | none (0.38, Kaliakair) | none | গুজবের জেরে কালিয়াকৈরে পোশাক শ্রমিকদের কর্মবিরতি-বিক্ষোভ |
| b04 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.56, Kaliakair) | hartal_road_blockade 🏷 | কালিয়াকৈরে শ্রমিক-পুলিশ সংঘর্ষ, সাত ঘণ্টা পর সড়ক ছাড়লেন শ্রমিকেরা |
| b05 | none | none | none (0.84, Kaliakair) | none | কালিয়াকৈরে পৌর বর্জ্য পরিশোধনাগারের উদ্বোধন |
| b06 | none | none | none (0.65, —) | none | ধামরাইয়ে বিএনপি নেতার বাসসহ দুই বাসে আগুন |
| b07 | factory_closure_layoffs | **none** ✗ | factory_closure_layoffs (0.92, Gazipur) | factory_closure_layoffs 🏷 | গাজীপুরে দুই পোশাক কারখানায় ৯৩ শ্রমিক ছাঁটাই |
| b08 | factory_closure_layoffs | **none** ✗ | factory_closure_layoffs (0.59, Gazipur) | factory_closure_layoffs 🏷 | গাজীপুরে এক মাসে দেড় হাজার শ্রমিক ছাঁটাই |
| b09 | none | none | none (0.49, Gazipur) | none | গাজীপুর শিল্পাঞ্চলে ফিরছেন শ্রমিকরা, স্বাভাবিক হচ্ছে উৎপাদন |
| b10 | market_fire | **none** ✗ | market_fire (0.92, —) | **none** ✗ | লোহাগাড়ায় মার্কেটে আগুন, পুড়ল ১০ দোকান |
| b11 | none | none | **market_fire** ✗ (0.96, —) | none | শীতের শুরুতেই পাটকেলঘাটায় সবজির বাজারে আগুন |
| b12 | none | none | **market_fire** ✗ (0.93, —) | none | কটিয়াদীতে সবজির বাজারে আগুন, ক্রেতারা দিশেহারা |
| b13 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.97, Barisal/Dhaka/Madaripur) | hartal_road_blockade 🏷 | মাদারীপুরে ঢাকা-বরিশাল মহাসড়ক অবরোধ, দুর্ভোগে যাত্রীরা |
| b14 | hartal_road_blockade | **none** ✗ | hartal_road_blockade (0.94, Gopalganj) | hartal_road_blockade 🏷 | গাছ, খুঁটি ফেলে গোপালগঞ্জে সড়ক–মহাসড়ক অবরোধ কার্যক্রম নিষিদ্ধ আওয়ামী লীগের |
| b15 | flood_waterlogging | **none** ✗ | flood_waterlogging (0.72, —) | **none** ✗ | প্রভাবশালীদের থাবায় সুন্দরগঞ্জে কৃত্রিম জলাবদ্ধতা, কৃষকদের হাহাকার |
| b16 | price_shock | **none** ✗ | price_shock (0.97, —) | price_shock 🏷 | এমনিতেই সংসার চলে না, তার মধ্যে পেঁয়াজের দাম কেজিতে বেড়েছে ১০ টাকা |
| b17 | none | none | **price_shock** ✗ (0.99, —) | **price_shock** ✗ 🏷 | লিটারপ্রতি সয়াবিন তেলের দাম বাড়ল যত |
| b18 | none | none | **price_shock** ✗ (0.71, —) | **price_shock** ✗ 🏷 | রেকর্ড মজুতেও বিশ্ববাজারে চালের দাম ঊর্ধ্বমুখী |
| b19 | none | none | **price_shock** ✗ (0.66, Faridpur) | **price_shock** ✗ 🏷 | পেঁয়াজের দাম তলানিতে, তবুও নতুন আশায় ফরিদপুরের চাষিরা |
| b20 | price_shock | **none** ✗ | **market_fire** ✗ (0.68, —) | **none** ✗ | সোনার বাজারে আগুন! এক রাতেই ভরিতে বাড়ল ৬৮২৪ টাকা |

🏷 = stored as `auto-news-ai`, summary says "classified by our own trained model, not confirmed".
