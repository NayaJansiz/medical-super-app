"""Remove what identifies a person before text goes to an AI provider.

Removed: links, email addresses, phone and id numbers, full dates and the
signed-in user's own name. Ages, temperatures, blood pressure and amounts stay,
because the question means nothing without them.

KNOWN LIMIT: other names typed as free text cannot be found reliably, nor the
user's own name written in the other alphabet. The screen asks people not to
type names, and Gate G3 requires a no-retention agreement.
"""

import re

from app.ai.text import normalize

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# Invisible direction marks can sit inside a copied phone number.
_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")

_LINK = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")

_MONTHS = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?"
    r"|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
    r"|كانون (?:ال)?[أا]ول|كانون (?:ال)?ثاني|شباط|[آأا]ذار|نيسان|[أا]يار|حزيران"
    r"|تموز|[آا]ب|[أا]يلول|تشرين (?:ال)?[أا]ول|تشرين (?:ال)?ثاني"
    r"|يناير|فبراير|مارس|[أا]بريل|مايو|يونيو|يوليو|[أا]غسطس|سبتمبر|[أا]كتوبر"
    r"|نوفمبر|ديسمبر)"
)
_DATE = re.compile(
    r"\b\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\b"
    r"|\b\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?(?: of)?[ -]{_MONTHS}\b(?:,?[ -]\d{{4}}\b)?"
    rf"|\b{_MONTHS} \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}\b"
    rf"|\b{_MONTHS} \d{{4}}\b",
    re.IGNORECASE,
)
# Spaces only join digits after +, 0 or 963, so "120 80 and 130 85" survives.
_NUMBER = re.compile(
    r"(?<![\w.])(?:\+|00?(?=\d)|963)\d*(?:[\s().-]{0,2}\d){6,}(?!\w)"
    r"|(?<![\w.])\d{2,4}(?:-\d{2,4}){2,}(?!\w)"
    r"|(?<!\w)[A-Za-z]{0,3}-?\d{7,}(?!\w)"
)
_WORD = re.compile(r"\w+")
# "and", "for", "with", "to" are written onto the next word in Arabic.
_ARABIC_PREFIXES = ("و", "ل", "ب", "ف", "ك")


def _without_names(text: str, names: tuple[str, ...]) -> str:
    parts = {part for name in names for part in normalize(name).split()}
    # Short parts ("al", "bin", "ال") are ordinary words far too often.
    parts = {part for part in parts if len(part) >= 3}

    def replace(match: re.Match[str]) -> str:
        word = normalize(match.group())
        if word in parts:
            return "[name]"
        if word.startswith(_ARABIC_PREFIXES) and word[1:] in parts:
            return "[name]"
        return match.group()

    return _WORD.sub(replace, text) if parts else text


def redact(text: str, names: tuple[str, ...] = ()) -> str:
    """The text without personal details. `names`: the signed-in user's own."""
    value = _INVISIBLE.sub("", text).translate(_DIGITS)
    value = _LINK.sub("[link]", value)
    value = _EMAIL.sub("[email]", value)
    value = _DATE.sub("[date]", value)
    value = _NUMBER.sub("[number]", value)
    return _without_names(value, names)
