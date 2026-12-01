from datetime import timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.db.base import as_shanghai, shanghai_today
from app.features.accounts.schemas import PersonResponse
from app.features.billing.calculation import build_cost_report
from app.models import User


def person_overview(db: Session, person: User, admin: bool) -> dict:
    today = shanghai_today()
    accounts = []
    history = []
    devices = {}
    renewals_due = 0

    def include_device(device):
        devices[device.id] = {
            "id": device.id, "name": device.name, "number": device.device_number,
            "kind": device.device_type, "status": device.status,
        }

    for device in person.devices:
        if device.status == "active" and not device.archived_at:
            include_device(device)

    for binding in sorted(person.assignments, key=lambda row: row.id, reverse=True):
        account = binding.account
        if binding.start_date > today:
            continue
        if not binding.active_on(today) or account.status != "active":
            history.append({"label": account.identifier if admin else account.tool.name,
                            "start": binding.start_date, "end": binding.end_date,
                            "status": binding.status if account.status == "active" else account.status})
            continue
        device_ids = []
        for link in account.device_assignments:
            device = link.device
            if device.user_id not in (person.id, None) or device.archived_at or device.status != "active":
                continue
            if link.active_on(today):
                include_device(device)
                device_ids.append(device.id)
            elif link.start_date <= today and (admin or device.user_id == person.id):
                history.append({"label": f"{account.tool.name} · {device.name}",
                                "start": link.start_date, "end": link.end_date, "status": link.status})
        plans = []
        for sub in account.subscriptions:
            if sub.status != "active" or sub.archived_at or sub.start_date > today:
                continue
            due = today <= sub.next_renewal_date <= today + timedelta(days=30)
            renewals_due += int(due)
            plans.append({"name": sub.plan_name, "amount": str(sub.amount), "currency": sub.currency,
                          "cycle": sub.billing_cycle, "start": sub.start_date, "renew": sub.next_renewal_date,
                          "due": due})
        accounts.append({"id": account.id, "tool": account.tool.name, "identifier": account.identifier,
                         "registered_name": account.name, "shared": account.is_shared,
                         "recorded": as_shanghai(account.created_at).date(), "devices": device_ids, "plans": plans})
    ids = {a["id"] for a in accounts}
    report = build_cost_report(db, today)
    monthly = sum((Decimal(part["allocated_cost_cny"]) for item in report["items"] if item["account_id"] in ids
                   for part in item["employee_allocations"] if part["user_id"] == person.id), Decimal("0.00"))
    missing = sum(item["monthly_cny_cost"] is None for item in report["items"] if item["account_id"] in ids)
    return {"person": PersonResponse.model_validate(person), "accounts": accounts,
            "devices": list(devices.values()), "history": history, "monthly": str(monthly),
            "missing_rates": missing, "renewals_due": renewals_due}
