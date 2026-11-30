from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum as SqlEnum, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class RequestType(StrEnum):
    PROBLEM = "problem"
    CHANGE = "change"


class RequestStatus(StrEnum):
    SUBMITTED = "submitted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class AccountRequest(TimestampMixin, Base):
    __tablename__ = "account_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submitted_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    request_type: Mapped[RequestType] = mapped_column(SqlEnum(RequestType, values_callable=lambda values: [value.value for value in values]))
    description: Mapped[str] = mapped_column(Text)
    processed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    status: Mapped[RequestStatus] = mapped_column(SqlEnum(RequestStatus, values_callable=lambda values: [value.value for value in values]), default=RequestStatus.SUBMITTED, index=True)
    processing_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    submitted_by: Mapped["User"] = relationship("User", foreign_keys=[submitted_by_user_id])
    account: Mapped["Account | None"] = relationship("Account", back_populates="requests")
    processed_by: Mapped["User | None"] = relationship("User", foreign_keys=[processed_by_user_id])
