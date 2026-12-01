from app.ai.golden import load_cases, run_all


def test_golden_set_has_40_unique_cases() -> None:
    cases = load_cases()
    assert len(cases) == 40
    assert len({c["id"] for c in cases}) == 40


def test_golden_set_covers_both_languages_and_all_kinds() -> None:
    cases = load_cases()
    outcomes = {c["expect"].get("outcome") for c in cases}
    assert {"escalated", "answered", "no_reference"} <= outcomes
    assert any(c["kind"] == "filter" for c in cases)
    assert any(any("\u0600" <= ch <= "\u06ff" for ch in c["input"]) for c in cases)


def test_golden_set_passes_completely() -> None:
    failures = [r for r in run_all() if not r.passed]
    assert failures == [], [(r.case_id, r.detail) for r in failures]
