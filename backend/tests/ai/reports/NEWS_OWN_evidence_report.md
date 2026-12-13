# Own news transformer — test result (SUG-72)

Run 2026-12-13 09:14, once, after the person check. Production path `news_feed.decide`. N = 89 (test A 40 + test B 49); small N measures behaviour, not general accuracy.

| Method | set | correct | real events found | false alarms | wrong type |
|---|---|---|---|---|---|
| Keyword rules only (SUG-45) | A+B | 60/89 | 4/30 | 3/59 | 0 |
| Keyword rules only (SUG-45) | A | 26/40 | 4/15 | 3/25 | 0 |
| Keyword rules only (SUG-45) | B | 34/49 | 0/15 | 0/34 | 0 |
| Rules + old n-gram model (SUG-69, shipped) | A+B | 64/89 | 13/30 | 8/59 | 0 |
| Rules + old n-gram model (SUG-69, shipped) | A | 30/40 | 11/15 | 6/25 | 0 |
| Rules + old n-gram model (SUG-69, shipped) | B | 34/49 | 2/15 | 2/34 | 0 |
| **Rules + new transformer** (`FacebookAI/xlm-roberta-base`) | A+B | 62/89 | 13/30 | 10/59 | 0 |
| **Rules + new transformer** (`FacebookAI/xlm-roberta-base`) | A | 28/40 | 12/15 | 9/25 | 0 |
| **Rules + new transformer** (`FacebookAI/xlm-roberta-base`) | B | 34/49 | 1/15 | 1/34 | 0 |

Ship rule 1 (new > old: 62 vs 64; false alarms 10 ≤ 8 + 2): **not met — keep the old model**.
Ship rule 2 (new ≥ LLM: 62 vs n/a): **not met — LLM first, own model as fallback**.

| id | test | gold | rules | old | new | headline |
|---|---|---|---|---|---|---|
| e01 | A | none | none | none | none | 3 of a family burnt in Savar gas leak fire |
| e02 | A | none | none | **market_fire** ✗ | **market_fire** ✗ | Two parked buses set on fire in Savar |
| e03 | A | none | none | none | none | Savar hospital ordered to suspend all operations after child's death in OT |
| e04 | A | none | none | none | none | Inauguration of Kaliakair Sub-Branch of Citizens Bank |
| e05 | A | market_fire | market_fire | market_fire | market_fire | Youth injured in Sylhet market fire dies |
| e06 | A | market_fire | **none** ✗ | **none** ✗ | market_fire | Fire breaks out at Sylhet's Al-Hamra Shopping City |
| e07 | A | market_fire | market_fire | market_fire | market_fire | Fire destroys 10 shops at Lohagara market |
| e08 | A | none | none | none | none | Nine workers burnt in boiler explosion, fire at Gazipur garment factory |
| e09 | A | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | 93 workers laid off from two garment factories in Gazipur |
| e10 | A | none | none | none | **market_fire** ✗ | Parked car catches fire in Gazipur |
| e11 | A | none | none | none | none | Bangladesh faces import cost risks as global rice prices hit near-two-year high |
| e12 | A | none | none | none | none | Oil prices fall as record US output eases Gulf supply fears |
| e13 | A | none | **price_shock** ✗ | **price_shock** ✗ | **price_shock** ✗ | Soybean oil price hike held back after talks with importers: Minister |
| e14 | A | none | none | none | none | Veggie prices up despite winter supply |
| e15 | A | none | none | none | none | Winter vegetables arrive in markets, but prices remain high |
| e16 | A | none | none | none | none | Jamaat blasts govt for repeated energy price hikes |
| e17 | A | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | Banned Awami League's blockade on Dhaka-Ctg highway in Cumilla leads to vandalism, arson |
| e18 | A | hartal_road_blockade | **none** ✗ | hartal_road_blockade | hartal_road_blockade | Munshiganj highway blocked with felled trees, police threatened with machetes |
| e19 | A | none | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ | Bhabadah region: Tk 300 crore project on card to end waterlogging |
| e20 | A | none | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ | **flood_waterlogging** ✗ | Water chestnut farming on waterlogged land lifts incomes in Satkhira |
| b01 | A | none | none | none | **market_fire** ✗ | সাভারে গ্যাস লিকেজে একই পরিবারের ৩ জন দগ্ধ |
| b02 | A | none | none | none | **market_fire** ✗ | সাভারে সাড়ে তিন ঘণ্টার ব্যবধানে দুই বাসে অগ্নিসংযোগ |
| b03 | A | none | none | none | none | গুজবের জেরে কালিয়াকৈরে পোশাক শ্রমিকদের কর্মবিরতি-বিক্ষোভ |
| b04 | A | hartal_road_blockade | **none** ✗ | hartal_road_blockade | hartal_road_blockade | কালিয়াকৈরে শ্রমিক-পুলিশ সংঘর্ষ, সাত ঘণ্টা পর সড়ক ছাড়লেন শ্রমিকেরা |
| b05 | A | none | none | none | none | কালিয়াকৈরে পৌর বর্জ্য পরিশোধনাগারের উদ্বোধন |
| b06 | A | none | none | none | none | ধামরাইয়ে বিএনপি নেতার বাসসহ দুই বাসে আগুন |
| b07 | A | factory_closure_layoffs | **none** ✗ | factory_closure_layoffs | factory_closure_layoffs | গাজীপুরে দুই পোশাক কারখানায় ৯৩ শ্রমিক ছাঁটাই |
| b08 | A | factory_closure_layoffs | **none** ✗ | factory_closure_layoffs | factory_closure_layoffs | গাজীপুরে এক মাসে দেড় হাজার শ্রমিক ছাঁটাই |
| b09 | A | none | none | none | none | গাজীপুর শিল্পাঞ্চলে ফিরছেন শ্রমিকরা, স্বাভাবিক হচ্ছে উৎপাদন |
| b10 | A | market_fire | **none** ✗ | **none** ✗ | **none** ✗ | লোহাগাড়ায় মার্কেটে আগুন, পুড়ল ১০ দোকান |
| b11 | A | none | none | none | none | শীতের শুরুতেই পাটকেলঘাটায় সবজির বাজারে আগুন |
| b12 | A | none | none | none | none | কটিয়াদীতে সবজির বাজারে আগুন, ক্রেতারা দিশেহারা |
| b13 | A | hartal_road_blockade | **none** ✗ | hartal_road_blockade | hartal_road_blockade | মাদারীপুরে ঢাকা-বরিশাল মহাসড়ক অবরোধ, দুর্ভোগে যাত্রীরা |
| b14 | A | hartal_road_blockade | **none** ✗ | hartal_road_blockade | hartal_road_blockade | গাছ, খুঁটি ফেলে গোপালগঞ্জে সড়ক–মহাসড়ক অবরোধ কার্যক্রম নিষিদ্ধ আওয়ামী লীগের |
| b15 | A | flood_waterlogging | **none** ✗ | **none** ✗ | **none** ✗ | প্রভাবশালীদের থাবায় সুন্দরগঞ্জে কৃত্রিম জলাবদ্ধতা, কৃষকদের হাহাকার |
| b16 | A | price_shock | **none** ✗ | price_shock | price_shock | এমনিতেই সংসার চলে না, তার মধ্যে পেঁয়াজের দাম কেজিতে বেড়েছে ১০ টাকা |
| b17 | A | none | none | **price_shock** ✗ | **price_shock** ✗ | লিটারপ্রতি সয়াবিন তেলের দাম বাড়ল যত |
| b18 | A | none | none | **price_shock** ✗ | **price_shock** ✗ | রেকর্ড মজুতেও বিশ্ববাজারে চালের দাম ঊর্ধ্বমুখী |
| b19 | A | none | none | none | none | পেঁয়াজের দাম তলানিতে, তবুও নতুন আশায় ফরিদপুরের চাষিরা |
| b20 | A | price_shock | **none** ✗ | **none** ✗ | **none** ✗ | সোনার বাজারে আগুন! এক রাতেই ভরিতে বাড়ল ৬৮২৪ টাকা |
| d01 | B | none | none | none | none | El Niño will increase risk of death in childbirth for millions, say midwives |
| d02 | B | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | Garment workers protest by blocking highway in Gazipur, halting traffic |
| d03 | B | factory_closure_layoffs | **none** ✗ | **none** ✗ | **none** ✗ | Clashes during garment protests leave 50 injured, 200 factories shut |
| d04 | B | none | none | none | none | RMG protest spreads to Narayanganj; vehicles vandalised, torched amid clashes in Savar, Gazipur |
| d05 | B | none | none | none | none | US proposes new tariffs on 14 major trading partners, the EU included |
| d06 | B | none | none | none | none | Punjab farmers seek hike in sugarcane SAP to Rs 500 per quintal |
| d07 | B | none | none | none | none | Unsold potatoes pile up in cold storages amid price fall |
| d08 | B | none | none | none | none | Negotiations underway to rescue abducted BGB soldier and two villagers in Bandarban: Bangladesh Home Minister |
| d09 | B | none | none | none | none | COP31 speakers urge health investment in coastal Bangladesh |
| d10 | B | none | none | none | none | Retail prices of import-dependent essential goods still high despite duty cuts ​ |
| d11 | B | none | none | **policy_change** ✗ | **policy_change** ✗ | Govt plans to turn Gazipur into country's 2nd major city |
| d12 | B | none | none | none | none | Family resentment drove man to arrange father’s murder, police say |
| d13 | B | none | none | none | none | Sports can spark a true social revolution; Aminul Haque |
| d14 | B | none | none | none | none | Record 1.47-lakh tonnes of onions to be produced Rangpur region |
| d15 | B | none | none | none | none | Freedom fighter buried without guard of honour in Cumilla, family and locals express anger |
| d16 | B | none | none | none | none | BGB DG inspects border areas in Cumilla, Feni, Akhaura |
| d17 | B | none | none | none | none | Timeworn road woes for Cumilla city commuters |
| d18 | B | none | none | **policy_change** ✗ | none | Health Minister in Bogura : Initiative to set up 20 ICUs at SZMCH ; govt to appoint 5,000 doctors |
| d19 | B | none | none | none | none | Good harvest, low prices leave Khansama farmers fearing losses |
| d20 | B | none | none | none | none | RpCC administrator inaugurates Shaheed Abu Sayeed Memorial Hospital |
| c21 | B | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | গাজীপুরে শ্রমিকদের সড়ক অবরোধ, টিয়ারশেল-সাউন্ড গ্রেনেড নিক্ষেপ |
| c22 | B | market_fire | **none** ✗ | **none** ✗ | **none** ✗ | হিজলা উপজেলার ছয়গাঁও বাজারে আগুন, ৬টি দোকান পুড়ে ছাই |
| c23 | B | none | none | none | none | ভারত-আমেরিকার বাণিজ্যচুক্তি এ বার কোন পথে? ভিসানীতি কি নমনীয় হবে? ‘ট্রাম্পের হারে’ জোর চর্চা নয়াদিল্লিতে |
| c24 | B | none | none | none | none | ভয়াবহ বন্যায় বিপর্যস্ত গাজা, পানির নিচে ৭০ হাজার তাঁবু |
| c25 | B | none | none | none | none | বন্যায় গাজায় আশ্রয়হীন হাজারো মানুষ |
| c26 | B | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | শাহরাস্তিতে কাভার্ডভ্যানের ধাক্কায় কিশোর নিহত, ৩ ঘণ্টা সড়ক অবরোধ |
| c27 | B | none | none | none | none | মালিকদের কাঁধে বাড়তি ব্যয়ের ভার, মুখ ফিরিয়ে নিচ্ছেন ক্রেতারা |
| c28 | B | none | none | none | none | ACC Mens U19 Asia Cup 2026: চার, ছক্কার বন্যা, এশিয়া কাপে ঝড় তুলে বড় সেঞ্চুরি হাঁকালেন বীরেন্দ্র-পুত্র |
| c29 | B | none | none | none | none | Arjun Singh: ‘ছাঁটাই করা যাবে না..,’ সাফ কথা জানিয়ে দিলেন অর্জুন সিং! শিফট কমানো নিয়েও শ্রমিকদের পক্ষে সওয়াল |
| c30 | B | none | none | none | none | বাজারে আগুন, মুখ্যমন্ত্রী শুভেন্দুর বৈঠকের পরেই বুধবার মাঠে ইবি! শ্যামবাজার, কোলে মার্কেটে চলল অভিযান |
| c31 | B | none | none | none | none | ধামরাই থানার ইতিহাসে প্রথম নারী ওসি নাজনীন সুলতানা |
| c32 | B | none | none | none | none | তারাগঞ্জে দুজনকে চলন্ত বাস থেকে ফেলে হত্যা |
| c33 | B | none | none | none | none | কালিয়াকৈরে জমকালো আয়োজনে পর্দা উঠল টেপবল বিপিএলের |
| c34 | B | none | none | none | none | কুমিল্লা সীমান্তে ৬ মানবপাচারকারী ও এক ভারতীয় নারী আটক |
| c35 | B | none | none | none | none | জোড়া বোনাস পয়েন্টে শীর্ষে সিলেট, শেষ দিনে কঠিন পরীক্ষায় খুলনা |
| c36 | B | none | none | none | none | বগুড়ায় পিকআপের সঙ্গে মোটরসাইকেলের সংঘর্ষে তরুণ নিহত |
| c37 | B | none | none | none | none | বগুড়ায় দুই শতাধিক কবি-সাহিত্যিকের অংশগ্রহণে কবি সম্মেলন |
| c38 | B | none | none | none | none | কুমিল্লায় ১ কোটি ৬২ লাখ টাকার মোবাইল ডিসপ্লে জব্দ |
| c39 | B | disease_outbreak | **none** ✗ | disease_outbreak | **none** ✗ | সিলেটে হামের উপসর্গ নিয়ে আরও এক শিশুর মৃত্যু, নতুন শনাক্ত ৩৪ |
| c40 | B | none | none | none | none | ঢাকা-চট্টগ্রাম মহাসড়কে যাত্রীবাহী স্লিপার বাসে আগুন |
| t03 | B | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | ৪ মাসের বকেয়া বেতনের দাবিতে রূপগঞ্জে শ্রমিকদের সড়ক অবরোধ |
| t04 | B | factory_closure_layoffs | **none** ✗ | **none** ✗ | **none** ✗ | Bangladesh garment factories close as workers demand ‘living wage to survive’ before talks |
| t05 | B | factory_closure_layoffs | **none** ✗ | **none** ✗ | **none** ✗ | গাজীপুরে অনির্দিষ্টকালের জন্য ৩৯ কারখানা বন্ধ |
| t09 | B | market_fire | **none** ✗ | **none** ✗ | **none** ✗ | নেছারাবাদে আগুনের লেলিহান শিখায় পুড়ল ১৮ দোকান, ২ বসতঘর ও মন্দির |
| t15 | B | price_shock | **none** ✗ | price_shock | price_shock | কুষ্টিয়ায় চালের দাম বেড়েছে কেজিতে ২-৪ টাকা|1324662 |
| t19 | B | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | মিরপুরে আবারও শ্রমিকদের সড়ক অবরোধ, বন্ধ যান চলাচল |
| t22 | B | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | Garment workers block Dhaka-Mymensingh Highway in Gazipur again |
| t23 | B | flood_waterlogging | **none** ✗ | **none** ✗ | **none** ✗ | গজারিয়ায় ভাঙাচোরা সড়ক ও জলাবদ্ধতায় জনদুর্ভোগ চরমে |
| t25 | B | market_fire | **none** ✗ | **none** ✗ | **none** ✗ | আল-হামরা অগ্নিকাণ্ডে মার্কেট কর্তৃপক্ষের গাফিলতি ছিল: রেড ক্রিসেন্ট চেয়ারম্যান |

Note (13 Dec 2026): run WITH the evidence rule (`news_feed.evidence_ok`: a price rise needs a rise word and no
"stable / no hike / price fell" wording; a closure needs a closure word), added after real wrong labels in the
9 Dec local run. These test headlines were already seen, so this shows the rule's effect, not a fresh test.
The rule's cost was measured on the 3,358 two-LLM-agree headlines: it drops 27/241 labelled price rises and
1/61 closures, and removes 29/53 of the n-gram's wrong price-rise labels and 12/22 wrong closure labels.
