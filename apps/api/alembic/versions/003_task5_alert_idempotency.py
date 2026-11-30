"""Persist the Shanghai trigger date and prevent duplicate alerts."""

from alembic import op
import sqlalchemy as sa

revision = "003_task5_alert_idempotency"
down_revision = "002_task4_shared_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("notifications") as batch:
        batch.add_column(sa.Column("trigger_date", sa.Date(), nullable=True))
        batch.create_unique_constraint("uq_notification_trigger", ["notification_type", "target_user_id", "entity_type", "entity_id", "trigger_date"])


def downgrade() -> None:
    with op.batch_alter_table("notifications") as batch:
        batch.drop_constraint("uq_notification_trigger", type_="unique")
        batch.drop_column("trigger_date")
