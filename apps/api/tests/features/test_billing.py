from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from app.features.billing.calculation import calculate_monthly_cost, convert_to_cny
from app.auth.service import add_user
from app.db.session import SessionLocal
from app.models import AccountAssignment
from app.main import app


def setup_function() -> None:
    add_user("admin@example.com", "admin-password", "admin")
    add_user("employee@example.com", "employee-password", "employee")


def logged_in() -> TestClient:
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-password"}).status_code == 200
    return client


def test_calculate_monthly_cost_normalizes_supported_cycles() -> None:
    assert calculate_monthly_cost(Decimal("120"), "monthly") == Decimal("120.00")
    assert calculate_monthly_cost(Decimal("120"), "quarterly") == Decimal("40.00")
    assert calculate_monthly_cost(Decimal("120"), "annual") == Decimal("10.00")


def test_convert_to_cny_uses_cny_default_and_stored_rate() -> None:
    assert convert_to_cny(Decimal("10"), "CNY", None) == Decimal("10.00")
    assert convert_to_cny(Decimal("10"), "USD", Decimal("7.20")) == Decimal("72.00")
    assert convert_to_cny(Decimal("10"), "EUR", Decimal("7.80")) == Decimal("78.00")


def test_cost_report_preserves_original_amount_and_exposes_allocation_semantics() -> None:
    client = logged_in()
    tool = client.post("/api/tools", json={"name": "Billing tool", "vendor": "Vendor"}).json()
    account = client.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "Shared billing", "identifier": "billing@example.com", "shared": True, "owner_user_id": 2},
    ).json()
    assert client.post("/api/assignments", json={"account_id": account["id"], "user_id": 2, "start_date": "2026-01-01"}).status_code == 201
    assert client.post("/api/assignments", json={"account_id": account["id"], "user_id": 1, "start_date": "2026-01-01"}).status_code == 201
    subscription = client.post(
        "/api/subscriptions",
        json={
            "account_id": account["id"],
            "plan_name": "Team",
            "billing_cycle": "annual",
            "amount": "1200",
            "currency": "USD",
            "exchange_rate": "7.2",
            "exchange_rate_date": "2026-11-01",
            "start_date": "2026-01-01",
            "next_renewal_date": "2027-01-01",
        },
    )
    assert subscription.status_code == 201

    report = client.get("/api/billing/cost-report")
    assert report.status_code == 200
    row = report.json()["items"][0]
    assert row["original_amount"] == "1200.00"
    assert row["original_currency"] == "USD"
    assert row["monthly_original_cost"] == "100.00"
    assert row["monthly_cny_cost"] == "720.00"
    assert row["company_total_cny"] == "720.00"
    assert row["allocated_employee_cost_cny"] == "720.00"
    assert row["unallocated_cost_cny"] == "0.00"
    assert len(row["employee_allocations"]) == 2
    assert {allocation["allocated_cost_cny"] for allocation in row["employee_allocations"]} == {"360.00"}
    assert report.json()["total_monthly_cny_cost"] == "720.00"

    unassigned = client.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Unassigned", "identifier": "unassigned@example.com"}).json()
    assert client.post("/api/subscriptions", json={"account_id": unassigned["id"], "plan_name": "Quarterly", "billing_cycle": "quarterly", "amount": "30", "currency": "EUR", "exchange_rate": "7.8", "exchange_rate_date": "2026-11-01", "start_date": "2026-01-01", "next_renewal_date": "2027-01-01"}).status_code == 201
    report = client.get("/api/billing/cost-report").json()
    assert report["total_monthly_cny_cost"] == "798.00"
    assert report["allocated_employee_cost_cny"] == "720.00"
    assert report["unallocated_cost_cny"] == "78.00"
    assert report["items"][1]["exchange_rate_date"] == "2026-11-01"
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["monthly_cny_cost"] == "798.00"
    assert dashboard["allocated_employee_cost_cny"] == "720.00"
    assert dashboard["unallocated_cost_cny"] == "78.00"

    paid = client.post(f"/api/subscriptions/{subscription.json()['id']}/renewals", json={"renewed_at": "2026-11-15T10:00:00+08:00", "amount": "1200", "currency": "USD", "next_renewal_date": "2027-11-15"})
    assert paid.status_code == 201
    assert client.patch(f"/api/subscriptions/{subscription.json()['id']}", json={"exchange_rate": "8", "exchange_rate_date": "2026-11-20"}).status_code == 200
    report = client.get("/api/billing/cost-report?as_of=2026-11-30").json()
    assert report["registered_monthly_payments_cny"] == "8640.00"
    assert report["total_monthly_cny_cost"] == "878.00"
    assert report["by_tool"][0]["tool_name"] == "Billing tool"
    assert report["by_tool"][0]["monthly_cny_cost"] == "878.00"
    assert {row["user_name"] for row in report["by_person"]} == {"admin@example.com", "employee@example.com"}
    unknown = client.post("/api/subscriptions", json={"account_id": unassigned["id"], "plan_name": "Unknown rate", "billing_cycle": "monthly", "amount": "20", "currency": "GBP", "start_date": "2026-01-01", "next_renewal_date": "2027-01-01"}).json()
    assert client.post(f"/api/subscriptions/{unknown['id']}/renewals", json={"renewed_at": "2026-11-20T10:00:00+08:00", "amount": "20", "currency": "GBP", "next_renewal_date": "2027-01-01"}).status_code == 201
    report = client.get("/api/billing/cost-report?as_of=2026-11-30").json()
    assert report["missing_exchange_rate_count"] == 1
    assert report["missing_payment_exchange_rate_count"] == 1
    assert report["registered_monthly_payments_cny"] == "8640.00"
    assert report["registered_payments"][-1]["amount_cny"] is None
    assert report["items"][-1]["monthly_cny_cost"] is None


def test_payment_month_fx_rounding_and_shared_cent_reconciliation():
    client = logged_in()
    tool = client.post("/api/tools", json={"name": "FX", "vendor": "Vendor"}).json()
    account = client.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Shared", "identifier": "shared", "owner_user_id": 1}).json()
    for user_id in (1, 2):
        assert client.post("/api/assignments", json={"account_id": account["id"], "user_id": user_id, "start_date": "2026-01-01"}).status_code == 201
    plan = {"account_id": account["id"], "plan_name": "Annual", "billing_cycle": "annual", "amount": "10.01", "currency": "USD", "exchange_rate": "7", "exchange_rate_date": "2026-10-01", "start_date": "2026-10-01", "next_renewal_date": "2027-10-01"}
    sub = client.post("/api/subscriptions", json=plan).json()
    assert client.post("/api/subscriptions", json={**plan, "start_date": "2027-01-01"}).status_code == 201
    paid = client.post(f"/api/subscriptions/{sub['id']}/renewals", json={"renewed_at": "2026-11-01T00:01:00+08:00", "amount": "10.01", "currency": "USD", "next_renewal_date": "2027-11-01"})
    assert paid.status_code == 201
    october = client.get("/api/billing/cost-report?as_of=2026-10-31").json()
    assert october["registered_monthly_payments_cny"] == "0.00"
    november = client.get("/api/billing/cost-report?as_of=2026-11-01").json()
    assert november["total_monthly_cny_cost"] == "5.84"
    assert november["registered_monthly_payments_cny"] == "70.07"
    payment, = november["registered_payments"]
    assert payment["exchange_rate"] == "7.00000000"
    assert [a["allocated_cost_cny"] for a in payment["employee_allocations"]] == ["35.04", "35.03"]

    with SessionLocal() as db:
        assignment = db.query(AccountAssignment).filter_by(user_id=2).one()
        assignment.status = "ended"
        assignment.end_date = date(2026, 11, 2)
        db.commit()
    later = client.get("/api/billing/cost-report?as_of=2026-11-30").json()
    assert later["registered_payments"][0]["employee_allocations"] == payment["employee_allocations"]
    assert len(later["items"][0]["employee_allocations"]) == 1
