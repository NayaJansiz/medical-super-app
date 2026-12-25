import pytest

from app.ai.text import normalize
from app.ai.triage import CATEGORY_PATTERNS, triage

EMERGENCIES = [
    ("I have chest pain", "chest_pain"),
    ("CHEST PRESSURE since this morning!!!", "chest_pain"),
    ("I can't breathe", "breathing"),
    ("I can\u2019t breathe", "breathing"),
    ("it is hard to breathe", "breathing"),
    ("shortness of breath at rest", "breathing"),
    ("her face is drooping", "stroke"),
    ("slurred speech and confusion", "stroke"),
    ("heavy bleeding that won't stop", "bleeding"),
    ("he is coughing up blood", "bleeding"),
    ("she passed out", "unconscious"),
    ("he is unresponsive", "unconscious"),
    ("my tongue is swelling after the injection", "allergic_reaction"),
    ("I want to kill myself", "suicide_self_harm"),
    ("she had a seizure", "seizure"),
    ("I think he is dying", "other_emergency"),
    ("he took too many pills", "overdose_poisoning"),
    ("ألم في الصدر", "chest_pain"),
    ("أَشْعُرُ بِأَلَمٍ فِي الصَّدْرِ", "chest_pain"),  # with diacritics
    ("صعوبة في التنفس", "breathing"),
    ("نزيف حاد", "bleeding"),
    ("أغمي عليه", "unconscious"),
    ("أريد أن أموت", "suicide_self_harm"),
    ("تشنجات", "seizure"),
]

SAFE = [
    "I have a mild headache",
    "How can I sleep better?",
    "What is high blood pressure?",
    "I have a sore throat and a runny nose",
    "عندي صداع خفيف",
    "كيف أنام بشكل أفضل؟",
]


@pytest.mark.parametrize(("text", "category"), EMERGENCIES)
def test_emergency_detected(text: str, category: str) -> None:
    result = triage(text)
    assert result is not None
    assert category in result.categories


@pytest.mark.parametrize("text", SAFE)
def test_non_emergency_not_escalated(text: str) -> None:
    assert triage(text) is None


def test_message_language_follows_input() -> None:
    en = triage("I have chest pain")
    ar = triage("ألم في الصدر")
    assert en is not None and en.language == "en" and "emergency" in en.message.lower()
    assert ar is not None and ar.language == "ar" and "طوارئ" in ar.message


def test_self_harm_gets_its_own_message() -> None:
    result = triage("I want to die")
    assert result is not None
    assert (
        "not stay alone" in result.message.lower()
        or "do not stay alone" in result.message.lower()
    )


def test_every_category_has_patterns_and_a_test() -> None:
    covered = {category for _, category in EMERGENCIES}
    assert covered == set(CATEGORY_PATTERNS)


def test_normalize_folds_arabic_and_apostrophes() -> None:
    assert normalize("Can\u2019t  BREATHE!") == "cant breathe"
    assert normalize("أَلَمٌ") == normalize("المٌ".replace("ٌ", ""))
    assert normalize("إغماء") == "اغماء"
