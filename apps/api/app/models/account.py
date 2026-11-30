from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class AccountStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tool_id: Mapped[int] = mapped_column(ForeignKey("tools.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    identifier: Mapped[str] = mapped_column(String(320), index=True)
    status: Mapped[AccountStatus] = mapped_column(
        SqlEnum(AccountStatus, values_callable=lambda values: [value.value for value in values], native_enum=False),
        default=AccountStatus.ACTIVE,
        index=True,
    )
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    opened_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tool: Mapped["Tool"] = relationship("Tool", back_populates="accounts")
    owner: Mapped["User | None"] = relationship("User", foreign_keys=[owner_user_id], back_populates="owned_accounts")
    opened_by: Mapped["User | None"] = relationship("User", foreign_keys=[opened_by_user_id], back_populates="opened_accounts")
    assignments: Mapped[list["AccountAssignment"]] = relationship("AccountAssignment", back_populates="account", cascade="all, delete-orphan")
    device_assignments: Mapped[list["DeviceAssignment"]] = relationship("DeviceAssignment", back_populates="account", cascade="all, delete-orphan")
    subscriptions: Mapped[list["Subscription"]] = relationship("Subscription", back_populates="account", cascade="all, delete-orphan")
    renewals: Mapped[list["Renewal"]] = relationship("Renewal", back_populates="account", cascade="all, delete-orphan")
    lifecycle_tasks: Mapped[list["LifecycleTask"]] = relationship("LifecycleTask", back_populates="account")
    requests: Mapped[list["AccountRequest"]] = relationship("AccountRequest", back_populates="account")

    @property
    def active_devices(self) -> list["Device"]:
        return [assignment.device for assignment in self.device_assignments if assignment.is_active]

    @classmethod
    def visible_to_user(cls, db, user_id: int, as_of=None) -> list["Account"]:
        from app.models.assignment import active_account_assignments

        return [assignment.account for assignment in active_account_assignments(db, user_id, as_of)]
