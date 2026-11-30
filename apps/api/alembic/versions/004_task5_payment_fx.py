"""Keep the exchange rate snapshot for registered payments."""

from alembic import op
import sqlalchemy as sa

revision = "004_task5_payment_fx"
down_revision = "003_task5_alert_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("renewals", sa.Column("exchange_rate", sa.Numeric(18, 8), nullable=True))
    op.add_column("renewals", sa.Column("exchange_rate_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("renewals", "exchange_rate_date")
    op.drop_column("renewals", "exchange_rate")
