from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class DeviceType(StrEnum):
    LAPTOP = "laptop"
    DESKTOP = "desktop"
    TABLET = "tablet"
    PHONE = "phone"
    OTHER = "other"


class DeviceStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    RETIRED = "retired"


class Device(TimestampMixin, Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    device_number: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    device_type: Mapped[DeviceType] = mapped_column(SqlEnum(DeviceType, values_callable=lambda values: [value.value for value in values], native_enum=False))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[DeviceStatus] = mapped_column(SqlEnum(DeviceStatus, values_callable=lambda values: [value.value for value in values], native_enum=False), default=DeviceStatus.ACTIVE, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User | None"] = relationship("User", back_populates="devices")
    assignments: Mapped[list["DeviceAssignment"]] = relationship("DeviceAssignment", back_populates="device", cascade="all, delete-orphan")
