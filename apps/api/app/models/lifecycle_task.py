from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum as SqlEnum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class LifecycleTaskType(StrEnum):
    ONBOARDING = "onboarding"
    OFFBOARDING = "offboarding"
    RENEWAL = "renewal"
    HANDOVER = "handover"
    DEACTIVATION = "deactivation"
    PASSWORD_CHANGE = "password_change"


class LifecycleTaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class LifecycleTask(TimestampMixin, Base):
    __tablename__ = "lifecycle_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_type: Mapped[LifecycleTaskType] = mapped_column(SqlEnum(LifecycleTaskType, values_callable=lambda values: [value.value for value in values]))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    assignee_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[LifecycleTaskStatus] = mapped_column(SqlEnum(LifecycleTaskStatus, values_callable=lambda values: [value.value for value in values]), default=LifecycleTaskStatus.PENDING, index=True)
    priority: Mapped[TaskPriority] = mapped_column(SqlEnum(TaskPriority, values_callable=lambda values: [value.value for value in values]), default=TaskPriority.MEDIUM)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    run_id: Mapped[int | None] = mapped_column(ForeignKey("workflow_runs.id"), index=True)
    action: Mapped[str | None] = mapped_column(String(40))
    snapshot: Mapped[dict | None] = mapped_column(JSON)
    resolution: Mapped[str | None] = mapped_column(String(40))
    recipient_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    completed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    external_reference: Mapped[str | None] = mapped_column(String(240))

    user: Mapped["User | None"] = relationship("User", foreign_keys=[user_id])
    account: Mapped["Account | None"] = relationship("Account", back_populates="lifecycle_tasks")
    assignee: Mapped["User | None"] = relationship("User", foreign_keys=[assignee_user_id])


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OnboardingTemplate(Base):
    __tablename__ = "onboarding_templates"

    job_title: Mapped[str] = mapped_column(String(120), primary_key=True)
    tool_ids: Mapped[list[int]] = mapped_column(JSON)
