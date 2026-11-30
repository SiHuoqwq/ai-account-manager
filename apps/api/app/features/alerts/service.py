from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any
from decimal import Decimal
import unicodedata

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db.base import as_shanghai, shanghai_now, shanghai_today
from app.features.billing.calculation import _active_user_ids, build_cost_report
from app.models import Account, AccountAssignment, AccountStatus, AuditLog, AssignmentStatus, LifecycleTask, Notification, Subscription, User, UserRole
from app.models.subscription import SubscriptionStatus


def _active_assignment(assignment: AccountAssignment, as_of: date) -> bool:
    return assignment.active_on(as_of)


def _recipients(db: Session, account: Account | None = None, user_id: int | None = None) -> list[int]:
    ids = set(db.scalars(select(User.id).where(User.role == UserRole.ADMIN, User.is_active.is_(True))).all())
    if account and account.owner_user_id:
        ids.add(account.owner_user_id)
    if user_id:
        ids.add(user_id)
    return sorted(ids)


def _already_created(db: Session, notification_type: str, target_user_id: int, entity_type: str, entity_id: int, trigger_date: date) -> bool:
    return db.scalar(
        select(Notification.id)
        .where(Notification.notification_type == notification_type)
        .where(Notification.target_user_id == target_user_id)
        .where(Notification.entity_type == entity_type)
        .where(Notification.entity_id == entity_id)
        .where(Notification.trigger_date == trigger_date)
    ) is not None


def _add_notification(db: Session, actor: User | None, items: list[dict[str, Any]], notification_type: str, entity_type: str, entity_id: int, trigger_date: date, recipients: list[int]) -> None:
    for target_user_id in recipients:
        if _already_created(db, notification_type, target_user_id, entity_type, entity_id, trigger_date):
            continue
        notification = Notification(
            notification_type=notification_type,
            target_user_id=target_user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            triggered_at=as_shanghai(datetime.combine(trigger_date, time.min)),
            trigger_date=trigger_date,
        )
        try:
            with db.begin_nested():
                db.add(notification)
                db.flush()
        except IntegrityError:
            if not _already_created(db, notification_type, target_user_id, entity_type, entity_id, trigger_date):
                raise
            continue
        db.add(
            AuditLog(
                actor_user_id=actor.id if actor else None,
                occurred_at=shanghai_now(),
                action="create",
                entity_type="notification",
                entity_id=notification.id,
                after_data={"notification_type": notification_type, "entity_type": entity_type, "entity_id": entity_id, "trigger_date": trigger_date.isoformat()},
            )
        )
        items.append({"id": notification.id, "notification_type": notification_type, "target_user_id": target_user_id, "entity_type": entity_type, "entity_id": entity_id, "trigger_date": trigger_date})


def _subscriptions(db: Session, as_of: date) -> list[Subscription]:
    return list(
        db.scalars(
            select(Subscription)
            .where(Subscription.status == SubscriptionStatus.ACTIVE, Subscription.archived_at.is_(None), Subscription.start_date <= as_of)
            .options(selectinload(Subscription.account).selectinload(Account.assignments), selectinload(Subscription.account).selectinload(Account.device_assignments), selectinload(Subscription.account).selectinload(Account.tool))
            .order_by(Subscription.id)
        ).unique().all()
    )


def renewal_queue(db: Session, as_of: date) -> list[dict[str, Any]]:
    result = []
    for subscription in _subscriptions(db, as_of):
        days = (subscription.next_renewal_date - as_of).days
        if 0 <= days <= 30:
            result.append({"subscription_id": subscription.id, "account_id": subscription.account_id, "next_renewal_date": subscription.next_renewal_date, "days_until_renewal": days})
    return result


def inactive_subscription_ids(db: Session, as_of: date) -> list[int]:
    cutoff = as_of - timedelta(days=60)
    result = []
    end = as_shanghai(datetime.combine(as_of + timedelta(days=1), time.min))
    confirmed = dict(db.execute(select(AuditLog.entity_id, func.max(AuditLog.occurred_at))
        .where(AuditLog.entity_type == "subscription", AuditLog.action == "confirm_use", AuditLog.occurred_at < end)
        .group_by(AuditLog.entity_id)).all())
    onboarding = db.scalars(select(LifecycleTask).where(
        LifecycleTask.action == "confirm", LifecycleTask.completed_at < end,
        LifecycleTask.completed_by_user_id == LifecycleTask.user_id))
    confirmed_accounts = {}
    for task in onboarding:
        key = (task.account_id, task.user_id)
        confirmed_accounts[key] = max(confirmed_accounts.get(key, date.min), as_shanghai(task.completed_at).date())
    for subscription in _subscriptions(db, as_of):
        confirmations = [
            as_shanghai(assignment.last_confirmed_at).date()
            for assignment in subscription.account.device_assignments
            if assignment.active_on(as_of) and assignment.last_confirmed_at is not None
        ]
        users = _active_user_ids(subscription.account, as_of)
        confirmations.extend(confirmed_accounts.get((subscription.account_id, uid), date.min) for uid in users)
        if subscription.id in confirmed:
            confirmations.append(as_shanghai(confirmed[subscription.id]).date())
        last_activity = max([subscription.start_date, *(day for day in confirmations if day <= as_of)])
        if subscription.amount > 0 and users and last_activity < cutoff:
            result.append(subscription.id)
    return result


def idle_subscription_ids(db: Session, as_of: date) -> list[int]:
    return [subscription.id for subscription in _subscriptions(db, as_of)
            if subscription.amount > 0 and not _active_user_ids(subscription.account, as_of)]


def missing_owner_accounts(db: Session) -> list[Account]:
    return list(db.scalars(select(Account).where(Account.status == AccountStatus.ACTIVE, Account.archived_at.is_(None), Account.owner_user_id.is_(None)).order_by(Account.id)).all())


def _plan_key(name: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKC", name).casefold() if ch.isalnum())


def duplicate_candidates(db: Session, as_of: date) -> list[dict[str, Any]]:
    subscriptions = _subscriptions(db, as_of)
    reviewed_pairs = {
        (entry.entity_id, entry.after_data["other_subscription_id"])
        for entry in db.scalars(select(AuditLog).where(
            AuditLog.action == "review_duplicate", AuditLog.entity_type == "subscription"))
        if entry.after_data and as_shanghai(entry.occurred_at).date() <= as_of
    }
    candidates = []
    for index, first in enumerate(subscriptions):
        if first.amount <= 0 or first.next_renewal_date < as_of:
            continue
        for second in subscriptions[index + 1 :]:
            if second.amount <= 0 or second.next_renewal_date < as_of:
                continue
            if (first.id, second.id) in reviewed_pairs:
                continue
            if first.account_id == second.account_id or first.account.tool_id != second.account.tool_id or _plan_key(first.plan_name) != _plan_key(second.plan_name):
                continue
            if first.account.owner_user_id is None or first.account.owner_user_id != second.account.owner_user_id:
                continue
            candidates.append({"subscription_ids": [first.id, second.id], "account_ids": [first.account_id, second.account_id], "tool_id": first.account.tool_id, "plan_name": first.plan_name, "owner_user_id": first.account.owner_user_id})
    return candidates


def offboarding_risks(db: Session, as_of: date) -> list[dict[str, Any]]:
    assignments = list(
        db.scalars(
            select(AccountAssignment)
            .join(Account)
            .join(User, AccountAssignment.user_id == User.id)
            .where(Account.status == AccountStatus.ACTIVE, Account.archived_at.is_(None), AccountAssignment.status == AssignmentStatus.ACTIVE)
            .options(selectinload(AccountAssignment.account), selectinload(AccountAssignment.user))
        ).unique().all()
    )
    risks = [
        {"assignment_id": assignment.id, "account_id": assignment.account_id, "user_id": assignment.user_id}
        for assignment in assignments
        if _active_assignment(assignment, as_of) and (not assignment.user.is_active or (assignment.user.left_on is not None and assignment.user.left_on <= as_of))
    ]
    tasks = db.scalars(select(LifecycleTask).where(
        LifecycleTask.action == "billing_review",
        LifecycleTask.status.in_(["pending", "in_progress"]),
    ).order_by(LifecycleTask.id))
    for task in tasks:
        snapshot = task.snapshot or {}
        if Decimal(snapshot.get("amount") or "0") > 0 and as_shanghai(task.created_at).date() <= as_of:
            risks.append({"task_id": task.id, "account_id": task.account_id, "user_id": task.user_id,
                          "subscription_id": snapshot.get("subscription_id")})
    return risks


def generate_alerts(db: Session, actor: User | None, as_of: date | None = None) -> list[dict[str, Any]]:
    trigger_date = as_of or shanghai_today()
    items: list[dict[str, Any]] = []
    for subscription in _subscriptions(db, trigger_date):
        days = (subscription.next_renewal_date - trigger_date).days
        if 0 <= days <= 30:
            for threshold in (3, 14, 30):
                if days <= threshold:
                    scheduled_date = subscription.next_renewal_date - timedelta(days=threshold)
                    _add_notification(db, actor, items, f"renewal_{threshold}_day", "subscription", subscription.id, scheduled_date, _recipients(db, subscription.account))
                    break
    for subscription_id in idle_subscription_ids(db, trigger_date):
        subscription = db.get(Subscription, subscription_id)
        _add_notification(db, actor, items, "idle_subscription", "subscription", subscription_id, trigger_date, _recipients(db, subscription.account))
    for subscription_id in inactive_subscription_ids(db, trigger_date):
        subscription = db.get(Subscription, subscription_id)
        if subscription:
            _add_notification(db, actor, items, "inactive_subscription", "subscription", subscription.id, trigger_date, _recipients(db, subscription.account))
    for account in missing_owner_accounts(db):
        _add_notification(db, actor, items, "missing_owner", "account", account.id, trigger_date, _recipients(db))
    for candidate in duplicate_candidates(db, trigger_date):
        for subscription_id in candidate["subscription_ids"]:
            subscription = db.get(Subscription, subscription_id)
            _add_notification(db, actor, items, "duplicate_purchase_candidate", "subscription", subscription_id, trigger_date, _recipients(db, subscription.account if subscription else None))
    for risk in offboarding_risks(db, trigger_date):
        account = db.get(Account, risk["account_id"])
        if "task_id" in risk:
            _add_notification(db, actor, items, "offboarding_billing_review", "lifecycle_task", risk["task_id"],
                              trigger_date, _recipients(db, account))
            continue
        _add_notification(db, actor, items, "employee_offboarding_risk", "account_assignment", risk["assignment_id"], trigger_date, _recipients(db, account, risk["user_id"]))
    db.commit()
    return items


def dashboard_data(db: Session, as_of: date | None = None) -> dict[str, Any]:
    check_date = as_of or shanghai_today()
    accounts = list(db.scalars(select(Account).where(Account.status == AccountStatus.ACTIVE, Account.archived_at.is_(None)).order_by(Account.id)).all())
    report = build_cost_report(db, check_date)
    inactive = inactive_subscription_ids(db, check_date)
    missing = missing_owner_accounts(db)
    duplicates = duplicate_candidates(db, check_date)
    risks = offboarding_risks(db, check_date)
    return {
        "as_of": check_date,
        "reporting_currency": "CNY",
        "account_count": len(accounts),
        "monthly_cny_cost": report["total_monthly_cny_cost"],
        "allocated_employee_cost_cny": report["allocated_employee_cost_cny"],
        "unallocated_cost_cny": report["unallocated_cost_cny"],
        "missing_exchange_rate_count": report["missing_exchange_rate_count"],
        "registered_monthly_payments_cny": report["registered_monthly_payments_cny"],
        "missing_payment_exchange_rate_count": report["missing_payment_exchange_rate_count"],
        "by_person": report["by_person"],
        "by_tool": report["by_tool"],
        "idle_subscriptions": [{"subscription_id": item} for item in idle_subscription_ids(db, check_date)],
        "renewal_queue": renewal_queue(db, check_date),
        "inactive_subscriptions": [{"subscription_id": subscription_id} for subscription_id in inactive],
        "missing_owners": [{"account_id": account.id, "registered_name": account.name} for account in missing],
        "duplicate_candidates": duplicates,
        "offboarding_risks": risks,
    }


def list_notifications(db: Session, user: User) -> list[Notification]:
    statement = select(Notification).order_by(Notification.id)
    if user.role != UserRole.ADMIN:
        today = shanghai_today()
        visible_accounts = select(Account.id).join(AccountAssignment).where(
            Account.status == AccountStatus.ACTIVE, Account.archived_at.is_(None),
            AccountAssignment.user_id == user.id, AccountAssignment.status == AssignmentStatus.ACTIVE,
            AccountAssignment.start_date <= today,
            or_(AccountAssignment.end_date.is_(None), AccountAssignment.end_date >= today))
        visible_subscriptions = select(Subscription.id).where(Subscription.account_id.in_(visible_accounts))
        statement = statement.where(Notification.target_user_id == user.id, or_(
            and_(Notification.entity_type == "account", Notification.entity_id.in_(visible_accounts)),
            and_(Notification.entity_type == "subscription", Notification.entity_id.in_(visible_subscriptions)),
        ))
    return list(db.scalars(statement).all())
