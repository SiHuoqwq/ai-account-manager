from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


_DISPLAY_TIMEZONE = ZoneInfo("Asia/Shanghai")


def shanghai_now() -> datetime:
    return datetime.now(_DISPLAY_TIMEZONE)


def shanghai_today():
    return shanghai_now().date()


def as_shanghai(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=_DISPLAY_TIMEZONE)
    return value.astimezone(_DISPLAY_TIMEZONE)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=shanghai_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=shanghai_now, onupdate=shanghai_now, nullable=False)
