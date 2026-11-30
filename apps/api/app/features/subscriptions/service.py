from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import as_shanghai, shanghai_now
from app.features.accounts.schemas import RenewalCreate, SubscriptionCreate, SubscriptionUpdate
from app.features.accounts.service import ConflictError, NotFoundError, ServiceError, ValidationError, _account, _audit, list_accounts, visible_account
from app.models import AccountStatus, Renewal, Subscription, User, UserRole
from app.models.subscription import SubscriptionStatus


def create_subscription(db: Session, payload: SubscriptionCreate, actor: User) -> Subscription:
    account = _account(db, payload.account_id)
    if account.status != AccountStatus.ACTIVE or account.archived_at is not None:
        raise ValidationError("Cannot create a subscription for an inactive or archived account")
    subscription = Subscription(account=account, **payload.model_dump(exclude={"account_id"}))
    db.add(subscription)
    db.flush()
    _audit(db, actor, "create", "subscription", subscription.id, after={"account_id": account.id, **billing_snapshot(subscription)})
    db.commit()
    db.refresh(subscription)
    return subscription


def list_subscriptions(db: Session, user: User, account_id: int | None = None) -> list[Subscription]:
    statement = select(Subscription).where(Subscription.archived_at.is_(None)).order_by(Subscription.id)
    if account_id is not None:
        if user.role != UserRole.ADMIN:
            visible_account(db, account_id, user)
        statement = statement.where(Subscription.account_id == account_id)
    elif user.role != UserRole.ADMIN:
        visible_ids = [account.id for account in list_accounts(db, user)]
        statement = statement.where(Subscription.account_id.in_(visible_ids or {-1}))
    return list(db.scalars(statement).all())


def billing_snapshot(subscription: Subscription) -> dict:
    return {
        "plan_name": subscription.plan_name,
        "start_date": str(subscription.start_date),
        "payment_notes": subscription.payment_notes,
        "status": subscription.status.value,
        "amount": format(subscription.amount, ".2f"),
        "currency": subscription.currency,
        "billing_cycle": subscription.billing_cycle.value,
        "exchange_rate": str(subscription.exchange_rate) if subscription.exchange_rate is not None else None,
        "exchange_rate_date": str(subscription.exchange_rate_date) if subscription.exchange_rate_date else None,
        "next_renewal_date": str(subscription.next_renewal_date),
    }


def update_subscription(db: Session, subscription_id: int, payload: SubscriptionUpdate, actor: User) -> Subscription:
    subscription = db.get(Subscription, subscription_id)
    if subscription is None:
        raise NotFoundError("Subscription not found")
    if subscription.status != SubscriptionStatus.ACTIVE or subscription.archived_at is not None:
        raise ValidationError("Cannot update an inactive or archived subscription")
    values = payload.model_dump(exclude_unset=True)
    start_date = values.get("start_date", subscription.start_date)
    next_renewal_date = values.get("next_renewal_date", subscription.next_renewal_date)
    if next_renewal_date < start_date:
        raise ConflictError("next_renewal_date must be on or after start_date")
    before = billing_snapshot(subscription)
    if values.get("currency", subscription.currency) != subscription.currency:
        values.setdefault("exchange_rate", None)
        values.setdefault("exchange_rate_date", None)
    for key, value in values.items():
        setattr(subscription, key, value)
    _audit(db, actor, "update", "subscription", subscription.id, before=before, after=billing_snapshot(subscription))
    db.commit()
    db.refresh(subscription)
    return subscription


def archive_subscription(db: Session, subscription_id: int, actor: User) -> Subscription:
    subscription = db.get(Subscription, subscription_id)
    if subscription is None:
        raise NotFoundError("Subscription not found")
    subscription.archived_at = shanghai_now()
    subscription.status = SubscriptionStatus.CANCELLED
    _audit(db, actor, "state_change", "subscription", subscription.id, after={"status": subscription.status.value, "archived_at": str(subscription.archived_at)})
    db.commit()
    db.refresh(subscription)
    return subscription


def create_renewal(db: Session, subscription_id: int, payload: RenewalCreate, actor: User) -> Renewal:
    subscription = db.get(Subscription, subscription_id)
    if subscription is None:
        raise NotFoundError("Subscription not found")
    if subscription.status != SubscriptionStatus.ACTIVE or subscription.archived_at is not None:
        raise ValidationError("Cannot renew an inactive or archived subscription")
    paid_at = as_shanghai(payload.renewed_at)
    if payload.next_renewal_date < paid_at.date():
        raise ConflictError("next_renewal_date must be on or after renewed_at")
    before = billing_snapshot(subscription)
    values = payload.model_dump()
    values["renewed_at"] = paid_at
    if payload.currency.upper() == "CNY":
        values["exchange_rate"] = None
        values["exchange_rate_date"] = None
    elif payload.currency.upper() == subscription.currency.upper() and payload.exchange_rate is None and payload.exchange_rate_date is None:
        values["exchange_rate"] = subscription.exchange_rate
        values["exchange_rate_date"] = subscription.exchange_rate_date
    renewal = Renewal(subscription_id=subscription.id, account_id=subscription.account_id, created_by_user_id=actor.id, **values)
    db.add(renewal)
    subscription.next_renewal_date = payload.next_renewal_date
    subscription.amount = payload.amount
    if subscription.currency != payload.currency:
        subscription.exchange_rate = None
        subscription.exchange_rate_date = None
    subscription.currency = payload.currency
    if renewal.exchange_rate is not None and renewal.exchange_rate_date is not None:
        subscription.exchange_rate = renewal.exchange_rate
        subscription.exchange_rate_date = renewal.exchange_rate_date
    db.flush()
    _audit(
        db,
        actor,
        "update",
        "subscription",
        subscription.id,
        before=before,
        after=billing_snapshot(subscription),
    )
    _audit(db, actor, "create", "renewal", renewal.id, after={"subscription_id": subscription.id, "amount": str(renewal.amount), "next_renewal_date": str(renewal.next_renewal_date)})
    db.commit()
    db.refresh(renewal)
    return renewal


def list_renewals(db: Session, user: User, subscription_id: int | None = None) -> list[Renewal]:
    statement = select(Renewal).order_by(Renewal.id)
    if subscription_id is not None:
        subscription = db.get(Subscription, subscription_id)
        if subscription is None:
            raise NotFoundError("Subscription not found")
        if user.role != UserRole.ADMIN:
            visible_account(db, subscription.account_id, user)
        statement = statement.where(Renewal.subscription_id == subscription_id)
    elif user.role != UserRole.ADMIN:
        visible_ids = [account.id for account in list_accounts(db, user)]
        statement = statement.where(Renewal.account_id.in_(visible_ids or {-1}))
    return list(db.scalars(statement).all())
