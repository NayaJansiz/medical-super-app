"""Call each real AI provider once and print rows for DECISIONS.md.

Run from the repo root, VPN off:  uv run python scripts/feasibility.py
Keys come from the environment or the local .env. Only a fixed test sentence
is sent. Keys are never printed.
"""

import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai import gateway  # noqa: E402
from app.ai.errors import AIGatewayError  # noqa: E402
from app.ai.schemas import AIRequest, Message  # noqa: E402

SERVICES = {"primary": "Primary (AI_*)", "fallback": "Fallback (AI_FALLBACK_*)"}


def check(name: str) -> str:
    request = AIRequest(
        task="feasibility",
        messages=[Message(role="user", content="Reply with the single word: ready")],
    )
    try:
        gateway.probe(name, request)
    except AIGatewayError as error:
        return f"no ({error})"
    except Exception as error:  # report it and go on to the next provider
        return f"no ({type(error).__name__})"
    return "yes"


def main() -> int:
    load_dotenv(ROOT / ".env")
    print(
        "| Service | Works for us? | Works from Syria? | Free limits "
        "| Fallback | Date checked |"
    )
    print(
        "|---------|---------------|-------------------|-------------"
        "|----------|--------------|"
    )
    results = []
    for name, label in SERVICES.items():
        result = check(name)
        results.append(result)
        print(f"| {label} | {result} | ? | ? | mock | {date.today().isoformat()} |")
    print(
        "\nFill the two '?' cells yourself: this script cannot tell where you are "
        "or whether a VPN is on."
    )
    return 0 if "yes" in results else 1


if __name__ == "__main__":
    sys.exit(main())
