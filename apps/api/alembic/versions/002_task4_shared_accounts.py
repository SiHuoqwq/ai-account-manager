"""Persist shared-account state."""

from alembic import op
import sqlalchemy as sa


revision = "002_task4_shared_accounts"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("is_shared", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index("ix_accounts_is_shared", "accounts", ["is_shared"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_accounts_is_shared", table_name="accounts")
    op.drop_column("accounts", "is_shared")
