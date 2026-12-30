"""Deterministic parsing and validation of what visitors type.

The LLM points at the relevant text ("about 1.5 mil"), and these functions decide
what it means. Nothing here calls a model, so it is fast and fully unit tested.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import phonenumbers
from email_validator import EmailNotValidError, validate_email

# ---------- budget ----------

_WORD_NUMBERS = {
    "half": 0.5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10,
}
_MULTIPLIERS = {
    "k": 1_000, "thousand": 1_000, "grand": 1_000,
    "m": 1_000_000, "mm": 1_000_000, "mn": 1_000_000, "mil": 1_000_000, "mill": 1_000_000,
    "million": 1_000_000, "millions": 1_000_000,
    "bn": 1_000_000_000, "billion": 1_000_000_000,
}
_AMOUNT = re.compile(
    r"(?P<num>\d+(?:[.,]\d+)*)\s*(?P<mult>k|thousand|grand|mm|mn|m|mill|mil|millions|million|bn|billion)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BudgetResult:
    amount: int | None
    note: str | None = None  # "range_upper", "ambiguous", or None


def _word_amount(text: str) -> float | None:
    """Handles 'one and a half million', 'two million', 'half a million'."""
    t = text.lower()
    mult = next((v for k, v in _MULTIPLIERS.items() if re.search(rf"\b{k}\b", t) and len(k) > 2), None)
    if not mult:
        return None
    total = 0.0
    for word, val in _WORD_NUMBERS.items():
        if re.search(rf"\b{word}\b", t):
            total += val
    return total * mult if total else None


def parse_budget(text: str | None) -> BudgetResult:
    if not text:
        return BudgetResult(None)
    t = text.lower().replace("£", " ").replace("gbp", " ").replace("pounds", " ")
    amounts: list[int] = []
    for m in _AMOUNT.finditer(t):
        raw = m.group("num")
        # "1,200,000" style thousands separators vs "1,5" decimals
        if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", raw):
            num = float(raw.replace(",", ""))
        else:
            num = float(raw.replace(",", "."))
        mult = m.group("mult")
        value = num * _MULTIPLIERS[mult.lower()] if mult else num
        amounts.append(int(round(value)))
    if not amounts:
        w = _word_amount(t)
        return BudgetResult(int(w)) if w else BudgetResult(None)

    # "1-1.5m" / "between 1 and 1.5 million" / "1m to 1.5m": a range, use the top of it.
    # Any other text with several amounts ("500k but treat it as 2m") uses the first one.
    is_range = bool(re.search(r"\d\s*(k|m|million)?\s*(-|–|to|and)\s*£?\s*\d", t))
    if len(amounts) > 1 and not is_range:
        amounts = amounts[:1]
    scaled = [m for m in _AMOUNT.finditer(t) if m.group("mult")]
    if len(amounts) > 1 and scaled:
        scale = _MULTIPLIERS[scaled[-1].group("mult").lower()]
        amounts = [a * scale if a < 1000 else a for a in amounts]
        return BudgetResult(max(amounts), "range_upper")
    if len(amounts) > 1:
        return BudgetResult(max(amounts), "range_upper")

    amount = amounts[0]
    if amount < 1000:  # "1.5" or "950" with no unit: we will not guess the scale
        return BudgetResult(None, "ambiguous")
    return BudgetResult(amount)


def has_conflicting_amounts(text: str | None) -> bool:
    """True when a message holds two or more different amounts that are not a range,
    e.g. "500k but treat it as 2m". The bot then asks for one budget instead of guessing."""
    if not text:
        return False
    t = text
    for match in phonenumbers.PhoneNumberMatcher(text, "GB"):
        t = t.replace(match.raw_string, " ")
    t = _POSTCODE.sub(" ", t).lower().replace("£", " ")
    found = [m for m in _AMOUNT.finditer(t) if m.group("mult") or len(m.group("num").replace(",", "")) >= 4]
    if len(found) < 2:
        return False
    if re.search(r"\d\s*(k|m|million)?\s*(-|–|to|and)\s*£?\s*\d", t):
        return False
    values = {parse_budget(m.group(0)).amount for m in found}
    return len(values - {None}) > 1


def format_gbp(amount: int) -> str:
    return f"£{amount:,.0f}"


# ---------- postcode ----------

# Full UK postcode: outward code (AA9A, A9A, A9, A99, AA9, AA99) + inward code (9AA)
_POSTCODE = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b", re.IGNORECASE)
_OUTWARD_ONLY = re.compile(r"^\s*([A-Z]{1,2}\d[A-Z\d]?)\s*$", re.IGNORECASE)


def normalise_postcode(text: str | None) -> str | None:
    """Returns 'GU5 7AQ' for 'gu57aq', ' Gu5  7aq ', 'my postcode is gu5 7aq'. None if no full postcode."""
    if not text:
        return None
    m = _POSTCODE.search(text.upper())
    return f"{m.group(1)} {m.group(2)}" if m else None


def is_partial_postcode(text: str | None) -> bool:
    """True for an outward code only, like 'SW3' or 'gu5'."""
    return bool(text and _OUTWARD_ONLY.match(text))


# ---------- phone and email ----------


def parse_phone(text: str | None) -> str | None:
    """UK numbers by default (07..., 020..., +44...). Returns E.164, or None when invalid."""
    if not text:
        return None
    candidate = re.sub(r"[^\d+]", "", text)
    if len(candidate) < 7:
        return None
    try:
        num = phonenumbers.parse(candidate, "GB")
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(num) and not _is_ofcom_drama_number(num):
        return None
    return phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)


# Ofcom keeps these UK ranges free for TV, film and testing. phonenumbers calls them
# invalid, but reviewers (and this agency's own sample data) use them, so accept them.
_OFCOM_DRAMA = re.compile(
    r"^(7700900\d{3}|207946\d{4}|1632960\d{3}|(113|114|115|116|117|118|121|131|141|151|161)4960\d{3}"
    r"|2896496\d{3}|2920180\d{3}|1914980\d{3}|8081570\d{3}|9098790\d{3})$"
)


def _is_ofcom_drama_number(num: phonenumbers.PhoneNumber) -> bool:
    return num.country_code == 44 and bool(_OFCOM_DRAMA.match(str(num.national_number)))


_EMAIL_IN_TEXT = re.compile(r"[^\s,;<>()]+@[^\s,;<>()]+")


def parse_email(text: str | None) -> str | None:
    if not text:
        return None
    m = _EMAIL_IN_TEXT.search(text)
    if not m:
        return None
    try:
        return validate_email(m.group(0).strip(".").strip(), check_deliverability=False).normalized
    except EmailNotValidError:
        return None


# ---------- yes / no ----------

_YES = re.compile(r"^\s*(y|ya|yes|yeah|yep|yup|sure|ok|okay|please|correct|i do|definitely|absolutely|of course|yes please)\b", re.I)
_NO = re.compile(r"^\s*(n|no|nope|nah|not really|no thanks|nothing|that's all|thats all|i'm good|im good|all good|i don't|i dont)\b", re.I)


def parse_yes_no(text: str | None) -> str | None:
    if not text:
        return None
    if _NO.search(text):
        return "no"
    if _YES.search(text):
        return "yes"
    return None


def mask_phone(phone: str | None) -> str | None:
    return phone[:-6] + "******" if phone and len(phone) > 6 else phone


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return email
    user, domain = email.split("@", 1)
    return f"{user[:1]}***@{domain}"
