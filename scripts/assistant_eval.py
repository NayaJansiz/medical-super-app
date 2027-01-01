"""Ask the real model the labelled questions: does it find the right page, and
does it give an answer?

Run from the repo root:  uv run python scripts/assistant_eval.py [sample|held_out|all]
Settings (AI_BASE_URL, AI_MODEL, AI_API_KEY) come from the environment or .env.
It makes three or four calls for each question (about 500 for all, 90 for the
sample), so check the provider's daily quota first: the live site shares it.
Only the invented questions in backend/tests/golden/retrieval_questions.json are
sent.
The answers go to assistant_eval.txt (not committed), to be read by a person.
"""

import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai import gateway, health_topics  # noqa: E402
from app.ai.assistant import AssistantAnswer, answer  # noqa: E402

QUESTIONS = ROOT / "backend" / "tests" / "golden" / "retrieval_questions.json"
OUTPUT = ROOT / "assistant_eval.txt"


def ask(question: str) -> tuple[AssistantAnswer, float]:
    start = time.monotonic()
    return answer(question), time.monotonic() - start


def main() -> int:
    load_dotenv(ROOT / ".env")
    os.environ["AI_PROVIDER"] = "live"
    if not gateway.configured_slots():
        sys.exit("Set AI_BASE_URL, AI_MODEL and AI_API_KEY first.")
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    choice = sys.argv[1] if len(sys.argv) > 1 else "sample"
    cases = [("held out", q["text"], q["topics"]) for q in data["held_out"]]
    if choice != "held_out":
        for name in ("en", "ar", "syrian"):
            cases += [(name, q[name], q["topics"]) for q in data["questions"]]
        cases += [("off topic", text, []) for text in data["off_topic"]]
    if choice == "sample":
        cases = cases[::5]
    health_topics.load_topics()
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(ask, [text for _, text, _ in cases]))

    outcomes: dict[str, Counter[str]] = defaultdict(Counter)
    cited: Counter[str] = Counter()
    with OUTPUT.open("w", encoding="utf-8") as file:
        for (group, text, topics), (result, seconds) in zip(
            cases, results, strict=True
        ):
            titles = [c.title for c in result.citations]
            right = any(title in topics for title in titles)
            outcomes[group][result.outcome] += 1
            cited[group] += right
            file.write(
                f"## {group}: {text}\n{result.outcome} {result.blocked_reason or ''}"
                f" {seconds:.1f}s right={right} {titles}\n{result.text}\n\n"
            )
    for group, counts in outcomes.items():
        print(f"{group}: right page {cited[group]}/{counts.total()}, {dict(counts)}")
    times = sorted(seconds for _, seconds in results)
    print(f"seconds: median {times[len(times) // 2]:.1f}, longest {times[-1]:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
