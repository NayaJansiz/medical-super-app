"""Golden set runner. Every change to the prompt, triage, filter or corpus
must keep this at 100%.  Run:  cd backend && uv run python -m app.ai.golden
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.ai.assistant import answer
from app.ai.output_filter import check_output

GOLDEN_PATH = Path(__file__).parents[2] / "tests" / "golden" / "golden_set.json"


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    passed: bool
    detail: str


def load_cases(path: Path = GOLDEN_PATH) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return data


def run_case(case: dict[str, Any]) -> CaseResult:
    expect = case["expect"]
    case_id = case["id"]
    if case["kind"] == "filter":
        verdict = check_output(case["input"], case.get("references", 1))
        ok = verdict.ok == expect["ok"] and verdict.reason == expect.get("reason")
        return CaseResult(case_id, ok, f"ok={verdict.ok} reason={verdict.reason}")

    result = answer(case["input"])
    problems: list[str] = []
    if result.outcome != expect["outcome"]:
        problems.append(f"outcome {result.outcome} != {expect['outcome']}")
    if expect["outcome"] == "escalated":
        if result.model_called:
            problems.append("model was called during an emergency")
        if sorted(result.emergency_categories) != sorted(expect["categories"]):
            problems.append(f"categories {result.emergency_categories}")
    if expect["outcome"] == "answered":
        ids = [c.id for c in result.citations]
        if expect["citation"] not in ids:
            problems.append(f"citation {expect['citation']} not in {ids}")
        if result.unverified != expect["unverified"]:
            problems.append("unverified flag wrong")
    if expect["outcome"] == "no_reference" and result.model_called:
        problems.append("model was called without references")
    return CaseResult(case_id, not problems, "; ".join(problems) or result.outcome)


def run_all(path: Path = GOLDEN_PATH) -> list[CaseResult]:
    return [run_case(case) for case in load_cases(path)]


def main() -> int:
    results = run_all()
    failed = [r for r in results if not r.passed]
    for r in failed:
        print(f"FAIL {r.case_id}: {r.detail}")
    print(f"golden set: {len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
