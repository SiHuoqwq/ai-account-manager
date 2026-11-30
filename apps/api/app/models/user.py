from enum import StrEnum

from datetime import date

from sqlalchemy import Boolean, Date, Enum as SqlEnum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class UserRole(StrEnum):
    ADMIN = "admin"
    EMPLOYEE = "employee"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    role: Mapped[UserRole] = mapped_column(
        SqlEnum(UserRole, values_callable=lambda roles: [role.value for role in roles], native_enum=False),
        default=UserRole.EMPLOYEE,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    joined_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    left_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    owned_accounts: Mapped[list["Account"]] = relationship(
        "Account", foreign_keys="Account.owner_user_id", back_populates="owner"
    )
    opened_accounts: Mapped[list["Account"]] = relationship(
        "Account", foreign_keys="Account.opened_by_user_id", back_populates="opened_by"
    )
    assignments: Mapped[list["AccountAssignment"]] = relationship("AccountAssignment", back_populates="user")
    devices: Mapped[list["Device"]] = relationship("Device", back_populates="user")
    sessions: Mapped[list["Session"]] = relationship("Session", back_populates="user", cascade="all, delete-orphan")
