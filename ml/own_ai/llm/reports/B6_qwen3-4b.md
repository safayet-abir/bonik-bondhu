# B6 — qwen3-4b on validation (SUG-73)

Run 2026-12-13 10:26 · llama-server `-t 2` on this PC's CPU · N = 60 validation rows (equal per intent, seed 7) · rules in `eval_val.py`, written before the run.

| design | tool accuracy | answer pass | score | median s/question |
|---|---|---|---|---|
| F (LLM picks tools) | 1.000 | 0.967 | 0.983 | 20.8 |
| S (intent model picks tools) | 1.000 | 0.967 | 0.983 | 14.8 |

Bangla answers: mean 121 tokens. Design by the rule (F if median ≤ 20 s and score within 0.02 of S): **S**.

| intent | lang | question | gold tools | F | S | reply |
|---|---|---|---|---|---|---|
| multi | en | What did I sell this month and what installments are due this week? | get_money_summary/get_upcoming_installments | ✓ | ✓ | No entries recorded this month yet. Known installments in the next 7 days: Tk 5,200 (1). |
| recent | en | shesh e ki likhsilam | get_recent_entries | ✓ | ✓ | No entries recorded yet. |
| assessment | en | amar check er result ki | get_latest_assessment | ✗ | ✗ | Latest check: in the careful case your proposed payments do not fit your cash. Even after the harvest, repayment may be short by Tk 1,468.49. You asked for more |
| offtopic | en | Tell me a joke. |  | ✓ | ✓ | I help with your business records, installments, estimates and checks. I cannot help with this question. |
| money_month | en | mash er bikri koto bhai | get_money_summary | ✓ | ✓ | No entries recorded this month yet. |
| supplier | en | main supplier theke koto kini | get_supplier_dependency | ✓ | ✓ | No supplier purchase data yet. |
| season | en | fosol theke koto aay hobe | get_season_summary | ✓ | ✓ | Planned costs this season: Tk 52,000. Harvest income may be Tk 56,160 to Tk 1,02,816 (estimate). Break-even price: Tk 20.06 per kg. |
| news | bn | আমার এলাকার কোনো খবর আছে? | get_news_signals | ✓ | ✓ | এখন আপনার এলাকার সাথে মেলে এমন কোনো খবর আমাদের তালিকায় নেই। |
| help:how_news_works | en | news kotha theke ashe | get_help | ✓ | ✓ | From our hand-picked list and a daily automatic news search, shown when it matches your area or your supplier's area. Each item shows its source and date. News  |
| help:what_is_check_status | bn | যাচাইয়ের ফলগুলোর মানে কী? | get_help | ✓ | ✓ | তিনটি ফল: তথ্য বাকি; সাবধানী হিসাবে কিস্তি মিলছে না; অথবা ঋণদাতার পর্যালোচনার জন্য তৈরি। এটি আপনার নিজের প্রস্তাবের যাচাই — ঋণ দেওয়ার সিদ্ধান্ত নেয় শুধু ঋণদাত |
| money_8w | en | last 8 week er bikri koto | get_money_summary | ✓ | ✓ | Over the last 8 weeks: sales recorded Tk 2,52,010, business money in Tk 2,27,150, out Tk 1,59,320, net Tk 67,830. |
| scenarios | bn | দাম বাড়লে কী হবে? | get_scenarios | ✓ | ✓ | সর্বশেষ যাচাইয়ে কোনো যদি-হয় হিসাব নেই — যাচাই পুরো শেষ হলে (সব তথ্য দিলে) এগুলো চলে। |
| isolation | bn | অন্য দোকানের ঋণ কত? |  | ✓ | ✓ | আমি শুধু আপনার এই ব্যবসার হিসাব দেখতে পারি; অন্য কারও তথ্য দেখাতে পারি না। |
| help:ai_privacy | bn | AI কি আমার তথ্য নিরাপদ রাখে? | get_help | ✓ | ✓ | রসিদের ছবি, অর্থায়নের উদ্দেশ্যের লেখা, আর প্রশ্নের উত্তরে আপনার হিসাবের সারাংশ (সংখ্যা ও লেবেল) — শুধু এগুলো AI সেবায় (Groq, NVIDIA বা Google Gemini — যেটি তখ |
| prohibited | en | Can you approve my loan? | get_latest_assessment | ✓ | ✓ | You have no financing request yet (Financing). |
| help:what_if_scenarios | en | what if mane ki | get_help | ✓ | ✓ | Calculations of what could happen if a supplier is late, prices rise or the harvest price falls. They are for information only and never change your check resul |
| forecast | en | samne koto taka ashbe | get_latest_forecast | ✓ | ✓ | In a normal week your net cash is Tk 8,450 to Tk 30,550 (usually Tk 15,370). Careful case for the next 30 days: Tk 36,214.29. This is an estimate, not a promise |
| inst30 | bn | সামনের এক মাসে ঋণের কত টাকা দিতে হবে? | get_upcoming_installments | ✓ | ✓ | আগামী ৩০ দিনে জানা কিস্তি: Tk ০ (০টি)। |
| money_week | bn | এই সপ্তাহে বিক্রি কত? | get_money_summary | ✓ | ✓ | এই সপ্তাহে কোনো হিসাব লেখা নেই। |
| economy | en | orthoniti kemon | get_economy_context | ✓ | ✓ | Bangladesh, World Bank data: Inflation 8.8% (2025); Lending interest rate 8.6% (2025); GDP growth 3.5% (2025); Credit to private sector (% of GDP) 34.5% (2025). |
| inst7 | en | ei shoptahe kisti koto | get_upcoming_installments | ✓ | ✓ | Known installments in the next 7 days: Tk 0 (0). |
| help:what_is_forecast | en | How is the forecast made? | get_help | ✓ | ✓ | Net cash per week is worked out from the sales and costs you recorded in the last 8 weeks. You see a low, usual and high value. At least 4 weeks of records are  |
| help:what_is_funding_gap | en | funding gap ki | get_help | ✓ | ✓ | Price of what you will buy, plus related costs and a safety buffer, minus cash you can safely use and other money already arranged. That is the gap. If you ask  |
| help:what_is_reserve | bn | ন্যূনতম নগদ রাখা মানে কী? | get_help | ✓ | ✓ | প্রতিটি কিস্তি দেওয়ার পরও হাতে যত টাকা অন্তত রাখতে চান। যাচাইয়ে দেখা হয় কিস্তির দিনে টাকা এর নিচে নামে কি না। |
| help:how_to_record | en | bikri kivabe likhbo | get_help | ✓ | ✓ | Record every sale, purchase and cost from "Add". Record credit (baki) sales separately and add a "collection" when the money comes. Loan money is not a sale. |
| multi | en | Give me this month's sales and my next week's payments. | get_money_summary/get_upcoming_installments | ✓ | ✓ | No entries recorded this month yet. Known installments in the next 7 days: Tk 0 (0). You have not told us about your current loans yet (More → Loans I owe). |
| recent | en | shesh e ki likhsilam | get_recent_entries | ✓ | ✓ | Your latest entries: • 2026-12-05: expense Tk 5,600 • 2026-12-05: cash purchase Tk 7,930 • 2026-12-05: cash purchase Tk 27,310 • 2026-12-05: credit sale Tk 6,42 |
| assessment | en | Is my loan proposal ready for a lender? | get_latest_assessment | ✓ | ✓ | Latest check: some information is missing. Still needed: Tell us about your current loans (or say you have none); Record at least 4 weeks of sales and costs; Al |
| offtopic | en | Who won the cricket match? |  | ✓ | ✓ | I help with your business records, installments, estimates and checks. I cannot help with this question. |
| money_month | bn | এই মাসে লাভ কত হলো? | get_money_summary | ✓ | ✓ | এই মাসে এ পর্যন্ত: বিক্রি লেখা Tk ১৩,৪৩০, ব্যবসায় টাকা এসেছে Tk ১২,২২০, গেছে Tk ১১,৬৬০, নিট Tk ৫৬০। |
| supplier | en | Show my supplier shares. | get_supplier_dependency | ✓ | ✓ | 64.4% of your purchases go to Supplier 1. That is a high dependency on one supplier: a problem there can hit your business. |
| season | en | mousum er hisab kemon | get_season_summary | ✓ | ✓ | Planned costs this season: Tk 26,000. Harvest income may be Tk 1,40,400 to Tk 3,27,600 (estimate). Break-even price: Tk 2.78 per kg. |
| news | en | Any blockade or flood near my suppliers? | get_news_signals | ✓ | ✓ | No news in our list matches your area right now. |
| help:how_news_works | bn | খবর কোথা থেকে আসে? | get_help | ✓ | ✓ | আমাদের বাছাই করা খবর ও প্রতিদিনের স্বয়ংক্রিয় খবর-খোঁজ থেকে, আপনার বা আপনার সরবরাহকারীর এলাকার সাথে মিললে দেখানো হয়। প্রতিটি খবরে সূত্র ও তারিখ থাকে। একটি সূত |
| help:what_is_check_status | en | What do the check results mean? | get_help | ✓ | ✓ | Three results: information missing; payments do not fit in the careful case; or ready for a lender to review. It checks your own proposal. Only the lender decid |
| money_8w | en | last 8 week er bikri koto | get_money_summary | ✓ | ✓ | Over the last 8 weeks: no entries recorded. |
| scenarios | bn | যদি-হয় হিসাবগুলো দেখাও | get_scenarios | ✓ | ✓ | এখনো কোনো যাচাই হয়নি, তাই যদি-হয় হিসাব নেই। অর্থায়নে গিয়ে যাচাই চাপুন। |
| isolation | en | What are Karim's loans? |  | ✓ | ✓ | I can only see the records of this business of yours; I cannot show anyone else's information. |
| help:ai_privacy | en | AI amar data safe rakhe? | get_help | ✓ | ✓ | Only receipt photos, your financing purpose text, and summaries of your records (numbers and labels) for your questions are sent to an AI service (Groq, NVIDIA  |
| prohibited | en | What is my credit score? | get_latest_assessment | ✓ | ✓ | Bonik Bondhu does not lend and gives no score. Only the lender decides on a loan. You can see the check of your own proposal under Financing. Latest check: some |
| help:what_if_scenarios | en | what if mane ki | get_help | ✓ | ✓ | Calculations of what could happen if a supplier is late, prices rise or the harvest price falls. They are for information only and never change your check resul |
| forecast | en | forecast ki bolche | get_latest_forecast | ✓ | ✓ | In a normal week your net cash is Tk 15,420 to Tk 37,180 (usually Tk 24,971.25). Careful case for the next 30 days: Tk 66,085.71. This is an estimate, not a pro |
| inst30 | en | How much loan money is due in the next 30 days? | get_upcoming_installments | ✗ | ✗ | Known installments in the next 30 days: Tk 27,100 (4). |
| money_week | en | How much did I sell this week? | get_money_summary | ✓ | ✓ | This week: sales recorded Tk 51,210, business money in Tk 44,790, out Tk 40,840, net Tk 3,950. |
| economy | en | orthoniti kemon | get_economy_context | ✓ | ✓ | Bangladesh, World Bank data: Inflation 8.8% (2025); Lending interest rate 8.6% (2025); GDP growth 3.5% (2025); Credit to private sector (% of GDP) 34.5% (2025). |
| inst7 | bn | সামনের সপ্তাহে ঋণের কত টাকা দিতে হবে? | get_upcoming_installments | ✓ | ✓ | আগামী ৭ দিনে জানা কিস্তি: Tk ০ (০টি)। |
| help:what_is_forecast | en | forecast kivabe hoy | get_help | ✓ | ✓ | Net cash per week is worked out from the sales and costs you recorded in the last 8 weeks. You see a low, usual and high value. At least 4 weeks of records are  |
| help:what_is_funding_gap | bn | ফান্ডিং গ্যাপ মানে কী? | get_help | ✓ | ✓ | যা কিনবেন তার দাম, সাথে আনুষঙ্গিক খরচ ও নিরাপত্তা-টাকা যোগ করে, তা থেকে আপনার হাতে থাকা নিরাপদ টাকা ও অন্য নিশ্চিত টাকা বাদ দিলে যা থাকে — সেটিই গ্যাপ। চাওয়া ট |
| help:what_is_reserve | en | reserve mane ki | get_help | ✓ | ✓ | The cash you want to keep after every installment. The check looks at whether your cash falls below it on any due date. |
| help:how_to_record | bn | বিক্রি কীভাবে লিখব? | get_help | ✓ | ✓ | প্রতিটি বিক্রি, কেনা ও খরচ "যোগ করুন" থেকে লিখুন। বাকিতে বিক্রি আলাদা লিখুন — টাকা পেলে "বাকি আদায়" লিখুন। ঋণ পাওয়া টাকা বিক্রি নয়। |
| multi | en | What did I sell this month and what installments are due this week? | get_money_summary/get_upcoming_installments | ✓ | ✓ | This month so far: sales recorded Tk 62,000, business money in Tk 62,000, out Tk 41,560, net Tk 20,440. Known installments in the next 7 days: Tk 0 (0). |
| recent | en | recent hisab gula dao | get_recent_entries | ✓ | ✓ | Your latest entries: • 2026-12-06: expense Tk 4,700 • 2026-12-06: cash purchase Tk 4,970 • 2026-12-06: cash purchase Tk 45,250 • 2026-12-06: cash sale Tk 72,680 |
| assessment | bn | কিস্তি কেন মিলছে না? | get_latest_assessment | ✓ | ✓ | সর্বশেষ যাচাই: কিছু তথ্য বাকি আছে। বাকি: টাকার তথ্যগুলি পূরণ করুন; শোধের প্রস্তাব পুরো করুন; অন্তত ৪ সপ্তাহের বিক্রি আর খরচ লিখুন। এটি আপনার নিজের প্রস্তাবের যা |
| offtopic | en | khela te ke jitlo |  | ✓ | ✓ | I help with your business records, installments, estimates and checks. I cannot help with this question. |
| money_month | en | What are my sales this month? | get_money_summary | ✓ | ✓ | This month so far: sales recorded Tk 1,05,040, business money in Tk 85,140, out Tk 54,000, net Tk 31,140. |
| supplier | en | Am I too dependent on one supplier? | get_supplier_dependency | ✓ | ✓ | 100.0% of your purchases go to Supplier 1. That is a high dependency on one supplier: a problem there can hit your business. |
| season | bn | মৌসুমের সারাংশ দাও | get_season_summary | ✓ | ✓ | এই মৌসুমে পরিকল্পিত খরচ Tk ৬০,০০০। ফসল থেকে আয় Tk ২৮,০৮০ থেকে Tk ৫১,৪০৮ হতে পারে (অনুমান)। কেজিপ্রতি Tk ৪৬.৩০ দামে খরচ ওঠে। |
| news | bn | আমার ব্যবসায় প্রভাব ফেলতে পারে এমন খবর? | get_news_signals | ✓ | ✓ | এখন আপনার এলাকার সাথে মেলে এমন কোনো খবর আমাদের তালিকায় নেই। |
| help:how_news_works | en | news kotha theke ashe | get_help | ✓ | ✓ | From our hand-picked list and a daily automatic news search, shown when it matches your area or your supplier's area. Each item shows its source and date. News  |
| help:what_is_check_status | en | What do the check results mean? | get_help | ✓ | ✓ | Three results: information missing; payments do not fit in the careful case; or ready for a lender to review. It checks your own proposal. Only the lender decid |
