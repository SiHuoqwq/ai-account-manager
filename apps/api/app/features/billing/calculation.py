from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.base import as_shanghai, shanghai_today
from app.models import Account, AccountAssignment, Renewal, Subscription
from app.models.subscription import BillingCycle, SubscriptionStatus


_CENT = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(_CENT, rounding=ROUND_HALF_UP)


def calculate_monthly_cost(amount: Decimal, billing_cycle: BillingCycle | str) -> Decimal:
    cycle = billing_cycle.value if isinstance(billing_cycle, BillingCycle) else billing_cycle
    divisors = {"monthly": Decimal("1"), "quarterly": Decimal("3"), "annual": Decimal("12")}
    if cycle not in divisors:
        raise ValueError(f"Unsupported billing cycle: {cycle}")
    return _money(Decimal(amount) / divisors[cycle])


def convert_to_cny(amount: Decimal, currency: str = "CNY", exchange_rate: Decimal | None = None) -> Decimal:
    normalized_currency = currency.upper()
    if normalized_currency == "CNY":
        return _money(Decimal(amount))
    if exchange_rate is None or exchange_rate <= 0:
        raise ValueError(f"An exchange rate is required for {normalized_currency}")
    return _money(Decimal(amount) * Decimal(exchange_rate))


def _active_user_ids(account: Account, as_of: date) -> list[int]:
    return sorted({
        assignment.user_id
        for assignment in account.assignments
        if assignment.active_on(as_of) and assignment.user.is_active
        and (assignment.user.left_on is None or assignment.user.left_on > as_of)
    })


def _allocate(amount: Decimal | None, user_ids: list[int], users: dict) -> list[dict]:
    if amount is None or not user_ids:
        return []
    cents, remainder = divmod(int(amount * 100), len(user_ids))
    return [
        {"user_id": uid, "user_name": users[uid].name or users[uid].email,
         "allocated_cost_cny": f"{Decimal(cents + (index < remainder)) / 100:.2f}"}
        for index, uid in enumerate(user_ids)
    ]


def _payment_users(account: Account, paid_on: date) -> dict:
    users = {}
    for assignment in account.assignments:
        if assignment.start_date > paid_on or (assignment.end_date and assignment.end_date < paid_on):
            continue
        if assignment.status != "active" and not (assignment.status == "ended" and assignment.end_date):
            continue
        user = assignment.user
        if (user.left_on and user.left_on <= paid_on) or (not user.is_active and not user.left_on):
            continue
        users[user.id] = user
    return users


def build_cost_report(db: Session, as_of: date | None = None) -> dict[str, Any]:
    check_date = as_of or shanghai_today()
    subscriptions = list(
        db.scalars(
            select(Subscription)
            .where(Subscription.status == SubscriptionStatus.ACTIVE)
            .where(Subscription.archived_at.is_(None), Subscription.start_date <= check_date)
            .options(selectinload(Subscription.account).selectinload(Account.assignments).selectinload(AccountAssignment.user), selectinload(Subscription.account).selectinload(Account.tool))
            .order_by(Subscription.id)
        ).unique().all()
    )
    items: list[dict[str, Any]] = []
    total = Decimal("0.00")
    allocated_sum = unallocated_sum = Decimal("0.00")
    missing_rate_count = 0
    by_person: dict[int, dict] = {}
    by_tool: dict[int, dict] = {}
    for subscription in subscriptions:
        monthly_original = calculate_monthly_cost(subscription.amount, subscription.billing_cycle)
        rate_missing = subscription.currency.upper() != "CNY" and (subscription.exchange_rate is None or subscription.exchange_rate_date is None)
        rate = Decimal(1) if subscription.currency.upper() == "CNY" else subscription.exchange_rate
        monthly_cny = None if rate_missing else calculate_monthly_cost(subscription.amount * rate, subscription.billing_cycle)
        if monthly_cny is None:
            missing_rate_count += 1
        else:
            total += monthly_cny
        user_ids = _active_user_ids(subscription.account, check_date)
        users = {a.user_id: a.user for a in subscription.account.assignments}
        employee_allocations = _allocate(monthly_cny, user_ids, users)
        allocated_total = monthly_cny if user_ids else Decimal("0.00")
        unallocated = monthly_cny if not user_ids else Decimal("0.00")
        if monthly_cny is not None:
            allocated_sum += allocated_total
            unallocated_sum += unallocated
        tool = subscription.account.tool
        tool_total = by_tool.setdefault(tool.id, {"tool_id": tool.id, "tool_name": tool.name, "monthly_cny_cost": Decimal(0), "missing_exchange_rate_count": 0})
        if monthly_cny is None:
            tool_total["missing_exchange_rate_count"] += 1
        else:
            tool_total["monthly_cny_cost"] += monthly_cny
        for user_id in user_ids:
            person = by_person.setdefault(user_id, {"user_id": user_id, "user_name": users[user_id].name or users[user_id].email, "allocated_cost_cny": Decimal(0), "missing_exchange_rate_count": 0})
            if monthly_cny is None:
                person["missing_exchange_rate_count"] += 1
        for allocation in employee_allocations:
            by_person[allocation["user_id"]]["allocated_cost_cny"] += Decimal(allocation["allocated_cost_cny"])
        items.append(
            {
                "subscription_id": subscription.id,
                "tool_name": tool.name,
                "account_identifier": subscription.account.identifier,
                "participant_ids": user_ids,
                "account_id": subscription.account_id,
                "plan_name": subscription.plan_name,
                "billing_cycle": subscription.billing_cycle.value,
                "original_amount": f"{Decimal(subscription.amount):.2f}",
                "original_currency": subscription.currency,
                "monthly_original_cost": f"{monthly_original:.2f}",
                "exchange_rate": f"{Decimal(subscription.exchange_rate):.8f}" if subscription.exchange_rate is not None else None,
                "exchange_rate_date": subscription.exchange_rate_date,
                "monthly_cny_cost": f"{monthly_cny:.2f}" if monthly_cny is not None else None,
                "company_total_cny": f"{monthly_cny:.2f}" if monthly_cny is not None else None,
                "employee_allocations": employee_allocations,
                "allocated_employee_cost_cny": f"{allocated_total:.2f}" if monthly_cny is not None else None,
                "unallocated_cost_cny": f"{unallocated:.2f}" if monthly_cny is not None else None,
            }
        )
    payments = []
    payment_total = Decimal(0)
    missing_payment_rates = 0
    for renewal in db.scalars(select(Renewal).order_by(Renewal.renewed_at, Renewal.id)):
        paid_on = as_shanghai(renewal.renewed_at).date()
        if (paid_on.year, paid_on.month) != (check_date.year, check_date.month) or paid_on > check_date:
            continue
        known = renewal.currency.upper() == "CNY" or (renewal.exchange_rate is not None and renewal.exchange_rate_date is not None)
        amount_cny = convert_to_cny(renewal.amount, renewal.currency, renewal.exchange_rate) if known else None
        if amount_cny is None:
            missing_payment_rates += 1
        else:
            payment_total += amount_cny
        users = _payment_users(renewal.account, paid_on)
        payments.append({
            "renewal_id": renewal.id, "subscription_id": renewal.subscription_id, "paid_on": paid_on,
            "original_amount": f"{renewal.amount:.2f}", "original_currency": renewal.currency,
            "amount_cny": f"{amount_cny:.2f}" if amount_cny is not None else None,
            "exchange_rate": f"{renewal.exchange_rate:.8f}" if renewal.exchange_rate is not None else None,
            "exchange_rate_date": renewal.exchange_rate_date,
            "employee_allocations": _allocate(amount_cny, sorted(users), users),
            "unallocated_cost_cny": None if amount_cny is None else ("0.00" if users else f"{amount_cny:.2f}"),
        })
    for row in by_tool.values():
        row["monthly_cny_cost"] = f'{row["monthly_cny_cost"]:.2f}'
    for row in by_person.values():
        row["allocated_cost_cny"] = f'{row["allocated_cost_cny"]:.2f}'
    return {
        "as_of": check_date,
        "reporting_currency": "CNY",
        "total_monthly_cny_cost": f"{_money(total):.2f}",
        "allocated_employee_cost_cny": f"{allocated_sum:.2f}",
        "unallocated_cost_cny": f"{unallocated_sum:.2f}",
        "missing_exchange_rate_count": missing_rate_count,
        "registered_monthly_payments_cny": f"{payment_total:.2f}",
        "missing_payment_exchange_rate_count": missing_payment_rates,
        "registered_payments": payments,
        "by_person": list(by_person.values()),
        "by_tool": list(by_tool.values()),
        "items": items,
    }
