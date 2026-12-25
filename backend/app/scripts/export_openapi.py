"""Write the API description that the frontend types are generated from.

Run `make api-types` after changing a route or a schema.
"""

import json
from pathlib import Path

from app.main import app

OPENAPI_FILE = Path(__file__).resolve().parents[3] / "frontend" / "openapi.json"


def render() -> str:
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    OPENAPI_FILE.write_text(render(), encoding="utf-8")
    print(f"Wrote {OPENAPI_FILE}")
