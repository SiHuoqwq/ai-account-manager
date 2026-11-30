"""Preserve lifecycle checklists, snapshots and completion evidence."""
from alembic import op
import sqlalchemy as sa

revision = "005_task6_workflows"
down_revision = "004_task5_payment_fx"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workflow_runs",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
                    sa.Column("kind", sa.String(20), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_workflow_runs_user_id", "workflow_runs", ["user_id"])
    op.create_table("onboarding_templates", sa.Column("job_title", sa.String(120), primary_key=True),
                    sa.Column("tool_ids", sa.JSON(), nullable=False))
    with op.batch_alter_table("lifecycle_tasks") as batch:
        for name, table in (("run_id", "workflow_runs"), ("recipient_user_id", "users"), ("completed_by_user_id", "users")):
            batch.add_column(sa.Column(name, sa.Integer()))
            batch.create_foreign_key("fk_lifecycle_tasks_" + name, table, [name], ["id"])
        batch.add_column(sa.Column("action", sa.String(40)))
        batch.add_column(sa.Column("snapshot", sa.JSON()))
        batch.add_column(sa.Column("resolution", sa.String(40)))
        batch.add_column(sa.Column("external_reference", sa.String(240)))
        batch.create_index("ix_lifecycle_tasks_run_id", ["run_id"])


def downgrade():
    with op.batch_alter_table("lifecycle_tasks") as batch:
        batch.drop_index("ix_lifecycle_tasks_run_id")
        for name in ("run_id", "recipient_user_id", "completed_by_user_id"):
            batch.drop_constraint("fk_lifecycle_tasks_" + name, type_="foreignkey")
        for name in ("external_reference", "resolution", "snapshot", "action", "completed_by_user_id", "recipient_user_id", "run_id"):
            batch.drop_column(name)
    op.drop_table("onboarding_templates")
    op.drop_table("workflow_runs")
