"""Load the invented medicines when DEMO_MEDICINES is on. Runs at every start.

The live demo has no command line, so a setting in Render is the switch. The
medicines are the seeded ones: invented, unverified and marked synthetic. They
are never added next to real ones, and a problem here never stops the site.
"""

import os
import sys

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import database
from app.db import models  # noqa: F401
from app.modules.pharmacy.models import Drug
from app.scripts.seed import seed_pharmacy


def load(db: Session) -> str:
    real = select(Drug.id).where(Drug.is_synthetic.is_(False)).limit(1)
    if db.scalar(real) is not None:
        return "skipped, the database has real medicines"
    return f"{seed_pharmacy(db)} item(s) added"


def main() -> None:
    if os.getenv("DEMO_MEDICINES", "").strip().lower() not in ("on", "true", "1"):
        return
    if database.engine is None:
        print("Demo medicines: DATABASE_URL is not set.", file=sys.stderr)
        return
    try:
        with Session(database.engine) as db:
            print(f"Demo medicines: {load(db)}.")
    except SQLAlchemyError as error:
        # Only the kind of error: its text can hold the database address.
        print(f"Demo medicines: failed ({type(error).__name__}).", file=sys.stderr)


if __name__ == "__main__":
    main()
