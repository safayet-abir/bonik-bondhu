"""Daily news collector (SUG-45). Never real-time; never runs inside a request.

Google News RSS search (free, no key) for the areas our owners and their
suppliers are in (English and Bangla editions), plus national price searches
-> headlines labelled by our own trained model (app/ai/news_model.py;
NEWS_CLASSIFIER=own, a vendor is asked only for headlines the model is unsure
of) or by fixed keyword rules when the model file is missing -> an evidence
rule drops labels the headline itself does not carry (CHECKS) and foreign
prices are skipped -> the same validation, dedup and corroboration as the
curated CSV (news_service.import_rows). Each run also removes older auto rows
the current rules reject, unless a what-if scenario points at them. We store
headline, outlet, link and date only; the summary is our own sentence, never
article text. Rows are `curated_by = auto-news-search | auto-news-ai` and the
UI says "collected automatically, not checked by a person"; any scenario they
propose still waits for the owner. A person's curated event is never
overwritten."""
from __future__ import annotations

import logging
import re
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import BusinessProfile, Supplier
from .services import bd_geo, news_service
from .ai import news_classify, news_model
from .services.news_service import AI_CURATOR, ALIASES, AUTO_CURATOR, ImportReport, canon

log = logging.getLogger("bonik.news_feed")
FEED = "https://news.google.com/rss/search"
DHAKA = ZoneInfo("Asia/Dhaka")
WINDOW_DAYS = 7


def _w(pattern: str) -> re.Pattern:
    return re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE)


MARKET = r"markets?|bazaa?rs?|kitchen market|wholesale|shops?|stalls?|(?:shopping )?malls?|shopping (?:cent(?:re|er)|complex|city)"
RULES: list[tuple[str, list[re.Pattern]]] = [  # first rule whose patterns ALL occur in the headline wins
    ("market_fire", [_w(r"fire|blaze|gutted|burnt|burned"), _w(MARKET)]),
    ("flood_waterlogging", [_w(r"floods?|flooding|flooded|waterlog\w*|inundat\w*|submerged")]),
    ("hartal_road_blockade", [_w(r"blockades?|blockaded|hartal|(?:block|blocked|blocking)\s+(?:the\s+)?"
                                 r"(?:[\w-]+\s+)?(?:highway|road|rail\w*)")]),  # "block Dhaka-Aricha highway"
    ("market_eviction_relocation", [_w(r"evict\w*|demolish\w*|relocat\w*"), _w(MARKET)]),
    ("factory_closure_layoffs", [_w(r"factor(?:y|ies)|mills?"), _w(r"closed?|closure|shut\w*|layoffs?|laid[- ]off")]),
    ("disease_outbreak", [_w(r"outbreak|anthrax|cholera|bird flu|avian influenza")]),
]
PRICE = _w(r"prices?")
PRICE_UP = _w(r"rises?|rising|rose|hikes?|hiked|soar\w*|jump\w*|surg\w*|spik\w*|increase[sd]?|up")
PRICE_DOWN = _w(r"cuts?|declin\w*|falls?|fell|drops?|dropped|eases?|eased|lower\w*")  # mixed headline -> skip
# commodity -> sectors it matters to (farm inputs: none; they reach farms via the input rule)
COMMODITIES = {"rice": ["grocery"], "edible oil": ["grocery"], "soybean oil": ["grocery"], "onion": ["grocery"],
               "potato": ["grocery"], "lentil": ["grocery"], "sugar": ["grocery"], "egg": ["grocery"],
               "fertiliser": [], "fertilizer": [], "urea": [], "diesel": []}


# Evidence the headline itself must carry for a price rise or a closure, whoever labelled it (keyword rules, our
# model or the LLM). Real errors in the 9 Dec 2026 local run: "Soybean oil prices to remain stable during Ramadan",
# "No reason for soybean oil price hike during Ramadan", "কালিয়াকৈরে শতাধিক কারখানায় উৎপাদন সচল" were saved
# as a price rise / a closure. Bangla words match inside a word on purpose (বাড়ল, বাড়ছে, বন্ধের ...).
def _nfc(pattern: str) -> re.Pattern:
    # ড়/ঢ়/য় come precomposed or as letter + nukta; compare both sides in NFC (as news_model does)
    return re.compile(unicodedata.normalize("NFC", pattern), re.IGNORECASE)


RISE = _nfc(r"\b(?:rises?|rising|rose|hikes?|hiked|soar\w*|jump\w*|surg\w*|spik\w*|spiral\w*|increase[sd]?|up|"
            r"higher|costlier|dearer|pricey|pricier|tops?|cross(?:es|ed)?|climb\w*|skyrocket\w*|raises?|raised|"
            r"record high|all-time high|out of reach|through the roof)\b|"
            r"বাড়|বেড়|বৃদ্ধি|ঊর্ধ্বমুখী|চড়া|চড়েছে|লাগামহীন|লাগামছাড়া|(?<!গু)দাম[^,।:]*আগুন|বেশি দাম|বাজার গরম|অস্থির|"
            r"ছাড়িয়ে|ছাড়াল")
NO_RISE = _nfc(r"\bno\b[^.:;|]*\bhikes?\b|\bno reason\b|\bnot (?:be )?(?:raised|increased|hiked)\b|"
               r"\bwon'?t (?:rise|increase|go up)\b|\bstable\b|\bstabili[sz]\w*|\bunchanged\b|\bsteady\b|"
               r"\bprices? (?:\w+ )?(?:falls?|fell|drops?|dropped|declin\w*|cut|lowered|eases?|eased)\b|"
               r"\b(?:cheaper|price cut)\b|"
               r"\bhikes?\b[^.:;|]*\b(?:held back|on hold|deferred|postponed|shelved|suspended|scrapped|rejected|"
               r"withdrawn|rolled back|ruled out|rumou?rs?)\b|"  # live, 13 Dec: "price hike held back after talks"
               r"\b(?:defers?|postpones?|shelves?|suspends?|scraps?|rejects?|withdraws?|rules? out)\b[^.:;|]*\b(?:hikes?|increases?|rises?)\b|"
               r"(?:দাম|মূল্য)[^,।:]*(?:বাড়ানো|বৃদ্ধি)[^,।:]*(?:স্থগিত|প্রত্যাহার|নাকচ)|"
               r"বাড়বে না|বাড়ছে না|বাড়েনি|বাড়ানো হবে না|বাড়ানো যাবে না|বাড়ার কোনো কারণ নেই|স্থিতিশীল|"
               r"(?<!অ)স্থির|অপরিবর্তিত|দাম[^,।:]*কম(?:েছে|ল|লো|ছে|বে|ানো)|নিম্নমুখী")
CLOSED = _nfc(r"\b(?:clos(?:e|es|ed|ing|ure)|shut\w*|lay(?:s|ing)?[- ]?offs?|laid[- ]off|lockout|locked out|"
              r"halt\w*|liquidat\w*)\b|বন্ধ|ছাঁটাই|লে-?অফ|লে অফ|সাধারণ ছুটি|ছুটি ঘোষণা|চাকরি হারা")


# 13 Dec local run: a party rally ("রাজপথ কাঁপালো, বিক্ষোভ মিছিল") saved as a road blockade. Worker protests stay
# (the two-LLM labels count them, and wage unrest near suppliers is what P4 is for); "দামে আগুন" is not a fire.
# No flood check: on the 3,358 labelled headlines it lost 31/125 real floods to remove 1/34 false alarms.
BLOCKED = _nfc(r"\b(?:block\w*|hartals?|strikes?|standstill|gridlock|siege|lockdown|shutdown|disrupt\w*|"
               r"tailbacks?|suspend\w*|halt\w*|protest\w*|unrest|clash\w*|curfew|vandali[sz]\w*|violen\w*)\b|"
               r"অবরোধ|অবরুদ্ধ|ব্লকেড|হরতাল|ধর্মঘট|লকডাউন|শাটডাউন|চলাচল বন্ধ|সড়ক বন্ধ|যোগাযোগ বন্ধ|বন্ধ রেল|"
               r"সড়কে আটকা|যানজট|স্থবির|কারফিউ|মহাসড়ক|সড়কে নাম|সংঘর্ষ|শ্রমিক[^,।:]*বিক্ষোভ|বিক্ষোভ[^,।:]*শ্রমিক")
# a party march "on the highway" (two rows in the 13 Dec run) is a blockade only if the headline says the road shut
NO_BLOCKADE = _nfc(r"\bno (?:\w+ ){0,2}blockades?\b|"  # or it is over: the road is open again
                   r"\b(?:blockades?|hartals?|strikes?)\b[^.:;|]*\b(?:withdrawn|called off|lifted|ends?|ended)\b|"
                   r"\b(?:withdraws?|calls? off|lifts?|ends?)\b[^.:;|]*\b(?:blockades?|hartals?|strikes?)\b|"
                   r"\b(?:highway|road|traffic)\b[^.:;|]*\b(?:reopens?|reopened|resumes?|resumed)\b|"
                   r"(?:অবরোধ|হরতাল|ধর্মঘট)\s+(?:কর্মসূচি\s+)?(?:প্রত্যাহার|স্থগিত)")  # "No major road blockade by RMG workers in Mirpur: Police"
RALLY = _nfc(r"মিছিল|যুবদল|ছাত্রদল|মহিলা দল|স্বেচ্ছাসেবক দল|যুবলীগ|ছাত্রলীগ|\brall(?:y|ies)\b|\bprocessions?\b")
ROAD_SHUT = _nfc(r"\b(?:block\w*|hartals?|strikes?|standstill|gridlock|tailbacks?|halt\w*|clash\w*)\b|"
                 r"অবরোধ|অবরুদ্ধ|হরতাল|ধর্মঘট|চলাচল বন্ধ|সড়ক বন্ধ|যানজট|সংঘর্ষ")
FIRE = _nfc(r"\b(?:fire|blaze|gutted|burn\w*|ablaze|torch\w*)\b|আগুন|অগ্নি|পুড়|ভস্মীভূত")
FIRE_PLACE = _nfc(r"\b(?:malls?|markets?|bazaa?rs?|shops?|stalls?|stores?|warehouses?|godowns?|haat|factory|"
                  r"factories|mills?|buildings?|branch)\b|বাজার|মার্কেট|দোকান|হাট|গুদাম|গোডাউন|বিপণি|শপিং|কারখানা|"
                  r"ভবন|(?<!কু)মিল(?!্ল)")  # no "fire service" words: a bus fire at Kaliakair passed as a market fire (live, 13 Dec)
NO_FIRE = _nfc(r"\bdrills?\b|\bfire safety\b|মহড়া")
REOPEN = _nfc(r"\bre-?open\w*\b|খুলে দেওয়া|খুলেছে|খুলছে|খুলল|আবার চালু|পুনরায় চালু")
STILL_SHUT = _nfc(r"\b(?:still|remain\w*|lay(?:s|ing)?[- ]?offs?|laid[- ]off)\b|এখনো|এখনও|ছাঁটাই")  # "30 reopen, 20 still shut"
PRICE_FIRE = _nfc(r"(?<!গু)দাম[^,।:]*আগুন|আগুন[^,।:]*(?<!গু)দাম|\bprices? on fire\b|"  # গুদাম = warehouse
                  # "বাজারে আগুন, নাভিশ্বাস ক্রেতার" = dear, not burning, unless something burnt (14 Dec)
                  r"^(?!.*(?:পুড়|ভস্মীভূত|ফায়ার)).*(?:নাভিশ্বাস|হিমশিম|দিশেহারা|নিত্যপণ্য|দ্রব্যমূল্য|"
                  r"(?:সবজি|পেঁয়াজ|মাছ|মাংস|চাল|ডিম|মসলা)(?:ের|র)? বাজারে? আগুন)")
# 14 Dec, this week's real headlines: winter drizzle was saved as a flood, a slum and a police station as a market eviction
COLD_RAIN = _nfc(r"বৃষ্টি|\brain\w*\b|drizzl")
WATER = _nfc(r"বন্যা|জলাবদ্ধ|জলজট|প্লাবিত|পানিবন্দি|পানির নিচে|তলিয়ে|ডুব|হাঁটুপানি|ভাঙন|\b(?:flood\w*|waterlog\w*|inundat\w*|submerg\w*|"
             r"under water|knee-deep|erosion)\b")
SLUM = _nfc(r"বস্তি|\bslums?\b")
TRADE_PLACE = _nfc(r"বাজার|মার্কেট|দোকান|হাট|হকার|ফুটপাত|স্থাপনা|\b(?:markets?|bazaa?rs?|shops?|stalls?|hawkers?|vendors?)\b")
CHECKS = {
    "flood_waterlogging": lambda t: bool(WATER.search(t)) or not COLD_RAIN.search(t),
    "market_eviction_relocation": lambda t: bool(TRADE_PLACE.search(t)) or not SLUM.search(t),
    "price_shock": lambda t: bool(RISE.search(t)) and not NO_RISE.search(t),
    "factory_closure_layoffs": lambda t: (bool(CLOSED.search(t))
                                          and not (REOPEN.search(t) and not STILL_SHUT.search(t))),
    "hartal_road_blockade": lambda t: (bool(BLOCKED.search(t)) and not NO_BLOCKADE.search(t)
                                       and not (RALLY.search(t) and not ROAD_SHUT.search(t))),
    "market_fire": lambda t: (bool(FIRE.search(t) and FIRE_PLACE.search(t)) and not PRICE_FIRE.search(t)
                             and not NO_FIRE.search(t)),
}
# a national price search keeps only Bangladesh prices: another country's or the world market's price is not ours
FOREIGN = _nfc(r"\b(?-i:US|U\.S\.|USA|UK)\b|\b(?:American?|India\w*|China|Chinese|\w+istan\w*|Britain|Europe\w*|global|"
               r"world market|international|gallon)\b|\$|ভারত|যুক্তরাষ্ট্র|চীন|পাকিস্তান|বিশ্ববাজার|আন্তর্জাতিক")


GOODS_SAID = {c: _nfc(p) for cs, p in (
    (("rice",), r"\b(?:rice|paddy)\b|চাল|ধান"), (("edible oil", "soybean oil"), r"\boils?\b|soybean|তেল|সয়াবিন"), (("onion",), r"onion|পেঁয়াজ|পিঁয়াজ"),
    (("potato",), r"potato|আলু"), (("lentil",), r"lentil|pulses?\b|\bdal\b|ডাল"), (("sugar",), r"sugar|চিনি"), (("egg",), r"\beggs?\b|ডিম"),
    (("fertiliser", "fertilizer", "urea"), r"fertili|urea|সার|ইউরিয়া"), (("diesel",), r"diesel|fuel|ডিজেল|জ্বালানি")) for c in cs}


def goods_named(title: str, commodities) -> list[str]:
    """The goods the headline itself names. 14 Dec, live: an AI filed "Garment wage rises to 17,000 taka, Dhaka prices still bite"
    as a rise in diesel prices, and a farmer was shown it."""
    text = unicodedata.normalize("NFC", title)
    return [c for c in commodities if c not in GOODS_SAID or GOODS_SAID[c].search(text)]


def evidence_ok(title: str, event_type: str) -> bool:
    """False when the headline cannot carry this event (CHECKS above: a price rise needs a rise word and no 'stable
    / no hike / price fell' wording, a closure a closure word, a blockade a blockade/hartal/worker-protest word,
    a market fire a fire word and a place word but not 'prices on fire').
    A flood is refused only for rain without a water word, an eviction only for a slum; disease and policy are not checked."""
    check = CHECKS.get(event_type)
    return check is None or check(unicodedata.normalize("NFC", title).replace("‌", "").replace("‍", ""))


# Plain Bangla statements our model was unsure of (14 Dec). "বাজারে আগুন" alone is left out: it means high prices.
RULES_BN = [(event, _nfc(pattern)) for event, pattern in (
    ("market_fire", r"(?:মার্কেট|শপিং ?মল|শপিং ?সেন্টার|দোকান)[^,।]*(?:আগুন|অগ্নিকাণ্ড)"),
    ("hartal_road_blockade", r"(?:বাস|পরিবহন|ট্রাক|নৌযান|লঞ্চ)[^,।:]*ধর্মঘট"),
    ("disease_outbreak", r"(?<![ঀ-৿])(?:ডেঙ্গু|হাম|কলেরা|অ্যানথ্রাক্স|ডিপথেরিয়া)(?:ে|ের|র|তে)?(?![ঀ-৿]).*(?:মৃত্যু|শনাক্ত|আক্রান্ত|প্রাণ)"))]


def classify_bn(title: str, district: str, upazila: str | None) -> tuple[str, list[str], list[str]] | None:
    """classify() for a Bangla headline that itself names the place we searched for."""
    if canon(upazila or district) not in {canon(p) for found in news_model.places(title) for p in found}:
        return None
    text = unicodedata.normalize("NFC", title)
    return next(((event, [], []) for event, rx in RULES_BN if rx.search(text) and evidence_ok(title, event)), None)


def foreign_price(title: str) -> bool:
    """A national price headline about another country or the world market (and not naming Bangladesh)."""
    t = unicodedata.normalize("NFC", title)
    return bool(FOREIGN.search(t)) and not BD_WORDS.search(t) and not re.search("বাংলাদেশ|দেশে", t)


def classify(title: str) -> tuple[str, list[str], list[str]] | None:
    """Headline -> (event_type, sectors, commodities), or None if not one of ours."""
    for event_type, patterns in RULES:
        if all(p.search(title) for p in patterns) and evidence_ok(title, event_type):
            return event_type, [], []
    if PRICE.search(title) and PRICE_UP.search(title) and not PRICE_DOWN.search(title) and evidence_ok(title, "price_shock"):
        found = [c for c in COMMODITIES if _w(re.escape(c)).search(title)]
        if found:
            return "price_shock", sorted({s for c in found for s in COMMODITIES[c]}), found
    return None


def watch_places(db: Session) -> list[tuple[str, str | None]]:
    """(district, upazila) of active profiles and suppliers. A district is
    searched on its own only when nobody there gave an upazila (a whole-city
    search like "Dhaka" is too noisy)."""
    rows = list(db.execute(select(BusinessProfile.district, BusinessProfile.upazila)
                           .where(BusinessProfile.archived_at.is_(None))))
    rows += list(db.execute(select(Supplier.district, Supplier.upazila).where(Supplier.is_active.is_(True))))
    # an upazila typed in Bangla and in English is one place, but each spelling finds its own language's headlines
    seen: dict[tuple[str, str, bool], tuple[str, str | None]] = {}
    for district, upazila in rows:
        if district and district.strip():
            seen.setdefault((canon(district), canon(upazila), bd_geo.english(upazila or "").isascii()),
                            (bd_geo.english(district), bd_geo.english(upazila or "") or None))
    with_upazila = {d for d, u, _ in seen if u}
    return sorted(v for (d, u, _), v in seen.items() if u or d not in with_upazila)


def _names(place: str) -> re.Pattern:
    names = {place} | {alias for alias, target in ALIASES.items() if target == canon(place)}
    return _w("|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)))


# National price searches also return foreign stories ("Onion prices in Tajikistan rise", live run 16 Nov):
# keep one only if the headline names Bangladesh/Dhaka or the publisher is Bangladeshi.
# shortcut: hand-kept outlet list; an unlisted BD outlet's national story is skipped (fewer signals, never a
# foreign one) — extend the list if real BD stories go missing.
BD_OUTLETS = {"thedailystar", "tbsnews", "newagebd", "observerbd", "dhakatribune", "bdnews24", "prothomalo",
              "banglatribune", "thefinancialexpress", "daily-sun", "thedailynewnation", "unb", "bssnews", "risingbd",
              "jugantor", "samakal", "kalerkantho", "ittefaq", "bd-pratidin", "dailyjanakantha", "ajkerpatrika",
              "jagonews24", "somoynews", "banglanews24", "dhakapost", "dailyasianage", "dailynewnation",
              "bonikbarta"}
BD_WORDS = _w(r"Bangladesh|Bangladeshi|Dhaka")


def _bd_outlet(host: str) -> bool:
    h = host.lower().removeprefix("www.").removeprefix("en.")
    label = h.split(".")[0]
    return h.endswith(".bd") or label.endswith("bd") or label in BD_OUTLETS  # "…bd": newagebd, observerbd


def _search(client: httpx.Client, query: str, lang: str = "en") -> list[tuple[str, str, str, date, str]]:
    """(headline, link, outlet, published Dhaka date, publisher host) from one RSS search."""
    r = client.get(FEED, params={"q": f"{query} when:{WINDOW_DAYS}d", "hl": "en-BD" if lang == "en" else "bn",
                                 "gl": "BD", "ceid": f"BD:{lang}"})
    r.raise_for_status()
    out = []
    for item in ET.fromstring(r.content).iter("item"):
        title, link = item.findtext("title") or "", item.findtext("link") or ""
        outlet = (item.findtext("source") or "").strip()
        src = item.find("source")
        host = httpx.URL(src.get("url", "")).host if src is not None else ""
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone(DHAKA).date()
        except (TypeError, ValueError):
            continue
        if outlet and title.endswith(f" - {outlet}"):
            title = title[: -len(outlet) - 3]
        if title and link.startswith("https://") and outlet:
            out.append((title.strip(), link, outlet, published, host))
    return out


LABELS = {"market_fire": "a market fire", "flood_waterlogging": "flooding or waterlogging",
          "hartal_road_blockade": "a road blockade or hartal", "market_eviction_relocation": "a market eviction",
          "factory_closure_layoffs": "factory closures or layoffs", "disease_outbreak": "a disease outbreak",
          "price_shock": "a price rise", "policy_change": "a policy change"}


def _row(title: str, link: str, outlet: str, published: date, kind: tuple[str, list[str], list[str]],
         district: str | None, upazila: str | None, curator: str = AUTO_CURATOR, lang: str = "en",
         by_model: bool = False) -> dict[str, str]:
    event_type, sectors, commodities = kind
    where = f" in {', '.join(p for p in (upazila, district) if p)}" if district else ""
    what = f"a rise in {', '.join(commodities)} prices" if event_type == "price_shock" else LABELS[event_type]
    how = ("classified by keyword rules" if curator != AI_CURATOR else
           "classified by our own trained model, not confirmed" if by_model else "classified by AI, not confirmed")
    return {
        "headline": title[:300], "headline_lang": lang,
        "summary": f"Collected automatically from a news search ({how}): {what} reported{where} by {outlet} on "
                   f"{published.isoformat()}. Headline only; open the link for details. Not checked by a person.",
        "source_name": outlet, "source_url": link, "published_date": published.isoformat(), "event_date": "",
        "event_type": event_type, "districts": district or "", "upazilas": upazila or "",
        "sectors": "|".join(sectors), "commodities": "|".join(commodities), "is_demo": "false",
        "curated_by": curator,
        # national price news: one event per commodity and day (rice and oil must not merge)
        "dedup_key": f"price_shock-{commodities[0].replace(' ', '_')}-{published.isoformat()}"
        if event_type == "price_shock" and not district else "",
    }


Kind = tuple[str, list[str], list[str]]


def decide(c: dict, label, min_confidence: float = news_classify.MIN_CONFIDENCE) -> tuple[Kind, str] | None:
    """Rules vs AI (F7, SUG-65). Both agree, or no AI answer -> the rules' result as before (auto-news-search).
    They disagree -> keep the rules' event type but mark it AI-checked and not confirmed. Only the AI found it ->
    use it when confident, the place is named and (for price news) a known commodity is named.
    Our own model (SUG-69) plays the AI's part with min_confidence=0: its own threshold already applied."""
    rule = c["rule"]
    if label is not None and c.get("title") and not evidence_ok(c["title"], label.event_type):
        label = label.model_copy(update={"event_type": "none"})  # the headline does not carry that event
    if rule:
        return (rule, AUTO_CURATOR) if label is None or label.event_type == rule[0] else (rule, AI_CURATOR)
    if label is None or label.event_type == "none" or label.confidence < min_confidence:
        return None
    if c["district"] is None:
        if label.event_type != "price_shock":
            return None  # national search: price news only, as for the rules
    elif c["lang"] != "en" and not c.get("named") and canon(c["upazila"] or c["district"]) not in {canon(p) for p in
                                                                           label.upazilas + label.districts}:
        return None  # a Bangla headline: the AI must name the place we searched for
    commodities = [x for x in dict.fromkeys(cm.casefold() for cm in label.commodities) if x in COMMODITIES]
    commodities = goods_named(c["title"], commodities) if c.get("title") else commodities
    if label.event_type == "price_shock" and not commodities:
        return None
    if label.event_type != "price_shock":
        commodities = []
    return (label.event_type, sorted({s for x in commodities for s in COMMODITIES[x]}), commodities), AI_CURATOR


def collect(db: Session, today: date, client: httpx.Client, classifier=None, fallback=None) -> list[dict]:
    """Validated rows ready for news_service.import_rows. A failed search is
    logged and skipped; the rest still count. classifier = ai_service.classify_headlines (AI on) or None.
    AI off or failed -> our own model (SUG-69) takes the AI's part; no model either -> keyword rules only, exactly
    the SUG-45 behaviour. With AI or the model, the Bangla edition is searched too.
    fallback (own-first mode, owner 9 Dec 2026): asked only for headlines our model is unsure of
    (confidence < MIN_CONFIDENCE); its answers are used as the AI's, the rest stay our model's."""
    searches: list[tuple[str, str | None, str | None]] = [
        (u or d, d, u) for d, u in watch_places(db)] + [(f'"{c}" price Bangladesh', None, None) for c in COMMODITIES]
    labeller = classifier is not None or news_model.table() is not None
    cands: list[dict] = []
    for query, district, upazila in searches:
        for lang in ("en", "bn") if labeller else ("en",):
            try:
                items = _search(client, query, lang)
            except (httpx.HTTPError, ET.ParseError) as exc:
                log.warning("news search failed", extra={"error": type(exc).__name__})
                continue
            place = _names(upazila or district) if district else None
            for title, link, outlet, published, host in items:
                if published < today - timedelta(days=WINDOW_DAYS) or published > today:
                    continue
                if district is None and not (_bd_outlet(host) or BD_WORDS.search(title)):
                    continue  # national search: Bangladesh stories only
                if district is None and foreign_price(title):
                    continue  # e.g. "US average diesel price rises to record $5.90 a gallon" (13 Dec local run)
                if lang == "en" and place is not None and not place.search(title):
                    continue  # the place must be in the headline itself (Bangla: the AI must name it)
                rule = classify(title) if lang == "en" else classify_bn(title, district, upazila) if district else None
                if rule and district is None and rule[0] != "price_shock":
                    rule = None
                if rule is None and not labeller:
                    continue
                # an upazila typed in Bangla that is not on our list: the headline must carry that very word
                named = lang == "bn" and place is not None and not (upazila or district).isascii() and bool(
                    news_model._bn(re.escape(upazila or district)).search(unicodedata.normalize("NFC", title)))
                cands.append({"title": title, "named": named, "link": link, "outlet": outlet, "published": published,
                              "district": district, "upazila": upazila, "lang": lang, "rule": rule})
    labels: dict[str, object] = {}
    if classifier and cands:
        # rule matches first (they need the cross-check), then the rest; one batch, capped
        titles = list(dict.fromkeys(c["title"] for c in sorted(cands, key=lambda c: c["rule"] is None)))
        titles = titles[:news_classify.MAX_HEADLINES]
        first = {c["title"]: c for c in reversed(cands)}
        got = classifier([{"title": t, "outlet": first[t]["outlet"], "date": first[t]["published"].isoformat(),
                           "lang": first[t]["lang"]} for t in titles])
        labels = {t: lb for t, lb in zip(titles, got or []) if lb is not None}
    by_model = not labels and news_model.table() is not None  # AI off or failed: our model, every headline
    asked: set[str] = set()  # headlines the fallback vendor labelled
    if by_model:
        labels = {c["title"]: news_model.label(c["title"]) for c in cands}
        unsure = [t for t, lb in labels.items() if lb.confidence < news_classify.MIN_CONFIDENCE]
        if fallback and unsure:
            # within the cap, the unsure ones our model calls an event first: those would become rows
            unsure = sorted(unsure, key=lambda t: labels[t].event_type == "none")[:news_classify.MAX_HEADLINES]
            first = {c["title"]: c for c in reversed(cands)}
            got = fallback([{"title": t, "outlet": first[t]["outlet"], "date": first[t]["published"].isoformat(),
                             "lang": first[t]["lang"]} for t in unsure])
            for t, lb in zip(unsure, got or []):
                if lb is not None:
                    labels[t] = lb
                    asked.add(t)
    rows: list[dict] = []
    for c in cands:
        ours = by_model and c["title"] not in asked
        picked = decide(c, labels.get(c["title"]), 0.0 if ours else news_classify.MIN_CONFIDENCE)
        if picked is None:
            continue
        kind, curator = picked
        try:
            rows.append(news_service.validate_row(_row(c["title"], c["link"], c["outlet"], c["published"], kind,
                                                       c["district"], c["upazila"], curator, c["lang"], ours),
                                                  today))
        except ValueError:
            continue
    return rows


def classifier():
    """The vendor headline classifier when NEWS_CLASSIFIER=llm and AI is on, else None (our own model, or keyword
    rules only when the model file is missing)."""
    from .config import get_settings
    from .services import ai_service
    if get_settings().NEWS_CLASSIFIER == "own" and news_model.table() is not None:
        return None
    return ai_service.classify_headlines if ai_service.news_ai_on() else None


def fallback():
    """Own-first mode: the vendor classifier for the headlines our model is unsure of (None if AI is off)."""
    from .services import ai_service
    own = classifier() is None and news_model.table() is not None
    return ai_service.classify_headlines if own and ai_service.news_ai_on() else None


def fetch(db: Session, today: date) -> ImportReport:
    with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": "BonikBondhu-news/1.0"}) as client:
        report = news_service.import_rows(db, collect(db, today, client, classifier(), fallback()))
    return news_service.drop_unsupported(db, still_supported, report)


def still_supported(e) -> bool:
    """An auto-saved event the current rules would still save (used to clear rows saved before a rule existed)."""
    if e.event_type == "price_shock" and e.commodities and not goods_named(e.headline, e.commodities):
        return False
    return evidence_ok(e.headline, e.event_type) and not (
        not e.districts and e.event_type == "price_shock" and foreign_price(e.headline))


def start_daily(hours: int) -> None:
    """Background daily run for the single app instance: once ~1 minute after
    start (so a host that sleeps refreshes on wake), then every `hours`."""
    from .core.clock import today
    from .db import get_sessionmaker

    def loop() -> None:
        time.sleep(60)
        while True:
            try:
                with get_sessionmaker()() as db, db.begin():
                    r = fetch(db, today())
                log.info("news fetch done", extra={"inserted": r.inserted, "updated": r.updated, "skipped": r.skipped,
                                                   "removed": r.removed})
            except Exception:  # never kill the thread; the next run retries
                log.exception("news fetch failed")
            try:  # SUG-58: yearly World Bank figures; a failure keeps the last values
                from .services import economy_service
                economy_service.refresh()
            except Exception:
                log.exception("economy refresh failed")
            time.sleep(hours * 3600)

    threading.Thread(target=loop, name="news-daily", daemon=True).start()
