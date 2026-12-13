# Own news transformer — test result (SUG-72)

Run 2026-12-13 09:16, once, after the person check. Production path `news_feed.decide`. N = 60 (test C); small N measures behaviour, not general accuracy.

| Method | set | correct | real events found | false alarms | wrong type |
|---|---|---|---|---|---|
| Keyword rules only (SUG-45) | C | 45/60 | 1/16 | 0/44 | 0 |
| Rules + old n-gram model (SUG-69, shipped) | C | 46/60 | 4/16 | 2/44 | 0 |
| **Rules + new transformer** (`FacebookAI/xlm-roberta-base`) | C | 45/60 | 4/16 | 3/44 | 0 |
| Rules + 0.25 transformer / 0.75 n-gram mix | C | 44/60 | 4/16 | 4/44 | 0 |
| Rules + LLM (F7, vendors) | C | 44/60 | 4/16 | 4/44 | 0 |
| Rules + n-gram, LLM only where n-gram confidence < 0.6 (own-first) | C | 45/60 | 4/16 | 3/44 | 0 |

Ship rule 1 (new > old: 45 vs 46; false alarms 3 ≤ 2 + 2): **not met — keep the old model**.
Ship rule 2 (new ≥ LLM: 45 vs 44): **not met — LLM first, own model as fallback**.
Mix rule (mix > old: 44 vs 46; false alarms 4 ≤ 2 + 2): **not met — keep the in-app n-gram**.

| id | test | gold | rules | old | new | mix | llm | hyb | headline |
|---|---|---|---|---|---|---|---|---|---|
| c01 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | Grief brings Dhaka-Ctg highway to a 6-hour standstill |
| c02 | C | disease_outbreak | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | Dengue fever claims 418 lives in Bangladesh |
| c03 | C | none | none | none | none | none | none | none | Must Read: Kering Acquires Minority Stake in Willy Chavarria, How Extreme Winter Weather Impacts Garment Workers |
| c04 | C | none | none | none | none | none | none | none | How the Pune Timber Market brings together crafts, history and migration |
| c05 | C | none | none | none | none | none | none | none | Political Tension Escalates in Bangladesh Amidst Violence and Protests |
| c06 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | IIUC students block Dhaka-Ctg highway, railway over fellow’s death |
| c07 | C | none | none | none | none | none | none | none | Rain, strong winds damage paddy and winter crops in Bogra |
| c08 | C | none | none | none | none | none | none | none | Hasina seeks new passport to return to Bangladesh |
| c09 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | Banned Chhatra League blocks roads in Gopalganj by burning tyres and placing trees |
| c10 | C | none | none | none | none | none | none | none | Violence Erupts In Bangladesh, Local Leader Killed, Police Station Set On Fire |
| c11 | C | none | none | none | none | none | none | none | Bangladesh Pavilion draws unprecedented attention on COP31 opening day |
| c12 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | Police car vandalized, set ablaze during Chhatra League blockade in Tungipara |
| c13 | C | none | none | none | none | none | none | none | US State Department confirms cybersecurity breach |
| c14 | C | none | none | none | none | none | none | none | England Flood Resilience Plan Criticised by Green Groups |
| c15 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | Traffic resumes on Dhaka-Tangail highway after six-hour blockade |
| c16 | C | none | none | **policy_change** ✗ | **policy_change** ✗ | **policy_change** ✗ | **policy_change** ✗ | **policy_change** ✗ | Govt moves to operationalise 8 airports, Bogura top priority: Aviation Minister ​ |
| c17 | C | none | none | none | none | none | none | none | Global food, fuel price hike poses concerns for Bangladesh |
| c18 | C | none | none | none | none | none | none | none | Freedom fighter buried without state honours in Cumilla |
| c19 | C | none | none | none | **policy_change** ✗ | **policy_change** ✗ | **policy_change** ✗ | none | Bill placed in JS to establish Bogura Development Authority |
| c20 | C | none | none | none | none | none | none | none | Bank official found dead in pond five days after alleged extortion demand in Cumilla |
| c21 | C | none | none | none | none | none | none | none | 288 detained in Cumilla drives |
| c22 | C | none | none | none | none | none | **price_shock** ✗ | **price_shock** ✗ | Rice weighs on shoppers’ wallets, winter vegetables bring relief |
| c23 | C | none | none | none | none | none | none | none | Kashmiri MBBS Student Found Dead In Bangladesh; His Mother Faces Loss Of Son Away From Home |
| c24 | C | hartal_road_blockade | **none** ✗ | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | 42 BGB platoons deployed as garment workers block roads over wage demands |
| c25 | C | none | none | none | none | none | none | none | Should LPG market be under private control? |
| c26 | C | none | none | none | none | none | none | none | Bangladesh minimum wage hike misses garment worker demands, sparks fresh protests |
| c27 | C | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | factory_closure_layoffs | 80 factories shut in Savar, Ashulia as police suspect ‘instigation’ behind clashes |
| c28 | C | none | none | none | none | none | none | none | 4 of a family killed in Rangpur: DB to submit chargesheet by 30 Nov |
| c29 | C | none | none | none | none | none | none | none | 107 AL men arrested in Cumilla |
| c30 | C | none | none | none | none | none | none | none | Bangladesh receives $11.47bn in remittances in four months |
| c31 | C | none | none | none | none | none | none | none | ‎ঝিনাইদহ-চুয়াডাঙ্গা মহাসড়কে নিষিদ্ধ ছাত্রলীগের হরতালের সমর্থনে মিছিল |
| c32 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | টুঙ্গিপাড়ায় ৬ ঘণ্টার লকডাউন শেষে স্বাভাবিক জনজীবন, চলছে দূরপাল্লার যান |
| c33 | C | hartal_road_blockade | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | গাজীপুরে পোশাকশ্রমিকদের সড়ক অবরোধ, টিয়ার শেল নিক্ষেপ |
| c34 | C | none | none | none | none | none | none | none | Lay Off: লক্ষ্য এআই-তে বেশি বিনিয়োগ, মাইক্রোসফ্টের পর এবার কর্মী ছাঁটাই করছে গুগলও |
| c35 | C | none | none | none | none | none | none | none | বন্ড সুবিধার অপব্যবহারে ৬ টেক্সটাইল প্রতিষ্ঠানের ২৬৯ কোটি টাকার শুল্ক-কর ফাঁকি |
| c36 | C | none | none | none | none | none | none | none | পুলিশ ও আ. লীগ নেতাকর্মীদের দফায় দফায় সংঘর্ষ |
| c37 | C | none | none | none | none | none | none | none | আশাশুনিতে খাল খননে জলাবদ্ধতা থেকে স্বস্তি পেলেন দুই গ্ৰামের মানুষ |
| c38 | C | none | none | none | none | none | none | none | ডিসেম্বর পর্যন্ত গ্যাসের সরবরাহ নিশ্চিত: বিদ্যুৎমন্ত্রী |
| c39 | C | none | none | none | none | none | none | none | ধীরগতিতে এগোচ্ছে ঘূর্ণিঝড় আকভান, বাড়ছে বন্যার শঙ্কা |
| c40 | C | market_eviction_relocation | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | দিরাই বাজারে অবৈধ স্থাপনা উচ্ছেদ, দোকানকে জ রি মা না |
| c41 | C | none | none | none | none | none | none | none | এস.এ পরিবহনের ৩ কাভার্ড ভ্যানে মিলল বিপুল পরিমাণ চোরাই পণ্য |
| c42 | C | flood_waterlogging | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | ভবদহের জলাবদ্ধতা নিরসনে দ্রুত কার্যকর উদ্যোগ নেওয়া হবে:-কৃষিমন্ত্রী |
| c43 | C | none | none | none | none | none | none | none | এআই দিয়ে উৎপাদনের ছাঁটাই–ধাক্কা মোকাবিলায় আমরা কি প্রস্তুত? |
| c44 | C | factory_closure_layoffs | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | তিন বছরে বন্ধ ২৮৭ পোশাক কারখানা, মজুরি প্রস্তাব নিয়ে সিপিডিকে বিজিএমইএর চিঠি |
| c45 | C | factory_closure_layoffs | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | **none** ✗ | গাজীপুরে ৩ কারখানায় সাধারণ ছুটি, অনির্দিষ্টকালের জন্য বন্ধ অর্ধশতাধিক |
| c46 | C | none | none | none | none | none | none | none | ময়মনসিংহে শিশুকে শ্লীলতাহানির চেষ্টার অভিযোগ, মুয়াজ্জিনের বিরুদ্ধে মামলা |
| c47 | C | none | none | **factory_closure_layoffs** ✗ | none | **factory_closure_layoffs** ✗ | none | none | কালিয়াকৈরে মহাসড়কে আইনশৃঙ্খলা বাহিনী, কারখানায় উৎপাদন অব্যাহত |
| c48 | C | none | none | none | none | none | none | none | রংপুরে চার খুনের চার্জশিটে ত্রুটি, সংশোধনের পরামর্শ প্রসিকিউশনের |
| c49 | C | none | none | none | none | none | none | none | ‎হত্যাকাণ্ডে ছাত্রদল নেতাকে বহিষ্কার, নিহত ব্যবসায়ীর স্ত্রী-ছেলে গ্রেপ্তার |
| c50 | C | hartal_road_blockade | **none** ✗ | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | hartal_road_blockade | সাভার-আশুলিয়ায় ফের শ্রমিক অসন্তোষ, ঢাকা-আরিচা মহাসড়ক অবরোধ |
| c51 | C | none | none | none | none | none | none | none | ‘হাসিনার নির্দেশে ওবায়দুল কাদের টাকা দিয়ে বিজিবি সদস্যদের হত্যা করেছে’ |
| c52 | C | none | none | none | **hartal_road_blockade** ✗ | **hartal_road_blockade** ✗ | **hartal_road_blockade** ✗ | **hartal_road_blockade** ✗ | শ্রমিক বিক্ষোভে ফের উত্তপ্ত সাভার-আশুলিয়া, পুলিশের সঙ্গে সংঘর্ষ |
| c53 | C | none | none | none | none | none | none | none | বগুড়া কর অঞ্চলে ১৩ থেকে ২০ গ্রেডের পদে চাকরি, পদ ৩৬ |
| c54 | C | none | none | none | none | none | none | none | কালিয়াকৈরে পোশাককর্মীকে দলবদ্ধ ধর্ষণের অভিযোগ, গ্রেপ্তার ৩ |
| c55 | C | none | none | none | none | none | none | none | সিলেটের উন্নয়নে ৫ হাজার ১০৬ কোটি টাকার প্রকল্প একনেকে অনুমোদন |
| c56 | C | price_shock | **none** ✗ | price_shock | price_shock | price_shock | price_shock | price_shock | ফুলবাড়ীতে চার দিনের ব্যবধানে পেঁয়াজের দাম বাড়ল ১৪ টাকা |
| c57 | C | none | none | none | none | none | none | none | কুমিল্লা মেডিকেলে টিকিট কালোবাজারির সময় হাতেনাতে এক দালাল আটক |
| c58 | C | none | none | none | none | none | none | none | সরবরাহ সংকুচিত হওয়ায় মেমোরি চিপের সাবস্ট্রেটের জন্য স্যামসাংকে বেশি দাম দিতে হচ্ছে |
| c59 | C | none | none | none | none | none | none | none | আ’লীগের পরিকল্পিত সন্ত্রাসের প্রতিবাদে বগুড়ায় যুবদলের বিক্ষোভ: Daily Naya Diganta (দৈনিক নয়া দিগন্ত) |
| c60 | C | none | none | none | none | none | none | none | অতীতে অপরিকল্পিতভাবে মেগা প্রকল্প গ্রহণে জনগণের অর্থের অপচয় : গণপূর্তমন্ত্রী | জাতীয় | বাংলাদেশ সংবাদ সংস্থা (বাসস) |

Note (13 Dec 2026): this file was overwritten by mistake during the evidence-rule run and regenerated the same day
with the evidence rule switched off; every number matches the 9 Dec 2026 run. Results with the rule: the
`*_evidence_report.md` file next to this one.
## Extra (not a ship rule): raw event labels without the place rule

Most misses above are the same for every method: `news_feed.decide` keeps a headline from a national search (no
searched place) only for price news, and test C's event-search rows have no searched place. In the live job the
searches are for owners' and suppliers' places. Raw event label vs gold, same 60 headlines:

| model | correct | events found | false alarms |
|---|---|---|---|
| n-gram (shipped, in-app) | 49/60 | 14/16 | 9/44 |
| transformer (xlm-roberta-base) | 47/60 | 16/16 | 13/44 |
| 0.25 / 0.75 mix | 45/60 | 14/16 | 13/44 |

Decision (rules written before the run): keep the in-app n-gram; news job own-first (`NEWS_CLASSIFIER=own`), the
vendor only for headlines the n-gram is unsure of (confidence < 0.6). The transformer and the mix are not deployed.
