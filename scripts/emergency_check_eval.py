"""Ask the real model about every dialect phrase and report what it misses.

Run from the repo root:  uv run python scripts/emergency_check_eval.py
Settings (AI_BASE_URL, AI_MODEL, AI_API_KEY) come from the environment or .env.
It makes one call per phrase (32), so check the provider's daily quota first.
Only the invented phrases in backend/tests/golden/dialect_phrases.json are sent.
"""

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai import emergency_check, gateway  # noqa: E402
from app.ai.errors import AIGatewayError  # noqa: E402

PHRASES = ROOT / "backend" / "tests" / "golden" / "dialect_phrases.json"


def verdict_for(text: str) -> str:
    try:
        return emergency_check.check(text, gateway.timeout_seconds())
    except AIGatewayError as error:
        return f"no verdict ({type(error).__name__})"


def main() -> int:
    load_dotenv(ROOT / ".env")
    os.environ["AI_PROVIDER"] = "live"
    if not gateway.configured_slots():
        sys.exit("Set AI_BASE_URL, AI_MODEL and AI_API_KEY first.")
    data = json.loads(PHRASES.read_text(encoding="utf-8"))

    asked: dict[str, int] = defaultdict(int)
    missed: dict[str, list[str]] = defaultdict(list)
    unclear = 0
    for phrase in data["emergencies"]:
        dialect = phrase["dialect"]
        verdict = verdict_for(phrase["text"])
        asked[dialect] += 1
        if verdict.startswith("no verdict"):
            unclear += 1
        elif verdict == "none":
            missed[dialect].append(phrase["text"])
        elif verdict != phrase["kind"]:
            print(f"wrong kind ({verdict}, not {phrase['kind']}): {phrase['text']}")
    alarms = []
    for phrase in data["safe"]:
        verdict = verdict_for(phrase["text"])
        if verdict.startswith("no verdict"):
            unclear += 1
        elif verdict != "none":
            alarms.append(phrase["text"])

    print("\n| Dialect | Emergencies | Missed |\n|---|---|---|")
    for dialect, count in asked.items():
        print(f"| {dialect} | {count} | {len(missed[dialect])} |")
    for dialect, texts in missed.items():
        for text in texts:
            print(f"MISSED ({dialect}): {text}")
    print(f"\nFalse alarms: {len(alarms)} of {len(data['safe'])} {alarms}")
    print(f"No verdict: {unclear}. Those questions would not be answered.")
    return 1 if unclear or any(missed.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
