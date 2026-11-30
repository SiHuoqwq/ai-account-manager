from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum as SqlEnum, ForeignKey, Index, Integer, String, Text, or_, select, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, shanghai_today


class AssignmentStatus(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"
    SUSPENDED = "suspended"


class AccountAssignment(TimestampMixin, Base):
    __tablename__ = "account_assignments"
    __table_args__ = (
        Index(
            "uq_account_assignment_active_pair",
            "account_id",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    relation_type: Mapped[str] = mapped_column(String(40), default="user")
    status: Mapped[AssignmentStatus] = mapped_column(SqlEnum(AssignmentStatus, values_callable=lambda values: [value.value for value in values], native_enum=False), default=AssignmentStatus.ACTIVE, index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    account: Mapped["Account"] = relationship("Account", back_populates="assignments")
    user: Mapped["User"] = relationship("User", back_populates="assignments")

    @property
    def is_active(self) -> bool:
        return self.active_on(shanghai_today())

    def active_on(self, check_date: date) -> bool:
        return (
            self.status == AssignmentStatus.ACTIVE
            and self.start_date <= check_date
            and (self.end_date is None or self.end_date >= check_date)
        )


class DeviceAssignment(TimestampMixin, Base):
    __tablename__ = "device_assignments"
    __table_args__ = (
        Index(
            "uq_device_assignment_active_pair",
            "account_id",
            "device_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    status: Mapped[AssignmentStatus] = mapped_column(SqlEnum(AssignmentStatus, values_callable=lambda values: [value.value for value in values], native_enum=False), default=AssignmentStatus.ACTIVE, index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    account: Mapped["Account"] = relationship("Account", back_populates="device_assignments")
    device: Mapped["Device"] = relationship("Device", back_populates="assignments")

    @property
    def is_active(self) -> bool:
        return self.active_on(shanghai_today())

    def active_on(self, check_date: date) -> bool:
        return (
            self.status == AssignmentStatus.ACTIVE
            and self.start_date <= check_date
            and (self.end_date is None or self.end_date >= check_date)
        )


def active_account_assignments(db, user_id: int, as_of: date | None = None) -> list[AccountAssignment]:
    check_date = as_of or shanghai_today()
    statement = (
        select(AccountAssignment)
        .where(AccountAssignment.user_id == user_id)
        .where(AccountAssignment.status == AssignmentStatus.ACTIVE)
        .where(AccountAssignment.start_date <= check_date)
        .where(or_(AccountAssignment.end_date.is_(None), AccountAssignment.end_date >= check_date))
        .order_by(AccountAssignment.id)
    )
    return list(db.scalars(statement).unique().all())
