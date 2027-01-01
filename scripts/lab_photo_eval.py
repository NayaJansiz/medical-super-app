"""Show the invented lab reports to the real model and check every number.

Run from the repo root:  uv run python scripts/lab_photo_eval.py
Settings (AI_BASE_URL, AI_MODEL, AI_API_KEY) come from the environment or .env.
It makes one call for each photo in backend/tests/golden/lab_photos.json.
"""

import base64
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai import gateway, lab_photo  # noqa: E402

GOLDEN = ROOT / "backend" / "tests" / "golden"


def main() -> int:
    load_dotenv(ROOT / ".env")
    os.environ["AI_PROVIDER"] = "live"
    if not gateway.configured_slots():
        sys.exit("Set AI_BASE_URL, AI_MODEL and AI_API_KEY first.")
    wrong = 0
    photos = json.loads((GOLDEN / "lab_photos.json").read_text("utf-8"))["photos"]
    for photo in photos:
        picture = (GOLDEN / "lab_photos" / photo["file"]).read_bytes()
        report = lab_photo.read(base64.b64encode(picture).decode())
        rows = [[row.value, row.low, row.high] for row in report.results]
        right = rows == photo["rows"]
        wrong += not right
        print(f"{'right' if right else 'WRONG'} {photo['file']} {report.unread=}")
        for row in report.results:
            print(f"  {row.name}: {row.value:g} {row.unit} [{row.low}, {row.high}]")
    print(f"{len(photos) - wrong} of {len(photos)} photos read without a mistake")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
