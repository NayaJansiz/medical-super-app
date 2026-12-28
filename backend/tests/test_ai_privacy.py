"""R1b: what a model provider is allowed to see."""

import pytest

from app.ai.privacy import redact


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("call 0944 123 456 now", "call [number] now"),
        ("+963 944-123-456", "[number]"),
        ("رقمي ٠٩٤٤١٢٣٤٥٦", "رقمي [number]"),
        ("رقمي \u200e0944\u200f123456", "رقمي [number]"),
        ("my id is 01020304050", "my id is [number]"),
        ("file AB1234567", "file [number]"),
        ("mail a.b@c.example please", "mail [email] please"),
        ("see https://x.example/a?b=1 ok", "see [link] ok"),
        ("born 12/03/1980", "born [date]"),
        ("born 1980-03-12", "born [date]"),
        ("since March 5, 2026", "since [date]"),
        ("مواليد ٥ آذار ١٩٨٠", "مواليد [date]"),
        ("من تشرين الثاني 2025", "من [date]"),
    ],
)
def test_personal_details_are_removed(text: str, expected: str) -> None:
    assert redact(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "fever of 39.5 for 3 days, age 45",
        "blood pressure 140/90, then 120 80 and 130 85",
        "sugar 110 120 130 140",
        "took 30 pills",
        "0.5 1.5 2.5 3.5",
        "vitamin B12 is low, platelets 250000",
        "it may 10 times get worse",
        "حرارته 39 من يومين وضغطه 150 على 95",
    ],
)
def test_medical_numbers_stay(text: str) -> None:
    assert redact(text) == text


@pytest.mark.parametrize(
    ("text", "names", "expected"),
    [
        ("I am Lina, LINA example.", ("Lina Example",), "I am [name], [name] [name]."),
        ("أنا سامر وسامر تعبان", ("سامر المثال",), "أنا [name] [name] تعبان"),
        ("أحمد مريض", ("احمد",), "[name] مريض"),
        ("the all day pain", ("Al Bin",), "the all day pain"),
        ("nothing to hide", (), "nothing to hide"),
    ],
)
def test_the_users_own_name_is_removed(
    text: str, names: tuple[str, ...], expected: str
) -> None:
    assert redact(text, names) == expected
