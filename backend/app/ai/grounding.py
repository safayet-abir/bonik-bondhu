"""Grounding check (SUG-23, FR-ADV-03) and forbidden phrases (FR-ADV-05).

Every number in an advisor reply must appear in this turn's tool output,
the user's own message or today's date; small whole numbers 1–31 (day and
week counts) are always allowed. Bangla digits, thousands commas and
"Tk"/"৳" are normalised, and 18000 == 18,000 == 18000.00."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
SMALL = frozenset(Decimal(i) for i in range(1, 32))
# পরিশোধযোগ্য = payable, উল্লেখযোগ্য = notable: not "eligible" (live, 13 Dec: an installment answer was thrown away)
_FORBIDDEN = re.compile(r"\bapproved\b|\beligib\w*|credit score|probability of default|\bguaranteed?\b|"
                        r"অনুমোদিত|(?<!পরিশোধ)(?<!উল্লেখ)যোগ্য|ক্রেডিট স্কোর", re.IGNORECASE)


def numbers(text: str) -> set[Decimal]:
    out: set[Decimal] = set()
    for m in _NUM.finditer((text or "").translate(BN_DIGITS)):
        try:
            out.add(Decimal(m.group().replace(",", "")))
        except InvalidOperation:
            continue
    return out


# Hosted models sometimes slip Hindi letters or half-Latin words into Bangla ("পिछले", "জoles", 14 Dec): not for an owner
_BROKEN = re.compile(r"[\u0900-\u0963\u0966-\u097F\u0A00-\u0DFF\u0600-\u06FF\u3040-\u9FFF]|[ঀ-৿][A-Za-z]|[A-Za-z][ঀ-৿]")
_TAKA = re.compile(r"((?:Tk|৳)\s*)([0-9০-৯](?:[0-9০-৯,]*[0-9০-৯])?)|(?<![0-9০-৯,])([0-9০-৯]{1,3}(?:,[0-9০-৯]{2,3})*,[0-9০-৯]{3,4})(?![0-9০-৯])")


_QUOTED = re.compile(r"[“\"][^”\"]*[”\"]|https?://\S+")


def broken_script(text: str) -> bool:
    """Letters of another script, or English words left lying in a Bangla sentence ("বাঁקי", "খাবার,transportation", 14 Dec)."""
    text = text or ""
    if _BROKEN.search(text) or any(c.isalpha() and not re.match(r"[ঀ-৿\u0964\u0965]|[A-Za-zÀ-ɏ]", c) for c in text):
        return True
    rest = _QUOTED.sub(" ", text)  # an English headline in quotes is fine
    return bool(re.search(r"[ঀ-৿]", rest) and re.search(r"(?<![A-Za-z])[a-z]{3,}(?![A-Za-z])", rest))


def tidy(reply: str, lang: str) -> str:
    """Plain text with South-Asian commas (৬,০০০০ -> ৬০,০০০); no digit changes."""
    def regroup(m: re.Match) -> str:
        digits = (m[2] or m[3]).translate(BN_DIGITS).replace(",", "")
        head, tail = digits[:-3], digits[-3:]
        text = (re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head) + "," if head else "") + tail
        return (m[1] or "") + (text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else text)
    return _TAKA.sub(regroup, re.sub(r"\*\*|__|^#+ *", "", reply, flags=re.MULTILINE)).strip()


def grounded(reply: str, sources: list[str]) -> bool:
    allowed = set(SMALL).union(*(numbers(s) for s in sources))
    return numbers(reply) <= allowed


def has_raw_code(text: str) -> bool:
    """An internal name such as `ready_for_lender_review` in the reply (live, 13 Dec): not words for an owner."""
    return bool(re.search(r"\b[a-z]+(?:_[a-z]+)+\b", re.sub(r"https?://\S+", "", text or "")))


def has_forbidden(text: str) -> bool:
    return bool(_FORBIDDEN.search(text or ""))
