"""Deterministic answers (AI doc §8.4; FR-ADV-07). Used for the help chips,
when no LLM is available, and when an LLM reply fails the grounding check.
Built only from tool data, so every number is grounded by construction."""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal

from .grounding import BN_DIGITS
from .tools import Toolbox

QUICK = ("next_week_installments", "money_this_month", "forecast_status", "assessment_status",
         "supplier_dependency", "news_latest", "economy")
TOOL_FOR = {"get_upcoming_installments": "next_week_installments", "get_money_summary": "money_this_month",
            "get_latest_forecast": "forecast_status", "get_latest_assessment": "assessment_status",
            "get_scenarios": "assessment_status", "get_supplier_dependency": "supplier_dependency",
            "get_news_signals": "news_latest", "get_economy_context": "economy", "get_market_prices": "market_prices"}
# The model answered without opening the records and failed the check: pick the fixed answer from the question's words.
ASKED = [(key, re.compile(words, re.IGNORECASE)) for key, words in (
    ("next_week_installments", r"কিস্তি|\bkisti\b|\binstal?lments?\b"),
    ("supplier_dependency", r"সরবরাহকারী|মহাজন|\bsuppliers?\b"),
    ("news_latest", r"খবর|\bkhobor\b|\bnews\b"),
    ("market_prices", r"বাজার\s?দর|(?:দাম|দর) (?:এখন |আজ )?কত|কত (?:দাম|দর)|দাম কি\b|\bdam koto\b|\bkoto dam\b|\bmarket prices?\b|"
                      r"\bprice of\b|বেচব|বেচলে|\b(?:bechbo|bechle)\b|(?:should|shall|better) (?:i )?(?:to )?sell|\bsell (?:now|my (?:crop|paddy|rice))\b"),
    ("money_this_month", r"বিক্রি|খরচ|\bbikri\b|\bkhoroch\b|\bsales\b|\bexpenses?\b"))]
# the owner's own cost, break-even or loan: not a question about the market's price
OWN_COST = re.compile(r"খরচ|লোকসান|লস|গায়ে|পোষাবে|ঋণ|লোন|কিস্তি|শোধ|\b(?:loss|loans?|kisti|khoroch|gaye|costs?|break[- ]?even|repay\w*)\b", re.IGNORECASE)
# common goods. With a price word: the government list. With sales or costs: reader.py leaves it, the ledger has no products
PRODUCT = re.compile(
    r"(?<![ঀ-৿])(?:চাল|ধান|আলু|পেঁয়াজ|পিঁয়াজ|চিনি|ডিম|তেল|ডাল|আটা|ময়দা|লবণ|দুধ|মাছ|মাংস|মুরগি|সবজি|মরিচ|রসুন|সাবান|বিস্কুট|চা|কাপড়|শাড়ি|সার|ওষুধ)"
    r"(?:ের|র|ে|টা)?(?![ঀ-৿])|\b(?:chal|dhan|alur?|peyaj\w*|chini|dim|tel|dal|ata|dudh|mach|murgi|sobji|sabji|shaban|biscuits?|rice|potato\w*|"
    r"onions?|sugar|eggs?|oil|flour|milk|fish|chicken|soap|cloth|sarees?|fertili[sz]er)\b", re.IGNORECASE)
PRICE_WORD = re.compile(r"দাম|দর(?![ঀ-৿])|বাজার|\b(?:dam|dor|bazar|prices?)\b", re.IGNORECASE)
NOT_NOW = re.compile(r"খবর|কমলে|বাড়লে|পড়লে|গেলে|হলে|যদি|\b(?:news|khobor|if|jodi|komle|barle|gele|falls?|supplier)\b|সরবরাহকারী|সাপ্লায়ার", re.IGNORECASE)
OTHER_PERIOD = re.compile(r"গত |আগের|\b(?:last|previous|goto|ager)\b", re.IGNORECASE)  # the fixed answers are about now
TITLES = {
    "next_week_installments": ("আগামী ৭ দিনের কিস্তি", "Installments in the next 7 days"),
    "money_this_month": ("এই মাসের টাকার হিসাব", "Money this month"),
    "forecast_status": ("সামনের সপ্তাহগুলোর অনুমান", "Estimate for coming weeks"),
    "assessment_status": ("আমার অর্থায়ন যাচাইয়ের ফল", "My financing check"),
    "supplier_dependency": ("সরবরাহকারীর উপর নির্ভরতা", "Supplier dependency"),
    "news_latest": ("আমার এলাকার খবর", "News for my area"),
    "economy": ("দেশের অর্থনীতির অবস্থা", "Bangladesh economy"),
}
STATUS = {
    "ready_for_lender_review": ("আপনার প্রস্তাব ঋণদাতার পর্যালোচনার জন্য তৈরি",
                                "your proposal is ready for a lender to review"),
    "not_affordable_base_case": ("সাবধানী হিসাবে প্রস্তাবিত কিস্তি আপনার নগদ টাকায় মিলছে না",
                                 "in the careful case your proposed payments do not fit your cash"),
    "insufficient_information": ("কিছু তথ্য বাকি আছে", "some information is missing"),
}


# Another business or person named in the question (14 Dec: the model put that name on the owner's own figures).
# shortcut: shop words + common first names; another name still goes to the model, whose prompt says the same
_SHOP = (r"(?:store|shop|farm|tailoring|bitan|bhandar|khet|traders|enterprise|mart|স্টোর|ভান্ডার|ভাণ্ডার|বিতান|ট্রেডার্স|"
         r"এন্টারপ্রাইজ|টেইলার্স|টেইলারিং)")
_GENERAL = {"my", "the", "this", "our", "your", "a", "new", "any", "amar", "ei", "আমার", "আমাদের", "এই", "নিজের", "আপনার", "একটা",
            "rice", "crop", "paddy", "grocery", "মুদি", "dhan", "sobji", "ধান", "সবজি"}
_NAMES = (r"(?:rahim|karim|selina|hasan|jamal|monir|abdul|rokeya|nasima|kamal|salam|rafiq|jahangir|alam|shafiq|fatema|"
          r"রহিম|করিম|সেলিনা|হাসান|জামাল|মনির|আব্দুল|আবদুল|রোকেয়া|নাসিমা|কামাল|সালাম|রফিক|জাহাঙ্গীর|আলম|শফিক|ফাতেমা)")
_RECORDS = (r"(?:sales?|loans?|income|profit|kisti|instal?lments?|suppliers?|bikri|হিসাব|বিক্রি|বেচে|ঋণ|আয়|লাভ|কিস্তি|দোকান|খামার|"
            r"খেত|সরবরাহকারী|store|shop|farm|khet|dokan)")
_OTHER_SHOP = re.compile(rf"([^\s,.?!।]+)\s+{_SHOP}(?![a-z])", re.IGNORECASE)
_OTHER_PERSON = re.compile(rf"(?<!\w){_NAMES}(?:'s|’s|ের|র|er)?(?![\w\u0980-\u09FF]).{{0,40}}{_RECORDS}", re.IGNORECASE)
_FROM = re.compile(r"থেকে|কাছে|\bfrom\b|\btheke\b", re.IGNORECASE)  # buying from a named shop is the owner's own record


def asks_about_other(question: str, own_name: str) -> bool:
    q = unicodedata.normalize("NFC", question)
    q = re.sub(re.escape(unicodedata.normalize("NFC", own_name)), " ", q, flags=re.IGNORECASE)
    if _FROM.search(q):
        return False
    return any(m[1].casefold() not in _GENERAL for m in _OTHER_SHOP.finditer(q)) or bool(_OTHER_PERSON.search(q))


ONLY_YOURS = {
    "bn": "আমি শুধু এই হিসাবটাই দেখতে পাই: {name}। অন্য কারও দোকান বা খামারের তথ্য আমি দেখতে পাই না, দেখাতেও পারি না। "
          "নিজের হিসাব জানতে \"আমার\" লিখে জিজ্ঞেস করুন, যেমন: এই মাসে আমার বিক্রি কত?",
    "en": "I can only see this business: {name}. I cannot see or show anyone else's shop or farm. "
          "To ask about your own records, write \"my\", for example: what are my sales this month?",
}


def asked_about(question: str) -> str | None:
    """The fixed answer that fits the question's own words, or None."""
    q = unicodedata.normalize("NFC", question)
    if PRICE_WORD.search(q) and PRODUCT.search(q) and not OWN_COST.search(q) and not NOT_NOW.search(q):
        return "market_prices"  # "রাজশাহীতে চালের বাজার কেমন?"
    if OTHER_PERIOD.search(question):
        return None
    return next((key for key, words in ASKED if words.search(question)
                 and not (key == "market_prices" and OWN_COST.search(question))), None)


# Reply when the model's answer used a forbidden phrase (often by repeating "approved?/eligible?" from the question)
LENDER_DECIDES = {
    "bn": "বণিক বন্ধু ঋণ দেয় না এবং কোনো স্কোর দেয় না। ঋণের সিদ্ধান্ত নেয় শুধু ঋণদাতা। "
          "আপনার নিজের প্রস্তাবের যাচাইয়ের ফল অর্থায়ন অংশে দেখুন।",
    "en": "Bonik Bondhu does not lend and gives no score. Only the lender decides on a loan. "
          "You can see the check of your own proposal under Financing.",
}


def tk(v: str | Decimal | None, lang: str) -> str:
    """South-Asian grouping (1,50,000), no ".00", Bangla digits in bn."""
    d = Decimal(v or 0)
    whole, _, frac = f"{abs(d):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join(([head] if head else []) + groups + [tail]) + ("" if frac == "00" else "." + frac)
    text = ("-" if d < 0 else "") + text
    return "Tk " + (text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else text)


def _n(x: int | str, lang: str) -> str:
    s = str(x)
    return s.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else s


def _range(p: dict, lang: str) -> str:
    return tk(p["low"], lang) + ("" if p["low"] == p["high"] else "–" + tk(p["high"], lang).removeprefix("Tk "))


SELL = re.compile(r"বেচ|\bbech\w*|\bsell", re.IGNORECASE)


def market(d: dict, lang: str, question: str = "") -> str:
    """Market prices, written by code from the government list only, with its place and date."""
    bn = lang == "bn"
    if d.get("error"):
        return ("সরকারি বাজারদরের সাইট এখন সাড়া দিচ্ছে না। কিছুক্ষণ পরে আবার জিজ্ঞেস করুন।" if bn
                else "The government price site is not answering now. Please ask again later.")
    if not d["goods"]:
        return ("সরকারি তালিকায় এই পণ্য পাইনি। পণ্যের নাম লিখে আবার জিজ্ঞেস করুন, যেমন: আলুর দাম কত?" if bn
                else "I did not find these goods in the government list. Ask again with the name, for example: price of potato?")

    def where(g: dict) -> str:
        place = ("সারা দেশের গড়" if bn else "country average") if g["place"] == "country average" else g["place"]
        return f"{place}, {_n('-'.join(reversed(g['list_date'].split('-'))), lang)}"

    def one(g: dict, kind: str, word: str) -> str | None:
        p = g[kind]
        if not p:
            return None
        maund = p.get("maund_40kg")
        unit = ("কেজি" if bn else "kg") if maund else p["unit"]
        text = f"{word} {unit} {_range(p, lang)}"
        if maund and kind == "wholesale":
            text += f" ({'মণ' if bn else 'maund of 40 kg'} {_range(maund, lang)})"
        pct = Decimal(p["change_from_a_week_before_pct"] or 0)
        if pct:
            n = _n(str(abs(pct)), lang)
            text += (f", ৭ দিন আগের চেয়ে {n}% {'বেশি' if pct > 0 else 'কম'}" if bn
                     else f", {n}% {'higher' if pct > 0 else 'lower'} than a week before")
        return text

    head = where(d["goods"][0])
    lines = [f"কৃষি বিপণন অধিদপ্তরের তালিকা ({head}):" if bn
             else f"List of the Department of Agricultural Marketing ({head}):"]
    for g in d["goods"]:
        parts = [x for x in (one(g, "wholesale", "পাইকারি" if bn else "wholesale"),
                             one(g, "retail", "খুচরা" if bn else "retail")) if x]
        lines.append(f"• {g['name']}: {'; '.join(parts)}" + ("" if where(g) == head else f" [{where(g)}]"))
    plan = d.get("own_planned_price_per_kg")
    if plan:
        word = {"above": ("বেশি", "above"), "below": ("কম", "below"), "within": ("মধ্যেই", "within")}[plan["compared_with_wholesale"]]
        mine = tk(plan["expected"], lang)
        lines.append((f"আপনি ধরেছিলেন কেজি {mine}: পাইকারি দামের " + ("মধ্যেই আছে।" if word[0] == "মধ্যেই" else f"চেয়ে {word[0]}।")) if bn
                     else f"You planned {mine} per kg: {word[1]} the wholesale price.")
    lines.append("আপনার হাটে দাম আলাদা হতে পারে।" if bn else "Your own market may differ.")
    if SELL.search(question):
        lines.append("কখন বেচবেন সেটা আপনার সিদ্ধান্ত; দাম পরে বাড়বে না কমবে তা আমি বলতে পারি না।" if bn
                     else "When to sell is your decision; I cannot say whether the price will rise or fall.")
    return "\n".join(lines)


def answer(key: str, tb: Toolbox, lang: str, question: str = "") -> str:
    """question: only the market answer needs it (which goods, which district)."""
    bn = lang == "bn"
    if key == "market_prices":
        return market(tb.data("get_market_prices", {"item": question}), lang, question)
    if key == "next_week_installments":
        d = tb.data("get_upcoming_installments", {"days": 7})
        if d.get("error"):
            return "এখন তথ্য পাওয়া যাচ্ছে না।" if bn else "This information is not available now."
        parts = [f"আগামী ৭ দিনে জানা কিস্তি: {tk(d['existing_total'], lang)} ({_n(d['existing_count'], lang)}টি)।"
                 if bn else f"Known installments in the next 7 days: {tk(d['existing_total'], lang)} "
                            f"({d['existing_count']})."]
        if d["proposed_count"]:
            parts.append(f"আপনার প্রস্তাবিত নতুন ঋণের কিস্তি: {tk(d['proposed_total'], lang)} — এটি আপনার প্রস্তাব, "
                         "ঋণদাতার অফার নয়।" if bn else f"Your proposed new loan: {tk(d['proposed_total'], lang)} — "
                                                     "your proposal, not a lender offer.")
        if not d["debts_declared"]:
            parts.append("আপনার চলতি ঋণের কথা এখনো জানাননি (আরও → আমার ঋণ)।" if bn
                         else "You have not told us about your current loans yet (More → Loans I owe).")
        return " ".join(parts)
    if key == "money_this_month":
        d = tb.data("get_money_summary", {"period": "this_month"})
        if d.get("error"):
            return "এখন তথ্য পাওয়া যাচ্ছে না।" if bn else "This information is not available now."
        if not d["has_data"]:
            return "এই মাসে এখনো কোনো হিসাব লেখা হয়নি।" if bn else "No entries recorded this month yet."
        return (f"এই মাসে এ পর্যন্ত: বিক্রি লেখা {tk(d['sales_recorded'], lang)}, ব্যবসায় টাকা এসেছে "
                f"{tk(d['operating_cash_in'], lang)}, গেছে {tk(d['operating_cash_out'], lang)}, নিট "
                f"{tk(d['net_operating_cash'], lang)}।") if bn else (
            f"This month so far: sales recorded {tk(d['sales_recorded'], lang)}, business money in "
            f"{tk(d['operating_cash_in'], lang)}, out {tk(d['operating_cash_out'], lang)}, net "
            f"{tk(d['net_operating_cash'], lang)}.")
    if key == "forecast_status":
        if not tb.shop:
            return "খামারের জন্য সাপ্তাহিক অনুমান নেই; মৌসুমের হিসাব দেখুন।" if bn else \
                "Farm profiles have no weekly forecast; see your season summary."
        d = tb.data("get_latest_forecast")
        if d.get("status") != "ok":
            return (f"অনুমানের জন্য অন্তত {_n(d.get('weeks_needed', 4), lang)} সপ্তাহের হিসাব লাগবে; এখন আছে "
                    f"{_n(d.get('weeks_with_records', 0), lang)} সপ্তাহ।") if bn else (
                f"An estimate needs at least {d.get('weeks_needed', 4)} weeks of records; you have "
                f"{d.get('weeks_with_records', 0)}.")
        w, h = d["weekly_net"], d["horizons_days"]["30"]
        return (f"সাধারণ এক সপ্তাহে নিট টাকা {tk(w['low'], lang)} থেকে {tk(w['high'], lang)} (সাধারণত "
                f"{tk(w['expected'], lang)})। সাবধানী হিসাবে আগামী ৩০ দিনে {tk(h['low'], lang)}। এটি অনুমান, নিশ্চয়তা নয়।"
                ) if bn else (
            f"In a normal week your net cash is {tk(w['low'], lang)} to {tk(w['high'], lang)} (usually "
            f"{tk(w['expected'], lang)}). Careful case for the next 30 days: {tk(h['low'], lang)}. "
            "This is an estimate, not a promise.")
    if key == "assessment_status":
        d = tb.data("get_latest_assessment")
        if d.get("status_code") == "no_financing_request":
            return "আপনার এখনো কোনো অর্থায়নের অনুরোধ নেই (অর্থায়ন)।" if bn else \
                "You have no financing request yet (Financing)."
        if d.get("error"):
            return "এখন তথ্য পাওয়া যাচ্ছে না।" if bn else "This information is not available now."
        text = STATUS[d["status_code"]][0 if bn else 1]
        missing = len(d["missing"])
        extra = (f" বাকি তথ্য: {_n(missing, lang)}টি।" if bn else f" Missing items: {missing}.") if missing else ""
        note = " এটি আপনার নিজের প্রস্তাবের যাচাই, ঋণের সিদ্ধান্ত নয় — সিদ্ধান্ত নেবে ঋণদাতা।" if bn else \
            " This checks your own proposal; it is not a lending decision — the lender decides."
        return (f"সর্বশেষ যাচাই: {text}।" if bn else f"Latest check: {text}.") + extra + note
    if key == "supplier_dependency":
        if not tb.shop:
            return "সরবরাহকারীর হিসাব দোকানের জন্য।" if bn else "Supplier dependency is shown for shops."
        d = tb.data("get_supplier_dependency")
        if not d.get("suppliers"):
            return "এখনো কোনো সরবরাহকারীর কেনাকাটার তথ্য নেই।" if bn else "No supplier purchase data yet."
        top = d["suppliers"][0]
        text = (f"আপনার কেনাকাটার {_n(top['share_pct'], lang)}% যায় {top['label']}-এর কাছে।" if bn
                else f"{top['share_pct']}% of your purchases go to {top['label']}.")
        if d["high_dependency"]:
            text += " একজন সরবরাহকারীর উপর বেশি নির্ভরতা — তার সমস্যা হলে আপনার ব্যবসায় প্রভাব পড়তে পারে।" if bn else \
                " That is a high dependency on one supplier: a problem there can hit your business."
        return text
    if key == "news_latest":
        d = tb.data("get_news_signals")
        signals = d.get("signals") or []
        if not signals:
            return "এখন আপনার এলাকার সাথে মেলে এমন কোনো খবর আমাদের তালিকায় নেই।" if bn else \
                "No news in our list matches your area right now."
        lines = []
        for s in signals[:3]:
            tags = []
            if s["is_demo"]:
                tags.append("DEMO")
            if s["corroboration"] == "single_source":
                tags.append("একটি সূত্র" if bn else "one source")
            if s["collected_automatically"]:
                tags.append("স্বয়ংক্রিয়ভাবে সংগ্রহ" if bn else "collected automatically")
            when = _n(s["published"], lang)
            lines.append(f"• {s['headline']} — {s['source']} ({when}) জানিয়েছে" if bn
                         else f"• {s['headline']} — reported by {s['source']} on {when}")
            if tags:
                lines[-1] += f" [{', '.join(tags)}]"
        return "\n".join(lines)
    if key == "economy":
        d = tb.data("get_economy_context")
        if d.get("error"):
            return "এখন তথ্য পাওয়া যাচ্ছে না।" if bn else "This information is not available now."
        names = {"inflation": ("মূল্যস্ফীতি", "Inflation"), "lending_rate": ("ঋণের সুদের হার", "Lending interest rate"),
                 "gdp_growth": ("জিডিপি প্রবৃদ্ধি", "GDP growth"),
                 "private_credit": ("বেসরকারি খাতে ঋণ (জিডিপির %)", "Credit to private sector (% of GDP)")}
        parts = [f"{names.get(f['key'], (f['name'], f['name']))[0 if bn else 1]} {_n(f['value_pct'], lang)}% "
                 f"({_n(f['year'], lang)})" for f in d["figures"]]
        text = ("বাংলাদেশ, বিশ্বব্যাংকের তথ্য: " if bn else "Bangladesh, World Bank data: ") + "; ".join(parts) + "।" * bn + "." * (not bn)
        w = d.get("inflation_whatif")
        if w:
            if bn:
                text += (f" দাম গত বছরের হারে বাড়লে (আগামী {_n(w['days'], lang)} দিনে প্রায় {_n(w['price_rise_pct'], lang)}%) "
                         + ("আপনার কিস্তি এখনও মেলে।" if w["covered"] else "কোনো কিস্তির দিনে টাকা কম পড়তে পারে।"))
            else:
                text += (f" If prices keep rising at last year's rate (about {w['price_rise_pct']}% over the next "
                         f"{w['days']} days), " + ("your repayments still fit." if w["covered"]
                                                   else "cash may run short on a due date."))
        note = " এগুলো বছরের জাতীয় হিসাব, আপনার ব্যবসার নয়।" if bn else " These are yearly national figures, not about your business."
        return text + note
    return ""
