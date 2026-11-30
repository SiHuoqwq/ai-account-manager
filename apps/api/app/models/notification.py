from datetime import datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, UniqueConstraint
from datetime import date
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class NotificationStatus(StrEnum):
    UNREAD = "unread"
    READ = "read"
    HANDLED = "handled"


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("notification_type", "target_user_id", "entity_type", "entity_id", "trigger_date", name="uq_notification_trigger"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    notification_type: Mapped[str] = mapped_column(String(80), index=True)
    target_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    trigger_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[NotificationStatus] = mapped_column(SqlEnum(NotificationStatus, values_callable=lambda values: [value.value for value in values]), default=NotificationStatus.UNREAD, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    target_user: Mapped["User"] = relationship("User")
