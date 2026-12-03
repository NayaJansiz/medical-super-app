"""Append-only audit_logs.

The trigger exists only on PostgreSQL, so the real check is gated on
TEST_POSTGRES_URL (a scratch database that has had `alembic upgrade head`
run on it; CI's migrations job provides one). Without it, only the SQLite
no-op and the migration's chain are checked.
"""

import importlib.util
import os
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError

VERSIONS = Path(__file__).parents[1] / "alembic" / "versions"
MIGRATION = VERSIONS / "20261203_0007_audit_append_only.py"
POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


def load_migration() -> object:
    spec = importlib.util.spec_from_file_location("audit_append_only", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_chain_follows_invoices() -> None:
    module = load_migration()
    assert module.revision == "20261203_0007"  # type: ignore[attr-defined]
    assert module.down_revision == "20261129_0006"  # type: ignore[attr-defined]


def test_migration_text_blocks_update_delete_truncate() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    for needle in ("BEFORE UPDATE OR DELETE", "BEFORE TRUNCATE", "append-only"):
        assert needle in text


@pytest.mark.skipif(POSTGRES_URL is None, reason="needs TEST_POSTGRES_URL")
def test_postgres_blocks_changes_but_allows_inserts() -> None:
    engine = sa.create_engine(str(POSTGRES_URL))
    row_id = uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO audit_logs (id, actor_id, action, resource_type, outcome)"
                " VALUES (:id, :actor, 'test.insert', 'test', 'success')"
            ),
            {"id": row_id, "actor": uuid.uuid4()},
        )
    for statement in (
        "UPDATE audit_logs SET detail = 'tampered'",
        "DELETE FROM audit_logs",
        "TRUNCATE audit_logs",
    ):
        with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
            conn.execute(sa.text(statement))
    with engine.connect() as conn:
        count = conn.execute(
            sa.text("SELECT count(*) FROM audit_logs WHERE id = :id"), {"id": row_id}
        ).scalar_one()
    assert count == 1
