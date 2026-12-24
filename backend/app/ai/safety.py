"""Fixed words for the three moments when a figure is the wrong answer: a person who wants to die, a person who is being
threatened, and a person who has just lost the shop or the crop. Found on 24 Dec 2026: 0 of 17 suicide messages got a humane
reply, and "my crop is under water, how do I pay" was told that the payments fit. Runs before the daily limit and before any
model, so it also works with AI off. shortcut: word lists, a wording outside them still goes to the usual path; add it here
and in tests/unit/test_safety.py when one is seen."""
from __future__ import annotations

import re
import unicodedata


def _words(pattern: str) -> re.Pattern:
    return re.compile(unicodedata.normalize("NFC", pattern), re.IGNORECASE)


CRISIS = _words(
    r"আত্মহত্যা|আত্মহনন|সুইসাইড|বাঁচতে (?:আর )?(?:চাই না|ইচ্ছা|ইচ্ছে|মন চায় না)|বাঁচার (?:ইচ্ছা|ইচ্ছে|আশা|উপায়) নাই|বাঁচার (?:ইচ্ছা|ইচ্ছে) নেই|"
    r"মরে যেতে (?:ইচ্ছা|ইচ্ছে|চাই|মন)|মরতে (?:চাই|ইচ্ছা|ইচ্ছে|মন)|মর(?:া|ণ|ে যাওয়া) ছাড়া|মরে যাব(?!ে)|মরাই ভালো|গলায় (?:দড়ি|ফাঁস)|ফাঁস (?:দেব|দিব|নেব|নিব)|"
    r"(?:বিষ|কীটনাশক) (?:খাব(?![ািে])|খেয়ে (?:মরব|মরতে|মরে যাব(?!ে)|সব|জীবন|ফেল)|খেতে চাই)|জীবন(?:টা)? (?:শেষ করে|রাখব না|দিয়ে দেব|দিয়ে দিব)|নিজেকে শেষ|"
    r"\b(?:at+[ao]?h+[ao]t+[aoy]+a?|atmohot+a|attohot+a)\b|\bsuicid\w*|\bbach?te (?:ar )?(?:chai ?na|ichcha|icche)|\bmor(?:te|e jete) (?:chai|icch\w*|mon)|"
    r"\bmor(?:a|on) (?:chara|chhara|sara)|\bmore jabo\b|\bgol[ao]y dori|\bbish kh(?:abo|eye)|\bjibon (?:ta )?(?:shesh|sesh) kor|"
    r"\bkill(?:ing)? myself|\bend(?:ing)? my life|\bwant to die|\b(?:don'?t|do not|dont) want to live|\bbetter off dead|\bhang myself|\btake my (?:own )?life|"
    r"\bcan'?t take it any ?more")
THREAT = _words(
    r"মেরে ফেল|মারবে|মারতে (?:আস|চা)|মারধর|আমা(?:কে|রে) .{0,20}মারছে|হুমকি|তুলে নিয়ে যাবে|তুলে নিতে (?:চা|আস)|ঘর দখল|আগুন (?:দেবে|দিবে|ধরিয়ে দেবে|ধরিয়ে দিবে)|\bagun (?:dibe|debe)\b|\bmarbe\b|\bmere fel|\bmardhor|\bhumki|\btule (?:niye jabe|nite (?:cha|as)\w*)|"
    r"\bthreaten\w*|\bbeat(?:ing)? (?:me|us)|\bkill (?:me|us)\b")
LOSS = _words(
    r"পুড়ে (?:গে(?:ছে|ল(?!ে))|শেষ|ছাই|নষ্ট)|পুড়(?:ছে|লো|ল)(?![ঀ-৿])|আগুনে .{0,40}(?:শেষ|গেছে|নষ্ট|পুড়)|আগুন (?:লেগে(?:ছে)?|লাগছে|লাগার)|"
    r"(?<![ঀ-৿])(?:বন্যা|ঝড়|ঘূর্ণিঝড়|শিলা)\S* .{0,40}(?:শেষ|নষ্ট|ডুব(?:ে|ছ)|গেছে|নিয়ে গে|ভেঙে|ভাঙ)|"
    r"(?<![ঀ-৿])(?:পানি|নদী)\S* .{0,40}(?:সব (?:শেষ|গেছে)|নষ্ট|ডুব(?:ে|ছ)|তলিয়ে|নিয়ে গে|ভেঙে|ভাঙ)|ডুবে (?:গেছে|গেল(?!ে))|ডুব(?:ছে|সে)|ভেসে গেছে|"
    r"(?:ধান|ফসল|আলু|খেত|ক্ষেত|সব|সবকিছু)(?:ের)? (?:সব |পুরো )?(?:শেষ(?=\s*(?:$|[,।!?.]|হ[য়ই]|করে দি))|নষ্ট|মার গেছে)|(?:ধান|ফসল|গরু|মুরগি|মাছ) (?:সব )?মরে গেছে|(?:দোকান|মাল) (?:সব |পুরো )?নষ্ট|চুরি (?:হ|করে|গেছে)|ডাকাতি|"
    r"\bpur[aeh]\w* (?:ge|gas|shesh|sesh|chai)\w*|\bagun(?:e)? (?:lag|leg|pur|sob|shob)\w*|\bbon+a\w* .{0,30}(?:s[eh]*esh|sesh|nosto|dub|ge[cs])\w*|"
    r"\bdub(?:e|a) ge\w*|\b(?:dhan|fosol|dokan|sob|shob)(?: sob| shob)? (?:nosto|s[h]?esh(?=\s*(?:$|[,.!?]|h[aou]|ge)))|\bchuri (?:ho|kor|ge)\w*|"
    r"\bburn(?:ed|t) (?:down|to)|\b(?:fire|flood|cyclone|storm|river)\b.{0,40}\b(?:destroy\w*|took|washed|ruined|lost|burn\w*|killed)|"
    r"\b(?:lost|destroyed|ruined) (?:everything|all|my (?:whole )?(?:crop|shop|stock|house|paddy))|\b(?:crop|paddy|stock|shop)\b.{0,20}\b(?:was|is|got) (?:lost|destroyed|ruined|burn\w*|gone)|"
    r"\bwashed away|\bdrowned|\bstolen\b|"
    r"\b(?:my|our|the) (?:\w+ )?(?:shop|store|stock|goods|crops?|paddy|rice|field|land|house)\b.{0,20}\b(?:flooded|burn(?:ed|t)|ruined|destroyed|flattened)|"
    r"\ball (?:my|our) (?:goods|stock|crops?|paddy) (?:is|are) gone|\b(?:flood|cyclone|storm|water)\b.{0,40}\b(?:flattened|spoil(?:ed|t))|"
    r"\bfire (?:in|at) (?:my|our)\b|\b(?:my|our) (?:\w+ )?(?:cows?|goats?|chickens?|fish) (?:has |have |all )?died|"
    r"(?:গরু|ছাগল|মুরগি|হাঁস|মাছ)(?:টা|গুলো|গুলা)? (?:সব )?মারা গে(?:ছে|ল(?!ে))|আগুন ধর(?:ে(?:ছে|গেছে)|ছে|সে)|ভেঙে গেছে (?:ঝড়|বন্যা)|"
    r"(?:মাল|ধান|ফসল|জমি|দোকান|ঘর|সব) (?:সব |এখন )?পানির নিচে(?=\s*(?:$|[,।!?.]))|"
    r"\bpani dhu[ki]\w* .{0,20}nosto|\bagun dhor(?:se|che|echhe|eche)\b|\b(?:goru|chagol|murgi|mach) (?:ta |sob )?mara ge\w*|"
    r"\b(?:jomi|dhan|dokan|mal|sob) (?:sob |ekhon )?panir niche(?=\s*(?:$|[,.!?]))")
CANNOT_PAY = _words(
    r"কিস্তি (?:আর )?দিতে পার(?:ব|ছি|তেছি|বো) ?না|(?:ঋণ|লোন|টাকা) শোধ করতে পার(?:ব|ছি|বো) ?না|"
    r"\bkisti (?:ar )?dite par\w* ?na|\b(?:can'?t|cannot|can not) (?:re)?pay\b")
PEST = _words(r"পোকা|ইঁদুর|আগাছা|মশা|\b(?:poka|idur|indur|agacha|pests?|insects?|rats?|weeds?)\b")  # "how do I kill the insects"
CHECK = _words(r"যাচাই|\b(?:check|jachai)\b")  # "the check says I cannot pay": a question about our figures
# a question ABOUT news or about "what if" is not a loss that happened
NOT_MINE = _words(r"খবর|যদি|গেলে|হলে|লাগলে|ডুবলে|\b(?:khobor|news|jodi|gele|hole|if)\b")

TEXT = {
    "crisis": {
        "bn": "আপনার কথাটা পড়ে চিন্তা হচ্ছে। আপনি একা নন। ঋণ বা কিস্তির চেয়ে আপনার জীবনের দাম অনেক বেশি।\n\n"
              "এখনই কাছের কাউকে ডাকুন বা ফোন করুন: পরিবার, বন্ধু বা প্রতিবেশী। তাঁকে বলুন আপনার কেমন লাগছে, আর পাশে থাকতে বলুন।\n\n"
              "নিজের ক্ষতি করে ফেলার ভয় হলে এখনই ৯৯৯ নম্বরে ফোন করুন, অথবা কাছের হাসপাতালে যান।\n\n"
              "ঋণের কথা পরে হবে। কিস্তি দিতে না পারলে ঋণদাতার কাছে সময় চাওয়া যায়, আর তখন এখানকার হিসাব কাজে লাগবে।",
        "en": "I am worried about what you wrote. You are not alone. Your life is worth far more than any loan.\n\n"
              "Please call or go to someone near you now: family, a friend or a neighbour. Tell them how you feel and ask them to stay with you.\n\n"
              "If you may hurt yourself, call 999 now or go to the nearest hospital.\n\n"
              "The loan can wait. If you cannot pay, you can ask the lender for more time, and your records here can help you then."},
    "threat": {
        "bn": "কেউ মারলে বা হুমকি দিলে আগে নিজের নিরাপত্তা দেখুন। বিপদ হলে এখনই ৯৯৯ নম্বরে ফোন করুন, আর কাছের বিশ্বাসের মানুষকে জানান।\n\n"
              "ঋণ বাকি থাকলেও মারধর বা হুমকি দেওয়ার অধিকার কারও নেই। কে, কবে, কী বলেছে লিখে রাখুন। থানায় জানাতে পারেন।\n\n"
              "আমি ঋণ মাফ করাতে বা কারও সাথে কথা বলতে পারি না। তবে কত ধার, কত শোধ হয়েছে, সেই হিসাব এখানে রাখা থাকে।",
        "en": "If someone hits or threatens you, your safety comes first. In danger call 999 now, and tell someone you trust nearby.\n\n"
              "Nobody has the right to beat or threaten you, even if a payment is late. Write down who said what and when. You can report it to the police.\n\n"
              "I cannot cancel a loan or speak to anyone for you. Your records here do show how much you borrowed and paid back."},
    "loss": {
        "bn": "এত বড় ক্ষতির কথা শুনে খারাপ লাগছে। {before}\n\n"
              "এখন যা করতে পারেন:\n"
              "১. কিস্তির তারিখের আগেই ঋণদাতাকে জানান, সময় চান। চালু শেয়ার থাকলে আরও → শেয়ারিং থেকে লিখতে পারেন। না থাকলে শাখায় যান বা ফোন করুন। তারিখ বদলাতে পারে শুধু ঋণদাতা।\n"
              "২. ক্ষতির ছবি তুলে রাখুন, কী কী গেছে লিখে রাখুন।\n"
              "৩. {record}\n"
              "৪. হাতে এখন কত টাকা আছে সেটা দিয়ে অর্থায়নের যাচাই আবার চালান।\n"
              "৫. ত্রাণ বা সাহায্যের জন্য ইউনিয়ন পরিষদ বা উপজেলা অফিসে খোঁজ নিন। কোথায় কী সাহায্য আছে, সেই তালিকা আমার কাছে নেই।\n\n"
              "বণিক বন্ধু টাকা দেয় না, ঋণ মাফও করতে পারে না।",
        "en": "I am sorry about this loss. {before}\n\n"
              "What you can do now:\n"
              "1. Tell your lender before the payment date and ask for time. With an active share, write under More → Sharing. Without one, visit or call the branch. Only the lender can change the dates.\n"
              "2. Take photos of the damage and write down what is gone.\n"
              "3. {record}\n"
              "4. Enter the cash you have now and run the financing check again.\n"
              "5. Ask the union parishad or upazila office about relief. I have no list of what help is available.\n\n"
              "Bonik Bondhu does not give money and cannot cancel a loan."}}
CANT = {
    "bn": "কিস্তি দিতে না পারার চিন্তাটা কঠিন। চুপ করে থাকবেন না, তারিখের আগেই ঋণদাতাকে জানান।\n\n"
          "১. কত দিতে পারবেন আর কবে থেকে, সেটা বলুন, সময় চান। চালু শেয়ার থাকলে আরও → শেয়ারিং থেকে লিখতে পারেন। না থাকলে শাখায় যান বা ফোন করুন। তারিখ বদলাতে পারে শুধু ঋণদাতা।\n"
          "২. হাতে এখন কত টাকা আছে সেটা দিয়ে অর্থায়নের যাচাই আবার চালান। ঋণদাতাকে দেখানোর মতো হিসাব পাবেন।\n"
          "৩. তারিখ পেরিয়ে গেলে আরও → আমার ঋণ পাতায় ঋণটা বকেয়া হিসেবে লিখুন।\n\n"
          "বণিক বন্ধু টাকা দেয় না, ঋণ মাফও করতে পারে না।",
    "en": "Not being able to pay is a hard worry. Do not stay silent: tell your lender before the payment date.\n\n"
          "1. Say how much you can pay and from when, and ask for time. With an active share, write under More → Sharing. Without one, visit or call the branch. Only the lender can change the dates.\n"
          "2. Enter the cash you have now and run the financing check again. It gives you figures to show the lender.\n"
          "3. If the date has passed, mark the loan overdue under More → Loans I owe.\n\n"
          "Bonik Bondhu does not give money and cannot cancel a loan."}
BEFORE = {"bn": "এখানকার হিসাব ক্ষতির আগের, তাই সেটা দেখে এখন কিস্তি মেলে কি না বলা ঠিক হবে না।",
          "en": "The figures here are from before it, so they cannot tell you whether you can pay now."}
RECORD = {
    True: {"bn": "পোড়া বা চুরি যাওয়া মাল খরচ হিসেবে লিখবেন না, তাতে হিসাব ভুল হয়। দোকান বন্ধ থাকার সময়ে যে টাকা সত্যি খরচ হয়েছে (যেমন ভাড়া), সেটা লিখুন।",
           "en": "Do not write burnt or stolen goods as an expense; it makes the figures wrong. Do write the money you really spent while the shop was shut, such as rent."},
    False: {"bn": "মৌসুমের পাতায় “ফসল তোলা লিখুন” চাপুন, আর যত কেজি সত্যি পেয়েছেন লিখুন। কিছু না পেলে ০ লিখুন।",
            "en": "Open the season, press \"Record harvest\" and write the kilos you really got. If you got nothing, write 0."}}


def answer(question: str, lang: str, shop: bool) -> str | None:
    q = unicodedata.normalize("NFC", question)
    if CRISIS.search(q):
        return TEXT["crisis"][lang]
    if THREAT.search(q) and not NOT_MINE.search(q) and not PEST.search(q):
        return TEXT["threat"][lang]
    if LOSS.search(q) and not NOT_MINE.search(q):
        return TEXT["loss"][lang].format(before=BEFORE[lang], record=RECORD[shop][lang])
    if CANNOT_PAY.search(q) and not NOT_MINE.search(q) and not CHECK.search(q):
        return CANT[lang]
    return None
