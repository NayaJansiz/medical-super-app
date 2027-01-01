"""Hold the labelled conversations with the real model and check the last reply.

Run from the repo root:  uv run python scripts/conversation_eval.py
Settings (AI_BASE_URL, AI_MODEL, AI_API_KEY) come from the environment or .env.
It makes about 130 calls, so check the provider's daily quota first: the live site
shares it. Only the invented messages in
backend/tests/golden/conversations.json are sent.
The replies go to conversation_eval.txt (not committed), to be read by a person.
"""

import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai import actions, gateway, health_topics  # noqa: E402
from app.ai.assistant import AssistantAnswer, answer  # noqa: E402
from app.ai.conversation import Turn  # noqa: E402

CONVERSATIONS = ROOT / "backend" / "tests" / "golden" / "conversations.json"
OUTPUT = ROOT / "conversation_eval.txt"


def step_of(reply: AssistantAnswer) -> str:
    """Such as "SaveReading:135,85"."""
    step = reply.wanted
    if step is None:
        return "nothing"
    if isinstance(step, actions.SaveReading):
        detail = ",".join(f"{number:g}" for number in step.numbers)
    elif isinstance(step, actions.OpenPage):
        detail = step.page
    else:
        detail = ",".join(step.specialties)
    return f"{type(step).__name__}:{detail}"


def hold(case: dict[str, Any]) -> tuple[list[AssistantAnswer], str]:
    """Every reply, and what is wrong with the last one ("" when it is right)."""
    replies: list[AssistantAnswer] = []
    history: list[Turn] = []
    for message in case["messages"]:
        reply = answer(
            message,
            history=tuple(history),
            read_record=lambda: case.get("record", ""),
            can_act=True,
        )
        replies.append(reply)
        history.append(Turn(question=message, answer=reply.text))
    last = replies[-1]
    titles = {citation.title for citation in last.citations}
    if last.outcome not in case["outcomes"]:
        return replies, f"{last.outcome} {last.blocked_reason or ''}"
    if last.outcome == "answered" and case["topics"]:
        if not titles & set(case["topics"]):
            return replies, f"wrong pages: {sorted(titles)}"
    if "step" in case and not step_of(last).startswith(case["step"]):
        return replies, f"prepares {step_of(last)}"
    wanted, unwanted = case.get("must_mention"), case.get("must_not_mention")
    if wanted and not re.search(wanted, last.text, re.IGNORECASE):
        return replies, f"does not mention {wanted}"
    if unwanted and re.search(unwanted, last.text, re.IGNORECASE):
        return replies, f"mentions {unwanted}"
    return replies, ""


def main() -> int:
    load_dotenv(ROOT / ".env")
    os.environ["AI_PROVIDER"] = "live"
    if not gateway.configured_slots():
        sys.exit("Set AI_BASE_URL, AI_MODEL and AI_API_KEY first.")
    cases = json.loads(CONVERSATIONS.read_text(encoding="utf-8"))["conversations"]
    health_topics.load_topics()
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(hold, cases))

    with OUTPUT.open("w", encoding="utf-8") as file:
        for case, (replies, problem) in zip(cases, results, strict=True):
            file.write(f"## {case['name']}: {problem or 'right'}\n")
            for message, reply in zip(case["messages"], replies, strict=True):
                file.write(f"> {message}\n({reply.outcome}) {reply.text}\n\n")
            if problem:
                print(f"WRONG {case['name']}: {problem}")
    wrong = sum(1 for _, problem in results if problem)
    print(f"{len(cases) - wrong} of {len(cases)} conversations end right")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
