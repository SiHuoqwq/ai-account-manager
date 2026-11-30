from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import DateTime, select
from sqlalchemy.exc import IntegrityError

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.account import Account, AccountStatus
from app.models.assignment import (
    AccountAssignment,
    AssignmentStatus,
    DeviceAssignment,
    active_account_assignments,
)
from app.models.device import Device, DeviceStatus, DeviceType
from app.models.renewal import Renewal
from app.models.subscription import BillingCycle, Subscription, SubscriptionStatus
from app.models.tool import Tool
from app.models.user import User, UserRole


def test_active_assignments_expose_shared_accounts_and_devices() -> None:
    with SessionLocal() as db:
        tool = Tool(name="ChatGPT", vendor="OpenAI", is_active=True)
        first_employee = User(email="first@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        second_employee = User(email="second@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        account = Account(
            name="Shared account",
            identifier="shared@example.com",
            tool=tool,
            status=AccountStatus.ACTIVE,
            owner=first_employee,
        )
        first_device = Device(name="First laptop", device_number="L-001", device_type=DeviceType.LAPTOP, user=first_employee, status=DeviceStatus.ACTIVE)
        second_device = Device(name="Second laptop", device_number="L-002", device_type=DeviceType.LAPTOP, user=second_employee, status=DeviceStatus.ACTIVE)
        account.assignments = [
            AccountAssignment(user=first_employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1)),
            AccountAssignment(user=second_employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 2)),
        ]
        account.device_assignments = [
            DeviceAssignment(device=first_device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1)),
            DeviceAssignment(device=second_device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 2)),
        ]
        db.add_all([tool, first_employee, second_employee, account, first_device, second_device])
        db.commit()

        first_accounts = Account.visible_to_user(db, first_employee.id)
        second_accounts = Account.visible_to_user(db, second_employee.id)
        assert first_accounts == [account]
        assert second_accounts == [account]
        assert {device.device_number for device in account.active_devices} == {"L-001", "L-002"}


def test_one_employee_can_view_multiple_accounts() -> None:
    with SessionLocal() as db:
        employee = User(email="employee@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        first_tool = Tool(name="ChatGPT", vendor="OpenAI", is_active=True)
        second_tool = Tool(name="Claude", vendor="Anthropic", is_active=True)
        first_account = Account(name="First account", identifier="first@example.com", tool=first_tool, status=AccountStatus.ACTIVE)
        second_account = Account(name="Second account", identifier="second@example.com", tool=second_tool, status=AccountStatus.ACTIVE)
        first_account.assignments = [AccountAssignment(user=employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1))]
        second_account.assignments = [AccountAssignment(user=employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 2))]
        db.add_all([employee, first_tool, second_tool, first_account, second_account])
        db.commit()

        assert {account.identifier for account in Account.visible_to_user(db, employee.id)} == {
            "first@example.com",
            "second@example.com",
        }


def test_ended_assignments_are_excluded_from_employee_visibility() -> None:
    with SessionLocal() as db:
        employee = User(email="employee@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        tool = Tool(name="Claude", vendor="Anthropic", is_active=True)
        account = Account(name="Ended account", identifier="ended@example.com", tool=tool, status=AccountStatus.ACTIVE)
        assignment = AccountAssignment(
            user=employee,
            account=account,
            status=AssignmentStatus.ENDED,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
        )
        db.add_all([employee, tool, account, assignment])
        db.commit()

        assert active_account_assignments(db, employee.id) == []
        assert Account.visible_to_user(db, employee.id) == []


def test_future_account_assignments_are_excluded_from_employee_visibility() -> None:
    with SessionLocal() as db:
        employee = User(email="employee@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        tool = Tool(name="Claude", vendor="Anthropic", is_active=True)
        account = Account(name="Future account", identifier="future@example.com", tool=tool, status=AccountStatus.ACTIVE)
        assignment = AccountAssignment(
            user=employee,
            account=account,
            status=AssignmentStatus.ACTIVE,
            start_date=date(2027, 1, 1),
        )
        db.add_all([employee, tool, account, assignment])
        db.commit()

        assert Account.visible_to_user(db, employee.id) == []


def test_device_assignments_respect_start_and_end_dates() -> None:
    with SessionLocal() as db:
        account = Account(
            name="Device account",
            identifier="device@example.com",
            tool=Tool(name="Codex", vendor="OpenAI", is_active=True),
            status=AccountStatus.ACTIVE,
        )
        employee = User(email="employee@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        current_device = Device(name="Current", device_number="L-001", device_type=DeviceType.LAPTOP, user=employee, status=DeviceStatus.ACTIVE)
        future_device = Device(name="Future", device_number="L-002", device_type=DeviceType.LAPTOP, user=employee, status=DeviceStatus.ACTIVE)
        ended_device = Device(name="Ended", device_number="L-003", device_type=DeviceType.LAPTOP, user=employee, status=DeviceStatus.ACTIVE)
        account.device_assignments = [
            DeviceAssignment(device=current_device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1)),
            DeviceAssignment(device=future_device, status=AssignmentStatus.ACTIVE, start_date=date(2027, 1, 1)),
            DeviceAssignment(device=ended_device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1), end_date=date(2025, 12, 31)),
        ]
        db.add_all([account, employee, current_device, future_device, ended_device])
        db.commit()

        assert {device.device_number for device in account.active_devices} == {"L-001"}


def test_active_assignment_duplicates_are_rejected_but_ended_history_is_allowed() -> None:
    with SessionLocal() as db:
        employee = User(email="employee@example.com", password_hash="hash", role=UserRole.EMPLOYEE)
        tool = Tool(name="ChatGPT", vendor="OpenAI", is_active=True)
        account = Account(name="Assigned account", identifier="assigned@example.com", tool=tool, status=AccountStatus.ACTIVE)
        db.add_all([employee, tool, account])
        db.commit()

        db.add(AccountAssignment(account=account, user=employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1)))
        db.commit()
        db.add(AccountAssignment(account=account, user=employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 2, 1)))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        historical = db.scalar(select(AccountAssignment).where(AccountAssignment.status == AssignmentStatus.ACTIVE))
        assert historical is not None
        historical.status = AssignmentStatus.ENDED
        historical.end_date = date(2026, 1, 31)
        db.commit()
        db.add(AccountAssignment(account=account, user=employee, status=AssignmentStatus.ACTIVE, start_date=date(2026, 2, 1)))
        db.commit()
        assert len(db.scalars(select(AccountAssignment)).all()) == 2


def test_active_device_assignment_duplicates_are_rejected_but_ended_history_is_allowed() -> None:
    with SessionLocal() as db:
        account = Account(
            name="Device account",
            identifier="device@example.com",
            tool=Tool(name="ChatGPT", vendor="OpenAI", is_active=True),
            status=AccountStatus.ACTIVE,
        )
        device = Device(name="Laptop", device_number="L-001", device_type=DeviceType.LAPTOP, status=DeviceStatus.ACTIVE)
        db.add_all([account, device])
        db.commit()

        db.add(DeviceAssignment(account=account, device=device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 1, 1)))
        db.commit()
        db.add(DeviceAssignment(account=account, device=device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 2, 1)))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        historical = db.scalar(select(DeviceAssignment).where(DeviceAssignment.status == AssignmentStatus.ACTIVE))
        assert historical is not None
        historical.status = AssignmentStatus.ENDED
        historical.end_date = date(2026, 1, 31)
        db.commit()
        db.add(DeviceAssignment(account=account, device=device, status=AssignmentStatus.ACTIVE, start_date=date(2026, 2, 1)))
        db.commit()
        assert len(db.scalars(select(DeviceAssignment)).all()) == 2


def test_timestamp_columns_are_timezone_aware() -> None:
    assert Account.__table__.c.created_at.type.timezone is True
    assert Account.__table__.c.updated_at.type.timezone is True
    with SessionLocal() as db:
        account = Account(
            name="Timestamped account",
            identifier="timestamped@example.com",
            tool=Tool(name="ChatGPT", vendor="OpenAI", is_active=True),
            status=AccountStatus.ACTIVE,
        )
        db.add(account)
        db.commit()
        assert account.created_at.tzinfo is not None
        assert account.updated_at.tzinfo is not None


def test_renewal_preserves_historical_dates_and_amounts() -> None:
    with SessionLocal() as db:
        tool = Tool(name="Codex", vendor="OpenAI", is_active=True)
        account = Account(name="Codex account", identifier="codex@example.com", tool=tool, status=AccountStatus.ACTIVE)
        subscription = Subscription(
            account=account,
            plan_name="Annual",
            billing_cycle=BillingCycle.ANNUAL,
            amount=120,
            currency="USD",
            status=SubscriptionStatus.ACTIVE,
            start_date=date(2026, 1, 1),
            next_renewal_date=date(2027, 1, 1),
        )
        renewal = Renewal(
            subscription=subscription,
            account=account,
            renewed_at=datetime(2026, 1, 1, 9, 30),
            amount=120,
            currency="USD",
            next_renewal_date=date(2027, 1, 1),
        )
        db.add_all([tool, account, subscription, renewal])
        db.commit()

        saved = db.scalar(select(Renewal).where(Renewal.id == renewal.id))
        assert saved is not None
        assert saved.amount == 120
        assert saved.currency == "USD"
        assert saved.next_renewal_date == date(2027, 1, 1)
