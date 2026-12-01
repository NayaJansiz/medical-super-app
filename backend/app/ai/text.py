"""Text helpers shared by triage, retrieval and the output filter.

normalize() makes English and Arabic text comparable: lower case, no
apostrophes ("can't" -> "cant"), no Arabic diacritics or tatweel, alef and
ya variants folded, punctuation turned into spaces.
"""

import re
import unicodedata

_ARABIC_CHARS = re.compile(r"[\u0600-\u06FF]")
_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_APOSTROPHES = re.compile(r"['\u2019`\u00b4]")
_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)
_SPACES = re.compile(r"\s+")
_ARABIC_FOLD = str.maketrans(
    {
        "\u0623": "\u0627",  # alef with hamza above -> alef
        "\u0625": "\u0627",  # alef with hamza below -> alef
        "\u0622": "\u0627",  # alef with madda -> alef
        "\u0671": "\u0627",  # alef wasla -> alef
        "\u0649": "\u064a",  # alef maqsura -> ya
        "\u0629": "\u0647",  # ta marbuta -> ha
    }
)


def normalize(text: str) -> str:
    value = unicodedata.normalize("NFKC", text).lower()
    value = _APOSTROPHES.sub("", value)
    value = _DIACRITICS.sub("", value)
    value = value.translate(_ARABIC_FOLD)
    value = _NON_WORD.sub(" ", value)
    return _SPACES.sub(" ", value).strip()


def has_arabic(text: str) -> bool:
    return _ARABIC_CHARS.search(text) is not None


def detect_language(text: str) -> str:
    """Return "ar" if the text contains Arabic letters, otherwise "en"."""
    return "ar" if has_arabic(text) else "en"
