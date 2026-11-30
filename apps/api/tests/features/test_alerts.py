from datetime import date, datetime

from fastapi.testclient import TestClient

from app.auth.service import add_user
from app.db.session import SessionLocal
from app.main import app
from app.models import AccountAssignment, DeviceAssignment, Subscription, User


def setup_function() -> None:
    add_user("admin@example.com", "admin-password", "admin")
    add_user("employee@example.com", "employee-password", "employee")
    add_user("second@example.com", "second-password", "employee")


def logged_in() -> TestClient:
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-password"}).status_code == 200
    return client


def test_alert_generation_covers_renewal_inactivity_missing_owner_duplicate_and_offboarding() -> None:
    client = logged_in()
    tool = client.post("/api/tools", json={"name": "Alert tool", "vendor": "Vendor"}).json()
    first = client.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "First", "identifier": "first@example.com", "owner_user_id": 2}).json()
    second = client.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Second", "identifier": "second@example.com", "owner_user_id": 2}).json()
    missing_owner = client.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Unowned", "identifier": "unowned@example.com"}).json()
    for account in (first, second):
        assert client.post("/api/assignments", json={"account_id": account["id"], "user_id": 2, "start_date": "2026-01-01"}).status_code == 201
    assert client.post("/api/assignments", json={"account_id": second["id"], "user_id": 3, "start_date": "2026-01-01"}).status_code == 201
    first_subscription = client.post("/api/subscriptions", json={"account_id": first["id"], "plan_name": "Team", "billing_cycle": "monthly", "amount": "100", "start_date": "2026-01-01", "next_renewal_date": "2026-12-30"}).json()
    second_subscription = client.post("/api/subscriptions", json={"account_id": second["id"], "plan_name": "Team", "billing_cycle": "monthly", "amount": "100", "start_date": "2026-01-01", "next_renewal_date": "2027-01-30"}).json()
    assert client.post("/api/subscriptions", json={"account_id": missing_owner["id"], "plan_name": "Unused", "billing_cycle": "monthly", "amount": "50", "start_date": "2026-01-01", "next_renewal_date": "2027-01-30"}).status_code == 201

    with SessionLocal() as db:
        employee = db.get(User, 2)
        assert employee is not None
        employee.is_active = False
        employee.left_on = date(2026, 11, 1)
        assignment = db.query(AccountAssignment).filter(AccountAssignment.account_id == first["id"]).one()
        assignment.status = "active"
        subscription = db.get(Subscription, second_subscription["id"])
        assert subscription is not None
        subscription.created_at = datetime(2026, 8, 1, 0, 0)
        db.commit()

    generated = client.post("/api/alerts/generate?as_of=2026-11-30")
    assert generated.status_code == 200
    types = {item["notification_type"] for item in generated.json()["notifications"]}
    assert "renewal_30_day" in types
    assert "inactive_subscription" in types
    assert "idle_subscription" in types
    assert "missing_owner" in types
    assert "duplicate_purchase_candidate" in types
    assert "employee_offboarding_risk" in types
    dashboard = client.get("/api/dashboard?as_of=2026-11-30").json()
    idle = {row["subscription_id"] for row in dashboard["idle_subscriptions"]}
    unverified = {row["subscription_id"] for row in dashboard["inactive_subscriptions"]}
    assert first_subscription["id"] in idle
    assert second_subscription["id"] in unverified
    assert idle.isdisjoint(unverified)

    repeated = client.post("/api/alerts/generate?as_of=2026-11-30")
    assert repeated.status_code == 200
    assert repeated.json()["notifications"] == []

    for day, kind in (("2026-12-17", "renewal_14_day"), ("2026-12-28", "renewal_3_day")):
        response = client.post(f"/api/alerts/generate?as_of={day}")
        assert response.status_code == 200
        assert any(item["notification_type"] == kind for item in response.json()["notifications"])
        assert client.post(f"/api/alerts/generate?as_of={day}").json()["notifications"] == []
