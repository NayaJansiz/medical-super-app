"""Make audit_logs append-only on PostgreSQL.

Revision ID: 20261203_0007
Revises: 20261129_0006
Create Date: 2026-12-03

A trigger rejects UPDATE, DELETE and TRUNCATE on audit_logs, so even a bug in
the application cannot rewrite history. INSERT is untouched. This does not
stop a database owner or superuser who disables the trigger: for production,
also give the application's database role INSERT and SELECT only on this
table. SQLite (used by unit tests) has no such trigger, so this is a no-op
there.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261203_0007"
down_revision: str | None = "20261129_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if not _is_postgres():
        return
    op.execute(
        """
        CREATE FUNCTION audit_logs_block_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_logs is append-only (% not allowed)', TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_no_update_delete
        BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION audit_logs_block_change()
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_no_truncate
        BEFORE TRUNCATE ON audit_logs
        FOR EACH STATEMENT EXECUTE FUNCTION audit_logs_block_change()
        """
    )


def downgrade() -> None:
    if not _is_postgres():
        return
    op.execute("DROP TRIGGER IF EXISTS audit_logs_no_truncate ON audit_logs")
    op.execute("DROP TRIGGER IF EXISTS audit_logs_no_update_delete ON audit_logs")
    op.execute("DROP FUNCTION IF EXISTS audit_logs_block_change()")
