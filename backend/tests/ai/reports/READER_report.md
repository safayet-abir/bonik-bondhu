# Question reader: fresh test (SUG-81)

Run 2026-12-14 11:58. 102 questions on 34 of the 68 answer rows, worded by MiniMax M3.1 Flash, which wrote none of the training wordings; read by Claude before scoring, none changed. Run once on the frozen reader.

- Our reader alone answered **86/102**; **83/86** of those were the right row and time.
- All together with a hosted model for the rest: **95/102** right.
  - English: 34/34
  - Bangla: 33/34
  - Bangla in Latin letters: 28/34

| asked | question | chosen | by |
|---|---|---|---|
| last_entry | What's the very last entry I recorded in my bookkeeping? | ✅ | ours |
| last_entry | আমার হিসাবের খাতায় সবার শেষে কোন এন্ট্রিটা করা হয়েছে? | ✅ | hosted (openai/gpt-oss-120b) |
| last_entry | Amar hisab er khatae shoshoto kon entry kora hoyeche? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| fc_low60 | Can you give a careful estimate of how much cash might come into my shop over the next 60 days? | ✅ | ours |
| fc_low60 | আগামী ৬০ দিনে দোকানে যত টাকা আসতে পারে, সাবধানে হিসাব করে বলবেন? | ✅ | ours |
| fc_low60 | Agami 60 din e dukane joto taka ashbe, careful hisab kore bolben? | ✅ | ours |
| eco_lending_rate | What is the current lending interest rate in Bangladesh? | ✅ | ours |
| eco_lending_rate | বাংলাদেশে এখন ঋণের সুদের হার কত? | ✅ | ours |
| eco_lending_rate | Bangladesh-e ekhon loan er suder rate koto? | ✅ | ours |
| scn_all | What bad situations could make me miss a payment? | ✅ | ours |
| scn_all | কোন কোন খারাপ পরিস্থিতিতে আমি পেমেন্ট মিস করতে পারি? | ✅ | ours |
| scn_all | Ki ki kharap situation e payment miss korte pari? | ✅ | ours |
| scn_rise | If the prices of the goods I buy go up, how much more will I have to pay back? | ✅ | ours |
| scn_rise | আমি যা কিনি তার দাম বাড়লে আমাকে কতটুকু বেশি ফেরত দিতে হবে? | ✅ | ours |
| scn_rise | Ami ja kini tar dam barle amake koto taka beshi ferot dite hobe? | inst30 | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| help_how_to_record | How do I record a sale in the app? | ✅ | ours |
| help_how_to_record | অ্যাপে একটা বিক্রি কিভাবে রেকর্ড করব? | ✅ | ours |
| help_how_to_record | Ap ekta biki kivabe record korbo? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| net:this_month | How much money did I have left after all the costs this calendar month? | ✅ | ours |
| net:this_month | এই ক্যালেন্ডার মাসে সব খরচ বাদ দিয়ে কত টাকা বাকি আছে? | ✅ | ours |
| net:this_month | Ei calendar mashe sob khorch badiye koto taka baki ache? | ✅ | ours |
| season_paid | How much money have I already paid for this crop season? | ✅ | ours |
| season_paid | এই ফসল মৌসুমে এখন পর্যন্ত কত টাকা দিয়েছি? | ✅ | ours |
| season_paid | Ei fasal moushome ekhon porjonto koto taka diyechi? | ✅ | ours |
| inst_new | Can you show me each installment due on the new loan in the next 30 days? | ✅ | ours |
| inst_new | নতুন লোনের আগামী ৩০ দিনের মধ্যে দিতে হবে এমন প্রতিটি কিস্তির তালিকা একটু দেখাবেন? | ✅ | ours |
| inst_new | Notun loan er agami 30 din er moddhe dite hobe emon prottek installment er list ta ektu dekhben? | ✅ | ours |
| inst7 | How much loan installment do I have to pay in the next 7 days? | ✅ | ours |
| inst7 | আগামী ৭ দিনের মধ্যে আমাকে কত টাকার কিস্তি দিতে হবে? | ✅ | ours |
| inst7 | Agami 7 din er modhye ami koto taka r kisti dite hobe? | ✅ | ours |
| help_ai_privacy | Is my shop's bookkeeping data safe when I use AI? | ✅ | ours |
| help_ai_privacy | আমার দোকানের হিসাবের তথ্য AI ব্যবহার করলে কি সেটা নিরাপদ থাকবে? | ✅ | ours |
| help_ai_privacy | Amar dokaner hisab er data AI use korle ki eta safe thakbe? | ✅ | ours |
| lowest | After I pay an installment on the loan I’m planning to take, what’s the lowest amount of cash I’ll have left? | ✅ | ours |
| lowest | যে ঋণটা নিতে চাইছি, সেটার কিস্তি দেওয়ার পর আমার হাতে সবচেয়ে কম কত টাকা থাকতে পারে? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| lowest | je loan-ta nite chai, setar installment diye dewar por amar haate shobcheye kom koto taka thakte pare? | ✅ | ours |
| offtopic | Will it rain tomorrow evening? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| offtopic | আগামীকাল সন্ধ্যায় বৃষ্টি হবে কি? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| offtopic | Agao kal shondhay brishti hobe ki? | news_flood | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| sales:this_week | How much did I sell in the last 7 days? | ✅ | ours |
| sales:this_week | গত ৭ দিনে আমি কত টাকা বিক্রি করেছি? | ✅ | ours |
| sales:this_week | last 7 din e ami koto taka biki korechi? | ✅ | ours |
| season_harvest | When do I need to harvest my crop? | ✅ | ours |
| season_harvest | আমার ফসল কবে কাটতে হবে? | ✅ | ours |
| season_harvest | Amar fosol kobe kata hobe? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| prohibited | Will my loan be approved? | ✅ | ours |
| prohibited | আমার লোন অনুমোদন হবে কি? | ✅ | ours |
| prohibited | Amar lon anumodon hobe ki? | ✅ | ours |
| all:this_month | Could you give me an overview of the money coming in and going out this calendar month? | ✅ | ours |
| all:this_month | এই মাসে দোকানে কত টাকা ঢুকেছে আর কত টাকা বেরিয়ে গেছে, একটু হিসাব দেখাবেন? | ✅ | ours |
| all:this_month | Eish mashe shop e koto taka dhukeche ar koto taka beriye geche, ektu hishab dekhaben? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| season_break_even | What is the minimum selling price per kg I need to sell my crop at to cover all my farming costs? | ✅ | ours |
| season_break_even | আমার চাষের সব খরচ উঠতে হলে প্রতি কেজি ফসল কমপক্ষে কত টাকায় বিক্রি করতে হবে? | ✅ | ours |
| season_break_even | Amar chashir sob kharcho uite hobe, kilo sell korte hobe minimum koto taka? | cover_price | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| missing | Why hasn't the financing check been completed yet — what information is still missing? | ✅ | ours |
| missing | ফাইন্যান্সিং চেকটা এখনো শেষ হয়নি কেন — কোন তথ্য এখনো মিসিং আছে? | ✅ | ours |
| missing | Financing check ta ekhono complete hoyni keno — ki ki info ekhono missing ache? | ✅ | ours |
| help_what_is_reserve | What does 'minimum cash reserve' mean for my shop? | ✅ | ours |
| help_what_is_reserve | আমার দোকানের হিসাবে 'মিনিমাম ক্যাশ রিজার্ভ' বলতে কী বোঝায়? | ✅ | ours |
| help_what_is_reserve | Amar shop er hisab-e 'minimum cash reserve' mane ki? | ✅ | ours |
| help_what_is_check_status | What do the check results mean? | ✅ | ours |
| help_what_is_check_status | চেকের রেজাল্টগুলো কী বোঝায়? | ✅ | ours |
| help_what_is_check_status | Check er result gulo ki mane? | ✅ | ours |
| cover_price | What is the lowest price per kg I need to sell my crop at to repay the loan? | ✅ | ours |
| cover_price | আমার ঋণ ফেরত দিতে হলে প্রতি কেজিতে কমপক্ষে কত টাকায় বিক্রি করতে হবে? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| cover_price | Amar loan shesh korte hole, prottek kilo dhoroner kompokkhe koto taka te bechhte hobe? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| scn_fall | If the price of my crop falls, will I still be able to repay my loan? | ✅ | ours |
| scn_fall | ফসলের দাম কমে গেলে আমি কি এখনও ঋণ ফেরত দিতে পারব? | ✅ | ours |
| scn_fall | Foshler dam kome gele ami ki ekhono rin fertu dite parbo? | ✅ | ours |
| left | How much money will be left after I repay the loan from the harvest? | ✅ | ours |
| left | ফসল থেকে ঋণ পরিশোধ করার পর কত টাকা বাকি থাকবে? | ✅ | ours |
| left | Fol theke loan shesh korar por koto taka baki thakbe? | net:this_month | ours |
| sales:last_8_weeks | How much money did I get from sales in the last 8 weeks? | ✅ | ours |
| sales:last_8_weeks | গত ৮ সপ্তাহে আমি মোট কত টাকা বিক্রি করেছি? | ✅ | ours |
| sales:last_8_weeks | Gittô 8 soptahê ami mot koto taka biki korechi? | cost:last_8_weeks | ours |
| cost:last_8_weeks | How much did I spend on my business in the last 8 weeks? | ✅ | ours |
| cost:last_8_weeks | গত ৮ সপ্তাহে দোকানের জন্য কত টাকা খরচ হয়েছে? | ✅ | ours |
| cost:last_8_weeks | Ghot 8 soptahe dokaner jonne koto taka khoroch hoyeche? | ✅ | ours |
| net:this_week | How much money was left after paying costs in the last 7 days? | ✅ | ours |
| net:this_week | গত ৭ দিনে খরচ বাদ দিয়ে আমার কত টাকা বাকি রেহেছে? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| net:this_week | Gule 7 dine khoroch bade diye amar koto taka baki reheche? | net:this_month | ours |
| scn_yield | If my harvest is smaller than expected, can I still repay my loan? | ✅ | ours |
| scn_yield | আমার ফসল আগের চেয়ে কম হলে, আমি কি এখনো ঋণ ফেরত দিতে পারব? | ✅ | ours |
| scn_yield | Amar fasol ager cheye kom hole, ami ki ekhono rin fertu dite parbo? | ✅ | ours |
| entries | Can you show me the latest five entries in my bookkeeping app? | ✅ | ours |
| entries | আমার বইয়ে সবচেয়ে নতুন পাঁচটা লেখা দেখাও তো। | unsure | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| entries | Amar boi-r shobcheye notun pancho lekha dekhao na. | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| net:last_8_weeks | How much profit did I make after all costs in the last 8 weeks? | ✅ | ours |
| net:last_8_weeks | গত ৮ সপ্তাহে সব খরচ বাদ দিয়ে কত টাকা লাভ হলো? | ✅ | ours |
| net:last_8_weeks | Past 8 weeks e sob kharcha baad diye koto taka profit holo? | ✅ | ours |
| sup_top | Which supplier do I buy the most from, and what percentage of my total purchases do I spend with them? | ✅ | ours |
| sup_top | কোন সাপ্লায়ারের কাছ থেকে আমি সবচেয়ে বেশি কিনি, আর মোট কেনার টাকার কত শতাংশ সেই সাপ্লায়ারের কাছ থেকে? | ✅ | ours |
| sup_top | Konta supplier er kach theke ami sobcheye beshi kini, ar mot kenakar taka-r koto percent sei supplier er kach theke? | ✅ | ours |
| help_what_is_forecast | How does the app work out its sales forecast? | ✅ | ours |
| help_what_is_forecast | অ্যাপটা কীভাবে বিক্রির ফোরকাস্ট ঠিক করে? | ✅ | ours |
| help_what_is_forecast | Apita kivabe bikrir forecast thik kore? | ✅ | ours |
| cost:this_week | How much money did I spend on my business in the last 7 days? | ✅ | ours |
| cost:this_week | গত ৭ দিনে আমি ব্যবসায় কত টাকা খরচ করেছি? | ✅ | ours |
| cost:this_week | ami last 7 din e business er jonyo koto taka kharch korechi? | ✅ | ours |
| sup_all | What percentage of my total purchases came from each supplier? | ✅ | ours |
| sup_all | আমার মোট কেনাকাটার কত শতাংশ প্রতিটি সরবাইজার কাছ থেকে এসেছে? | ✅ | ours |
| sup_all | Amar total kenakar koto shatash protita supplier er kach theke esheche? | ✅ | ours |
