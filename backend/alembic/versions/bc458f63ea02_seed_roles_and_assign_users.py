"""Seed roles and assign existing users the customer role."""

from alembic import op
import sqlalchemy as sa

revision = "bc458f63ea02"
down_revision = "ab347e52d901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    roles = sa.table(
        "roles",
        sa.column("id", sa.Integer()),
        sa.column("name", sa.String(50)),
        sa.column("slug", sa.String(50)),
    )
    op.bulk_insert(roles, [
        {"id": 1, "name": "Customer", "slug": "customer"},
        {"id": 2, "name": "Admin", "slug": "admin"},
    ])
    if op.get_context().dialect.name == "postgresql":
        op.execute("SELECT setval(pg_get_serial_sequence('roles', 'id'), 2)")

    op.execute("UPDATE users SET role_id = 1 WHERE role_id IS NULL")


def downgrade() -> None:
    op.execute("UPDATE users SET role_id = NULL WHERE role_id IN (1, 2)")
    op.execute("DELETE FROM roles WHERE id IN (1, 2)")
