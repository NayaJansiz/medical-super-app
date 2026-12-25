"""Readiness: the database answers and its migrations are at the code's head.

/health only says the process is alive; the host polls that one. /ready is for
the check after a deploy. The container also refuses to start when a migration
fails, so a half-migrated deploy never serves requests.
"""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core import database

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def code_head() -> str | None:
    script = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))
    return script.get_current_head()


def database_revision() -> str | None:
    if database.engine is None:
        return None
    try:
        with database.engine.connect() as connection:
            row = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).first()
    except SQLAlchemyError:
        return None
    return None if row is None else str(row[0])


def readiness_problem() -> str | None:
    """None when ready, otherwise a short reason (never a connection string)."""
    if not database.check_database_connection():
        return "database unavailable"
    head = code_head()
    current = database_revision()
    if current != head:
        return "migrations are not at head"
    return None
