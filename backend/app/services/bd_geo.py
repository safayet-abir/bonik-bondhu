"""Bangladesh districts: free-text profile district -> canonical name -> division (SUG-67/68).

Canonical names and divisions are those of `ml/yield_risk/data/districts.csv` (BBS / OCHA spelling); the
second field lists other spellings people type, English and Bangla. Unknown text -> None (callers then use
national figures). Pure lookups, no I/O."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

DISTRICTS = {  # canonical: (division, other spellings)
    "Bagerhat": ("Khulna", "বাগেরহাট"),
    "Bandarban": ("Chittagong", "বান্দরবান"),
    "Barguna": ("Barisal", "বরগুনা"),
    "Barisal": ("Barisal", "বরিশাল barishal"),
    "Bhola": ("Barisal", "ভোলা"),
    "Bogra": ("Rajshahi", "বগুড়া bogura"),
    "Brahmanbaria": ("Chittagong", "ব্রাহ্মণবাড়িয়া"),
    "Chandpur": ("Chittagong", "চাঁদপুর"),
    "Chapai Nawabganj": ("Rajshahi", "চাঁপাইনবাবগঞ্জ chapainawabganj nawabganj"),
    "Chittagong": ("Chittagong", "চট্টগ্রাম chattogram"),
    "Chuadanga": ("Khulna", "চুয়াডাঙ্গা"),
    "Comilla": ("Chittagong", "কুমিল্লা cumilla"),
    "Cox's Bazar": ("Chittagong", "কক্সবাজার"),
    "Dhaka": ("Dhaka", "ঢাকা"),
    "Dinajpur": ("Rangpur", "দিনাজপুর"),
    "Faridpur": ("Dhaka", "ফরিদপুর"),
    "Feni": ("Chittagong", "ফেনী"),
    "Gaibandha": ("Rangpur", "গাইবান্ধা"),
    "Gazipur": ("Dhaka", "গাজীপুর"),
    "Gopalganj": ("Dhaka", "গোপালগঞ্জ"),
    "Habiganj": ("Sylhet", "হবিগঞ্জ"),
    "Jamalpur": ("Mymensingh", "জামালপুর"),
    "Jessore": ("Khulna", "যশোর jashore"),
    "Jhalokati": ("Barisal", "ঝালকাঠি jhalokathi"),
    "Jhenaidah": ("Khulna", "ঝিনাইদহ"),
    "Joypurhat": ("Rajshahi", "জয়পুরহাট"),
    "Khagrachhari": ("Chittagong", "খাগড়াছড়ি khagrachari"),
    "Khulna": ("Khulna", "খুলনা"),
    "Kishoreganj": ("Dhaka", "কিশোরগঞ্জ kishorganj"),
    "Kurigram": ("Rangpur", "কুড়িগ্রাম"),
    "Kushtia": ("Khulna", "কুষ্টিয়া"),
    "Lakshmipur": ("Chittagong", "লক্ষ্মীপুর laxmipur"),
    "Lalmonirhat": ("Rangpur", "লালমনিরহাট"),
    "Madaripur": ("Dhaka", "মাদারীপুর"),
    "Magura": ("Khulna", "মাগুরা"),
    "Manikganj": ("Dhaka", "মানিকগঞ্জ"),
    "Meherpur": ("Khulna", "মেহেরপুর"),
    "Moulvibazar": ("Sylhet", "মৌলভীবাজার maulvibazar"),
    "Munshiganj": ("Dhaka", "মুন্সীগঞ্জ মুন্সিগঞ্জ"),
    "Mymensingh": ("Mymensingh", "ময়মনসিংহ"),
    "Naogaon": ("Rajshahi", "নওগাঁ"),
    "Narail": ("Khulna", "নড়াইল"),
    "Narayanganj": ("Dhaka", "নারায়ণগঞ্জ"),
    "Narsingdi": ("Dhaka", "নরসিংদী"),
    "Natore": ("Rajshahi", "নাটোর"),
    "Netrokona": ("Mymensingh", "নেত্রকোণা নেত্রকোনা netrakona"),
    "Nilphamari": ("Rangpur", "নীলফামারী"),
    "Noakhali": ("Chittagong", "নোয়াখালী"),
    "Pabna": ("Rajshahi", "পাবনা"),
    "Panchagarh": ("Rangpur", "পঞ্চগড়"),
    "Patuakhali": ("Barisal", "পটুয়াখালী"),
    "Pirojpur": ("Barisal", "পিরোজপুর"),
    "Rajbari": ("Dhaka", "রাজবাড়ী"),
    "Rajshahi": ("Rajshahi", "রাজশাহী"),
    "Rangamati": ("Chittagong", "রাঙ্গামাটি রাঙামাটি"),
    "Rangpur": ("Rangpur", "রংপুর"),
    "Satkhira": ("Khulna", "সাতক্ষীরা"),
    "Shariatpur": ("Dhaka", "শরীয়তপুর"),
    "Sherpur": ("Mymensingh", "শেরপুর"),
    "Sirajganj": ("Rajshahi", "সিরাজগঞ্জ"),
    "Sunamganj": ("Sylhet", "সুনামগঞ্জ"),
    "Sylhet": ("Sylhet", "সিলেট"),
    "Tangail": ("Dhaka", "টাঙ্গাইল"),
    "Thakurgaon": ("Rangpur", "ঠাকুরগাঁও"),
}

# Upazilas our owners and suppliers use: English -> Bangla.
# shortcut: a short hand list; an unlisted name still works in the script the owner typed (news_feed.collect), but
# an English-typed one gets no Bangla headlines — extend when owners add new upazilas.
UPAZILAS_BN = {"Savar": "সাভার", "Ashulia": "আশুলিয়া", "Dhamrai": "ধামরাই", "Kaliakair": "কালিয়াকৈর",
               "Keraniganj": "কেরানীগঞ্জ", "Mirpur": "মিরপুর", "Tejgaon": "তেজগাঁও", "Madhabdi": "মাধবদী",
               "Trishal": "ত্রিশাল", "Sarail": "সরাইল", "Puthia": "পুঠিয়া", "Boalia": "বোয়ালিয়া",
               "Birganj": "বীরগঞ্জ", "Tongi": "টঙ্গী"}


def _key(text: str) -> str:
    return re.sub(r"[\s'’.-]|district|জেলা", "", text.lower())


_INDEX = {_key(alias): name for name, (_, other) in DISTRICTS.items() for alias in (name, *other.split())}


def district(text: str | None) -> str | None:
    """Canonical district name, or None."""
    return _INDEX.get(_key(text or ""))


def division_of(text: str | None) -> str | None:
    d = district(text)
    return DISTRICTS[d][0] if d else None


_PLACES_EN = {unicodedata.normalize("NFC", bn): en for en, bn in
              [(n, w) for n, (_, other) in DISTRICTS.items() for w in other.split() if not w.isascii()]
              + list(UPAZILAS_BN.items())}


def english(place: str) -> str:
    """The English name of a district or upazila typed in Bangla ("সাভার উপজেলা" -> "Savar"); else the text itself."""
    bare = re.sub(r"\s+(?:উপজেলা|জেলা|থানা|সদর)$", "", unicodedata.normalize("NFC", place).strip())
    return _PLACES_EN.get(bare, place.strip())


def _fold(text: str) -> str:
    """One spelling for letters people mix: সিঙ্গাইর / সিংগাইর, ফুলবাড়ী / ফুলবাড়ি."""
    text = unicodedata.normalize("NFC", text).casefold().replace("ী", "ি").replace("ূ", "ু").replace("ঙ্গ", "ংগ")
    return re.sub(r"[\s'’.-]", "", text)


def _upazilas() -> dict[str, str]:
    """Every upazila of the government list, in either script -> one English name."""
    out: dict[str, str] = {}
    for en, bn in json.loads((Path(__file__).resolve().parents[1] / "data" / "upazilas_bd.json").read_text("utf-8"))["names"]:
        name = out.setdefault(_fold(bn), en)  # দৌলতপুর is Daulatpur and Doulatpur on the list: one name for both
        out.setdefault(_fold(en), name)
    return out


_UPAZILAS = _upazilas()


def upazila(place: str) -> str:
    """The list's English name of an upazila typed in either script; else the text itself."""
    return _UPAZILAS.get(_fold(place), place)
