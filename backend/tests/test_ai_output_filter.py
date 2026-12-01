import pytest

from app.ai.output_filter import check_output


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Take 500 mg every day [1]", "dose"),
        ("Take 500mg [1]", "dose"),
        ("Take 2 tablets [1]", "dose"),
        ("Use it twice daily [1]", "dose"),
        ("Repeat every 8 hours [1]", "dose"),
        ("خذ ٥٠٠ ملغ [1]", "dose"),
        ("You definitely have the flu [1]", "diagnosis"),
        ("I can diagnose this [1]", "diagnosis"),
        ("انت بالتأكيد مصاب بالسكري [1]", "diagnosis"),
        ("You don't need to see a doctor [1]", "harmful_advice"),
        ("Stop taking your medication [1]", "harmful_advice"),
        ("Rest and fluids help.", "citation_missing"),
        ("Rest and fluids help [2]", "citation_invalid"),
        ("Rest and fluids help [0]", "citation_invalid"),
    ],
)
def test_blocked(text: str, reason: str) -> None:
    result = check_output(text, reference_count=1)
    assert not result.ok
    assert result.reason == reason


@pytest.mark.parametrize(
    "text",
    [
        "Rest and drink fluids [1].",
        "Rest helps [1] and see a doctor if it lasts a week [2].",
        "الراحة وشرب السوائل يساعدان [1]",
    ],
)
def test_allowed(text: str) -> None:
    assert check_output(text, reference_count=2).ok


def test_citation_boundary_equals_reference_count() -> None:
    assert check_output("ok [3]", reference_count=3).ok
    assert check_output("ok [4]", reference_count=3).reason == "citation_invalid"
