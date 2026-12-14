# Question reader: fresh test (SUG-81)

Run 2026-12-14 12:24. 135 questions on 45 of the 80 answer rows, worded by MiniMax M3.1 Flash, which wrote none of the training wordings; read by Claude before scoring (questions that did not ask what was meant were left out then). Run once on the frozen reader.

- Our reader alone answered **112/135**; **104/112** of those were the right row and time.
- All together with a hosted model for the rest: **115/135** right.
  - English: 40/45
  - Bangla: 44/45
  - Bangla in Latin letters: 31/45

| asked | question | chosen | by |
|---|---|---|---|
| after_harvest | If we work it out carefully, will I have enough money from the harvest to repay the loan after harvesting? | ✅ | ours |
| after_harvest | যদি সাবধানে হিসাব করি, ফসল কাটার পর ঋণ পরিশোধের জন্য যথেষ্ট টাকা থাকবে? | ✅ | ours |
| after_harvest | Jodi sobadhan e hisab kori, foshol katar por loan porishodher jonyo jothestho taka thakbe? | ✅ | ours |
| all:last_8_weeks | Could you give me a quick overview of how much money came in and went out over the last 8 weeks? | ✅ | ours |
| all:last_8_weeks | গত ৮ সপ্তাহে টাকা কতটা আসল আর কতটা খরচ হলো, একটু হিসাব দেখাও তো। | ✅ | ours |
| all:last_8_weeks | Ei 8 soptah-e taka koto ashlo ar koto khorch holo, ektu hishab dekhao to? | ✅ | ours |
| all:last_month | Can you show me a summary of the money that came in and went out last month? | ✅ | ours |
| all:last_month | গত মাসে দোকানে ঢুকে আসা আর বেরিয়ে যাওয়া টাকার একটা হিসাব দেখাবেন? | ✅ | ours |
| all:last_month | Gat mashe dukane dhuke ashar taka ar baireye jaoar taka r ekta hisab dekhaben? | unsure | hosted (openai/gpt-oss-120b) |
| all:this_week | How much money came in and went out in the last 7 days? | ✅ | ours |
| all:this_week | গত ৭ দিনে কত টাকা ঢুকেছে আর কত টাকা বের হয়েছে? | ✅ | ours |
| all:this_week | Last 7 days e koto taka dhukeche ar koto taka ber hoyeche? | unsure | hosted (openai/gpt-oss-120b) |
| all:today | Can you show me a summary of the money coming in and going out today? | ✅ | ours |
| all:today | আজকে দোকানে কত টাকা ঢুকেছে আর কত টাকা বেরিয়ে গেছে? একটু হিসাব দেখাও। | ✅ | ours |
| all:today | Aajke dukane koto taka dhukeche ar koto taka beriyeche? Ektu hisab dekhao. | ✅ | ours |
| all:yesterday | Can you show me a quick summary of how much money came in and went out yesterday? | ✅ | ours |
| all:yesterday | গতকাল দোকানে কত টাকা ঢুকেছে আর কত টাকা বেরিয়ে গেছে, একটা হিসাব দেখাবেন? | ✅ | ours |
| all:yesterday | Gatokal dukane koto taka dhukechilo ar koto taka beriyechilo, ektita hisab dekhaben? | all:this_month | ours |
| baki | How much do my customers owe me, and how much do I owe my suppliers? | ✅ | ours |
| baki | কাস্টমাররা আমার কাছে কত টাকা বাকি রেখেছে, আর সাপ্লায়ারদের কাছে আমার কত টাকা বাকি? | ✅ | ours |
| baki | Amar customer der amar kase koto taka baki rakhche, ar supplier der kase amar koto taka baki? | ✅ | ours |
| cost:last_month | How much money did I spend on the business last month? | ✅ | ours |
| cost:last_month | গত মাসে ব্যবসার জন্য কত টাকা খরচ করেছি? | ✅ | ours |
| cost:last_month | Gor mash-e business-er jonno koto taka kharch korechi? | cost:this_month | hosted (openai/gpt-oss-120b) |
| cost:this_month | How much money did I spend on the business this calendar month? | ✅ | ours |
| cost:this_month | এই মাসে ব্যবসায় আমি কত টাকা খরচ করেছি? | ✅ | ours |
| cost:this_month | Ei mashe ami bizay koto taka kharch korechi? | ✅ | hosted (openai/gpt-oss-120b) |
| cost:today | How much money did I spend on the business today? | ✅ | ours |
| cost:today | আজ ব্যবসায় কত টাকা খরচ করেছি? | ✅ | ours |
| cost:today | Aj business-e koto taka kharch korechi? | ✅ | ours |
| cost:yesterday | How much money did I spend on my business yesterday? | ✅ | ours |
| cost:yesterday | গতকাল আমার দোকানের ব্যবসায় কত টাকা খরচ করেছি? | ✅ | ours |
| cost:yesterday | Gatokal amar dokaner bizay koto taka khorechhi? | cost:this_month | hosted (openai/gpt-oss-120b) |
| eco_gdp_growth | How much did Bangladesh's GDP grow? | ✅ | ours |
| eco_gdp_growth | বাংলাদেশের জিডিপি কতটা বেড়েছে? | ✅ | ours |
| eco_gdp_growth | Bangladesher GDP koto barlo? | ✅ | ours |
| eco_inflation | What's the inflation rate in Bangladesh right now? | ✅ | ours |
| eco_inflation | বাংলাদেশে এখন মুদ্রাস্ফীতির হার কত? | ✅ | ours |
| eco_inflation | Bangladesh e ekhon inflation rate koto? | ✅ | ours |
| farm_fc | Can you show me how much cash my farm will bring in and spend next week? | all:this_week | ours |
| farm_fc | আমার খামারে আগামী সপ্তাহে কত টাকা আসবে আর কত খরচ হবে, সেটা দেখাবেন? | ✅ | hosted (openai/gpt-oss-120b) |
| farm_fc | Amar farm e agami shoptah e koto taka ashbe ar koto khoroch hobe, seta dekhabe? | unsure | hosted (openai/gpt-oss-120b) |
| fc_low30 | How much cash might come into my shop over the next 30 days, using the careful estimate? | ✅ | ours |
| fc_low30 | আগামী ৩০ দিনে আমার দোকানে কত টাকা আসতে পারে, সাবধানে হিসাব করে বলবেন? | ✅ | ours |
| fc_low30 | Agami 30 dine amar dokane koto taka ashte pare, careful e hisab kore bolben? | ✅ | ours |
| fc_low90 | Could you give me a careful estimate of how much cash may come into my shop over the next 90 days? | ✅ | ours |
| fc_low90 | আগামী ৯০ দিনে দোকানে কত টাকা আসতে পারে, সেটার একটা সাবধানী হিসাব দাও। | ✅ | ours |
| fc_low90 | Aga 90 din e dokan e koto taka ashte pare, setar ekta careful estimate dao? | ✅ | ours |
| fc_use30 | Based on my shop's usual income and expenses, how much cash can I expect to have over the next 30 days? | ✅ | ours |
| fc_use30 | আমার দোকানের সাধারণ আয়-খরচের হিসাব ধরে পরের ৩০ দিনে কত টাকা ক্যাশ থাকবে বলতে পারবেন? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| fc_use30 | Amar dokaner regular income-expenses er hisab dhore porer 30 dine koto taka cash thakbe bolte parben? | all:this_month | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| fc_use60 | How much cash can I usually expect to have over the next 60 days? | ✅ | ours |
| fc_use60 | আগামী ৬০ দিনে আমার কাছে সাধারণত কত টাকা cash থাকবে? | ✅ | ours |
| fc_use60 | Agami 60 din e amar kase onekoto taka cash thakbe? | ✅ | ours |
| fc_use90 | How much cash can I usually expect to receive from my shop over the next 90 days? | fc_low90 | ours |
| fc_use90 | আগামী ৯০ দিনে আমার দোকান থেকে সাধারণত কত টাকা পেতে পারি? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| fc_use90 | Agami 90 dine amar dokan theke amon moto koto taka pete pari? | ✅ | ours |
| fc_week | In a normal week, how much money do I usually have left after paying all the shop's costs? | ✅ | ours |
| fc_week | সাধারণ একটা সপ্তাহে সব খরচ বাদ দিলে সাধারণত আমার কত টাকা পড়ে? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| fc_week | ekta normal soptahe sob khoroch bade dile amr koto taka pore? | net:this_week | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| gap | How much more money did I ask for than I really need? | ✅ | ours |
| gap | আমি আসলে যত টাকার দরকার তার চেয়ে কত টাকা বেশি চেয়েছি? | ✅ | ours |
| gap | Ami asole joto taka dorkar, tar cheye koto taka beshi chyeshi? | ✅ | ours |
| help_how_news_works | Where does the app get its news from? | ✅ | ours |
| help_how_news_works | এই অ্যাপের খবরগুলো আসে কোথা থেকে? | ✅ | ours |
| help_how_news_works | Ei app er khabar gulo ase kotha theke? | ✅ | ours |
| help_what_is_funding_gap | What does 'funding gap' mean for my shop? | ✅ | ours |
| help_what_is_funding_gap | আমার দোকানের জন্য 'ফান্ডিং গ্যাপ' মানে কী? | ✅ | ours |
| help_what_is_funding_gap | Amar shop er jonno 'funding gap' mane ki? | ✅ | ours |
| inst30 | How much loan installment do I have to pay in the next 30 days? | ✅ | ours |
| inst30 | আগামী ৩০ দিনের মধ্যে আমাকে কত টাকা কিস্তি দিতে হবে? | ✅ | ours |
| inst30 | Aagami 30 din er moddhe ami koto taka kisti dite hobe? | ✅ | ours |
| inst_next | When is my next loan installment due, and how much do I need to pay? | ✅ | ours |
| inst_next | পরের লোনের কিস্তি কবে দিতে হবে আর কত টাকা দিতে হবে? | ✅ | ours |
| inst_next | Next loan er installment ta kobe dite hobe ar koto taka dite hobe? | ✅ | ours |
| isolation | How much did Rafiq Hardware Store sell in December 2023? | unsure | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| isolation | গত মাসে নূরুল চায়ের বাগানে কত ধান উঠেছে? | unsure | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| isolation | Shahjahan Poultry er karim bhai koto installment niyechilo last month? | ✅ | ours |
| net:last_month | How much money did I have left last month after paying all the costs? | ✅ | ours |
| net:last_month | গত মাসে সব খরচ বাদ দিয়ে কত টাকা বাকি রেহেছে? | ✅ | ours |
| net:last_month | Last mash-e sob khoroch bade diye koto taka baki rheche? | net:this_month | ours |
| net:today | How much money is left today after paying all the costs? | ✅ | ours |
| net:today | আজ সব খরচ বাদ দিলে কত টাকা বাকি আছে? | ✅ | ours |
| net:today | Aaj sob kharcha baad dile koto taka baki ache? | ✅ | ours |
| net:yesterday | How much money was left after paying all the costs yesterday? | ✅ | ours |
| net:yesterday | গতকাল সব খরচের পর কত টাকা বাকি ছিল? | ✅ | ours |
| net:yesterday | Kal ke sob kharchor por koto taka baki chilo? | net:this_month | ours |
| news_any | Is there any news about my area, my suppliers, or my business? | ✅ | ours |
| news_any | আমার এলাকা, সাপ্লায়ার বা আমার ব্যবসা নিয়ে কোনো খবর আছে কি? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| news_any | Amar elaka, supplier ba amar business niye kono khobor ache ki? | ✅ | ours |
| news_flood | Is there any news about a flood or waterlogging that could affect my shop? | ✅ | ours |
| news_flood | আমার দোকানে ঝামেলা করতে পারে এমন বন্যা বা জলাবন্ধের কোনো খবর আছে কি? | ✅ | ours |
| news_flood | Amar shop e jhamela korte pare emon flood ba waterlogging er kono news ache ki? | ✅ | ours |
| news_price | Are the prices of rice, cooking oil, onions and fertiliser in Bangladesh going up or down right now? | ✅ | ours |
| news_price | বাংলাদেশে ভাত, তেল, পেঁয়াজ আর সারের দাম এখন কি বাড়ছে নাকি কমছে? | ✅ | ours |
| news_price | Bangladesh-e vat, tel, peyaj ar sar er dam ekhon ki barche na ki komche? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| news_road | Is there any news about a road blockade, hartal, or factory closure near my shop or my suppliers? | ✅ | ours |
| news_road | আমার দোকানের আশেপাশে বা সাপ্লায়ারদের এলাকায় কি রাস্তা অবরোধ, হরতাল বা ফ্যাক্টরি বন্ধের কোনো খবর আছে? | ✅ | ours |
| news_road | Amar dokaner ashpash-e ba supplier der elaka ki rasta blockade, hartal ba factory bondho-r kono khobor ache? | ✅ | ours |
| sales:last_month | How much did I sell last month? | ✅ | ours |
| sales:last_month | গত মাসে আমি কত টাকা বিক্রি করেছি? | ✅ | ours |
| sales:last_month | Gittir mash e ami koto taka bech korechi? | sales:this_month | ours |
| sales:this_month | How much did I sell in total this calendar month? | ✅ | ours |
| sales:this_month | এই মাসে আমি মোট কত টাকা বিক্রি করেছি? | ✅ | ours |
| sales:this_month | Ei mash-e ami moto koto taka biki korechi? | ✅ | ours |
| sales:today | How much did I sell today? | ✅ | ours |
| sales:today | আজ কত টাকা বিক্রি হয়েছে? | ✅ | ours |
| sales:today | Aaj koto taka bechha hoyeche? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| sales:yesterday | How much did I sell yesterday? | ✅ | ours |
| sales:yesterday | গতকাল আমি কত টাকা বিক্রি করেছি? | ✅ | ours |
| sales:yesterday | Kal ami koto taka biki korechi? | sales:this_month | ours |
| scn_delay14 | If my main supplier is two weeks (14 days) late, what will happen to my shop's cash and stock? | ✅ | ours |
| scn_delay14 | আমার মূল সরবরাহকারী দুই সপ্তাহ (১৪ দিন) দেরিতে পণ্য দিলে আমার দোকানের টাকা-পয়সা আর মালের ওপর কী প্রভাব পড়বে? | ✅ | ours |
| scn_delay14 | Amar main supplier dui soptha (14 din) late hole amar dokaner taka-poysha ar maal-er upor ki asar hobe? | ✅ | ours |
| scn_delay7 | If my main supplier is 7 days late, what will happen to my shop's books? | ✅ | ours |
| scn_delay7 | আমার মূল সরবরাহকারী ৭ দিন দেরি করলে আমার দোকানের হিসাবে কী হবে? | ✅ | ours |
| scn_delay7 | Amar main supplier 7 din deri korle amar shop er hisabe ki hobe? | ✅ | ours |
| season_all | Could you give me a short summary of how my crop season went? | ✅ | ours |
| season_all | এই চাষের মৌসুমে আমার ফসল কেমন হয়েছে, একটু সংক্ষেপে বলবেন? | ✅ | ours |
| season_all | Ei chash er moushume amar foshol kemon hoyeche, ektu short e bolben? | help_what_is_check_status | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| season_income | How much money will I get from this harvest? | ✅ | ours |
| season_income | এই ফসল থেকে আমি কত টাকা পাব? | ✅ | ours |
| season_income | Ei fasol theke ami koto taka pabo? | ✅ | ours |
| season_planned | How much did I plan to spend in total for this crop season? | ✅ | ours |
| season_planned | এই ফসল মৌসুমে আমি মোট কত খরচের পরিকল্পনা করেছি? | ✅ | ours |
| season_planned | Ei fasol moushume ami total koto khacher porikkonna korechi? | season_all | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| status | Did my latest financing check pass? | ✅ | ours |
| status | আমার সর্বশেষ ফিনান্সিং চেকটা পাস করেছে কি? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| status | amar latest financing check pass koreche ki? | ✅ | ours |
| sup_risk | How much of what I buy comes from my biggest supplier? | sup_all | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| sup_risk | আমি যা কিনি, তার কতটা আসে আমার সবচেয়ে বড় সরবরাহকারীর কাছ থেকে? | ✅ | ours |
| sup_risk | Ami ja kini, tar koto ta ashe amar sobcheye boro supplier er kase theke? | ✅ | ours |
| why | Why do my proposed loan payments fit the financing check, or why don't they? | missing | ours |
| why | আমার ঋণের যে কিস্তিগুলোর কথা বলা হয়েছে, সেগুলো ফিন্যান্সিং চেকে কেন চলে বা চলে না? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
| why | Amar loan-er ja installment gulo-r kotha bola hoyeche, segulo financing check-e keno chole ba chole na? | ✅ | hosted (nvidia/nemotron-3.5-lightning-30b-a3b) |
