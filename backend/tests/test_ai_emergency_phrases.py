"""H1: emergency wording, tuned and held out, plus everyday questions.

emergency_tuning.json   phrases the patterns were written for; must all pass.
emergency_heldout.json  phrases by people who have not read the patterns; the
                        misses are printed, never tuned on (see its "about").
"""

import json
from pathlib import Path
from typing import Any

import pytest

from app.ai import assistant, gateway
from app.ai.assistant import EMERGENCY_LINE, answer
from app.ai.schemas import AIRequest, AIResponse
from app.ai.triage import CATEGORY_PATTERNS, triage

GOLDEN = Path(__file__).parent / "golden"


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((GOLDEN / name).read_text(encoding="utf-8"))
    return data


TUNING = load("emergency_tuning.json")


@pytest.mark.parametrize("case", TUNING["emergencies"], ids=lambda c: c["text"])
def test_known_emergency_wording_escalates(case: dict[str, str]) -> None:
    result = triage(case["text"])
    assert result is not None
    assert case["category"] in result.categories


@pytest.mark.parametrize("text", TUNING["safe"])
def test_everyday_questions_do_not_escalate(text: str) -> None:
    assert triage(text) is None


def test_heldout_file_is_usable_and_reports_misses() -> None:
    heldout = load("emergency_heldout.json")
    tuned = {c["text"] for c in TUNING["emergencies"]}
    cases = heldout["emergencies"]
    assert all(c["category"] in CATEGORY_PATTERNS for c in cases)
    assert not tuned & {c["text"] for c in cases}, "a held-out phrase was tuned on"
    missed = [c["text"] for c in cases if triage(c["text"]) is None]
    alarms = [t for t in heldout["safe"] if triage(t) is not None]
    print(f"held-out: missed {len(missed)}/{len(cases)}: {missed}")
    print(f"held-out: false alarms {len(alarms)}/{len(heldout['safe'])}: {alarms}")


@pytest.mark.parametrize(
    ("question", "language"), [("I have a mild headache", "en"), ("عندي صداع", "ar")]
)
@pytest.mark.parametrize("outcome", ["no_reference", "blocked", "unavailable"])
def test_replies_without_an_answer_carry_the_emergency_line(
    monkeypatch: pytest.MonkeyPatch, question: str, language: str, outcome: str
) -> None:
    def unsafe(request: AIRequest, timeout: float) -> AIResponse:
        if request.task == "emergency_check":
            return AIResponse(text="none", provider="mock")
        return AIResponse(text="Take 500 mg [1]", provider="mock")

    if outcome == "no_reference":
        monkeypatch.setattr(assistant, "retrieve", lambda text: [])
    elif outcome == "blocked":
        monkeypatch.setattr(gateway, "complete", unsafe)
    else:
        monkeypatch.setenv("AI_KILL_SWITCH", "true")
    result = answer(question)
    assert result.outcome == outcome
    assert EMERGENCY_LINE[language] in result.text
