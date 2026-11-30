from datetime import date

from fastapi.testclient import TestClient

from app.auth.service import add_user
from app.db.base import shanghai_now
from app.db.session import SessionLocal
from app.main import app
from app.models import AuditLog, Device, Renewal, Subscription, User


def setup_function() -> None:
    add_user("employee@example.com", "employee-password", "employee")
    add_user("second@example.com", "second-password", "employee")
    add_user("admin@example.com", "admin-password", "admin")


def logged_in(email: str, password: str) -> TestClient:
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return client


def test_admin_can_create_account_with_separate_people_fields_and_audit_event() -> None:
    client = logged_in("admin@example.com", "admin-password")
    people = client.get("/api/people")
    assert people.status_code == 200
    employee = next(item for item in people.json() if item["email"] == "employee@example.com")

    tool = client.post("/api/tools", json={"name": "ChatGPT", "vendor": "OpenAI"})
    assert tool.status_code == 201
    account = client.post(
        "/api/accounts",
        json={
            "tool_id": tool.json()["id"],
            "registered_name": "Company ChatGPT",
            "identifier": "shared@example.com",
            "owner_user_id": employee["id"],
            "notes": "managed account",
        },
    )
    assert account.status_code == 201
    body = account.json()
    assert body["registered_name"] == "Company ChatGPT"
    assert body["opened_by_user_id"] != employee["id"]
    assert body["owner_user_id"] == employee["id"]
    assert body["identifier"] == "shared@example.com"

    with SessionLocal() as db:
        events = db.query(AuditLog).filter(AuditLog.entity_type == "account").all()
        assert len(events) == 1
        assert events[0].action == "create"
        assert events[0].actor_user_id is not None


def test_assignment_and_employee_scoped_visibility_preserve_complete_identifier() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    employee = logged_in("employee@example.com", "employee-password")
    second = logged_in("second@example.com", "second-password")

    tool = admin.post("/api/tools", json={"name": "Claude", "vendor": "Anthropic"}).json()
    account = admin.post(
        "/api/accounts",
        json={
            "tool_id": tool["id"],
            "registered_name": "Claude Shared",
            "identifier": "claude-team@example.com",
            "owner_user_id": 1,
        },
    ).json()
    people = admin.get("/api/people").json()
    employee_id = next(item["id"] for item in people if item["email"] == "employee@example.com")
    second_id = next(item["id"] for item in people if item["email"] == "second@example.com")

    first_assignment = admin.post(
        "/api/assignments",
        json={"account_id": account["id"], "user_id": employee_id, "start_date": "2026-01-01"},
    )
    assert first_assignment.status_code == 201
    second_assignment = admin.post(
        "/api/assignments",
        json={"account_id": account["id"], "user_id": second_id, "start_date": "2026-01-02"},
    )
    assert second_assignment.status_code == 201

    visible = employee.get("/api/accounts")
    assert visible.status_code == 200
    assert visible.json()[0]["identifier"] == "claude-team@example.com"
    assert visible.json()[0]["active_user_ids"] == [employee_id]

    all_accounts = admin.get("/api/accounts")
    assert all_accounts.status_code == 200
    assert all_accounts.json()[0]["identifier"] == "claude-team@example.com"
    assert set(all_accounts.json()[0]["active_user_ids"]) == {employee_id, second_id}

    assert second.get("/api/accounts").json()[0]["identifier"] == "claude-team@example.com"


def test_employee_cannot_read_unassigned_account_identifier_or_mutate() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    employee = logged_in("employee@example.com", "employee-password")
    tool = admin.post("/api/tools", json={"name": "Codex", "vendor": "OpenAI"}).json()
    account = admin.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "Private", "identifier": "private@example.com"},
    ).json()

    assert employee.get("/api/accounts").json() == []
    assert employee.get(f"/api/accounts/{account['id']}").status_code == 404
    assert employee.post("/api/tools", json={"name": "Blocked", "vendor": "Blocked"}).status_code == 403


def test_assignment_end_requires_end_date_and_removes_employee_visibility() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    employee = logged_in("employee@example.com", "employee-password")
    tool = admin.post("/api/tools", json={"name": "Perplexity", "vendor": "Perplexity"}).json()
    account = admin.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "Research", "identifier": "research@example.com"},
    ).json()
    employee_id = next(item["id"] for item in admin.get("/api/people").json() if item["email"] == "employee@example.com")
    assignment = admin.post(
        "/api/assignments",
        json={"account_id": account["id"], "user_id": employee_id, "start_date": "2026-01-01"},
    ).json()

    invalid = admin.post(f"/api/assignments/{assignment['id']}/end", json={})
    assert invalid.status_code == 422
    ended = admin.post(f"/api/assignments/{assignment['id']}/end", json={"end_date": "2026-11-30"})
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    assert employee.get("/api/accounts").json() == []


def test_renewal_history_and_account_filtering() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Gemini", "vendor": "Google"}).json()
    first = admin.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "First", "identifier": "first@example.com"},
    ).json()
    second = admin.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "Second", "identifier": "second@example.com"},
    ).json()
    subscription = admin.post(
        "/api/subscriptions",
        json={
            "account_id": first["id"],
            "plan_name": "Annual",
            "billing_cycle": "annual",
            "amount": "1200.00",
            "currency": "CNY",
            "start_date": "2026-01-01",
            "next_renewal_date": "2027-01-01",
        },
    )
    assert subscription.status_code == 201
    renewal = admin.post(
        f"/api/subscriptions/{subscription.json()['id']}/renewals",
        json={
            "renewed_at": "2025-12-31T16:30:00Z",
            "amount": "1200.00",
            "currency": "CNY",
            "next_renewal_date": "2027-01-01",
        },
    )
    assert renewal.status_code == 201
    assert renewal.json()["next_renewal_date"] == "2027-01-01"
    assert admin.get("/api/billing/cost-report?as_of=2026-01-10").json()["registered_monthly_payments_cny"] == "1200.00"
    assert admin.get("/api/billing/cost-report?as_of=2025-12-31").json()["registered_monthly_payments_cny"] == "0.00"

    filtered = admin.get(f"/api/accounts?tool_id={tool['id']}&search=Second")
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()] == [second["id"]]
    assert admin.get(f"/api/subscriptions?account_id={first['id']}").json()[0]["account_id"] == first["id"]


def test_employee_sees_only_own_and_related_devices() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    employee = logged_in("employee@example.com", "employee-password")
    people = admin.get("/api/people").json()
    employee_id = next(item["id"] for item in people if item["email"] == "employee@example.com")
    second_id = next(item["id"] for item in people if item["email"] == "second@example.com")
    own = admin.post(
        "/api/devices",
        json={"name": "Employee laptop", "device_number": "L-001", "device_type": "laptop", "user_id": employee_id},
    ).json()
    other = admin.post(
        "/api/devices",
        json={"name": "Other laptop", "device_number": "L-002", "device_type": "laptop", "user_id": second_id},
    ).json()
    visible = employee.get("/api/devices")
    assert visible.status_code == 200
    assert {item["device_number"] for item in visible.json()} == {own["device_number"]}
    assert other["device_number"] not in {item["device_number"] for item in visible.json()}


def test_shared_account_without_owner_rejects_second_active_assignment() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    people = admin.get("/api/people").json()
    first_id = next(item["id"] for item in people if item["email"] == "employee@example.com")
    second_id = next(item["id"] for item in people if item["email"] == "second@example.com")
    tool = admin.post("/api/tools", json={"name": "Shared tool", "vendor": "Vendor"}).json()
    account = admin.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "Shared", "identifier": "shared@example.com"},
    ).json()
    assert admin.post("/api/assignments", json={"account_id": account["id"], "user_id": first_id, "start_date": "2026-01-01"}).status_code == 201
    response = admin.post("/api/assignments", json={"account_id": account["id"], "user_id": second_id, "start_date": "2026-01-02"})
    assert response.status_code == 422


def test_employee_can_view_subscription_for_visible_account_but_cannot_create_one() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    employee = logged_in("employee@example.com", "employee-password")
    people = admin.get("/api/people").json()
    employee_id = next(item["id"] for item in people if item["email"] == "employee@example.com")
    tool = admin.post("/api/tools", json={"name": "Visible subscription tool", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Visible", "identifier": "visible@example.com"}).json()
    assert admin.post("/api/assignments", json={"account_id": account["id"], "user_id": employee_id, "start_date": "2026-01-01"}).status_code == 201
    created = admin.post("/api/subscriptions", json={"account_id": account["id"], "plan_name": "Monthly", "billing_cycle": "monthly", "amount": "10", "start_date": "2026-01-01", "next_renewal_date": "2026-02-01"})
    assert created.status_code == 201
    assert employee.get("/api/subscriptions").json()[0]["account_id"] == account["id"]
    assert employee.post("/api/subscriptions", json={"account_id": account["id"], "plan_name": "Blocked", "billing_cycle": "monthly", "amount": "10", "start_date": "2026-01-01", "next_renewal_date": "2026-02-01"}).status_code == 403


def test_shared_state_is_persisted_and_owner_cannot_be_removed() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    owner_id = next(item["id"] for item in admin.get("/api/people").json() if item["email"] == "employee@example.com")
    tool = admin.post("/api/tools", json={"name": "Persisted shared", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Shared", "identifier": "shared@example.com", "shared": True, "owner_user_id": owner_id})
    assert account.status_code == 201
    assert account.json()["shared"] is True
    response = admin.patch(f"/api/accounts/{account.json()['id']}", json={"owner_user_id": None})
    assert response.status_code == 422


def test_future_assignments_require_owner_before_account_becomes_shared() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    people = admin.get("/api/people").json()
    first_id = next(item["id"] for item in people if item["email"] == "employee@example.com")
    second_id = next(item["id"] for item in people if item["email"] == "second@example.com")
    tool = admin.post("/api/tools", json={"name": "Future shared", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Future", "identifier": "future@example.com"}).json()
    assert admin.post("/api/assignments", json={"account_id": account["id"], "user_id": first_id, "start_date": "2027-01-01"}).status_code == 201
    assert admin.post("/api/assignments", json={"account_id": account["id"], "user_id": second_id, "start_date": "2027-02-01"}).status_code == 422


def test_employee_device_scope_uses_assignment_dates() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    employee = logged_in("employee@example.com", "employee-password")
    people = admin.get("/api/people").json()
    employee_id = next(item["id"] for item in people if item["email"] == "employee@example.com")
    tool = admin.post("/api/tools", json={"name": "Device date tool", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Device dates", "identifier": "dates@example.com", "owner_user_id": employee_id}).json()
    assert admin.post("/api/assignments", json={"account_id": account["id"], "user_id": employee_id, "start_date": "2026-01-01"}).status_code == 201
    current = admin.post("/api/devices", json={"name": "Current", "device_number": "D-CURRENT", "device_type": "laptop"}).json()
    future = admin.post("/api/devices", json={"name": "Future", "device_number": "D-FUTURE", "device_type": "laptop"}).json()
    ended = admin.post("/api/devices", json={"name": "Ended", "device_number": "D-ENDED", "device_type": "laptop"}).json()
    for device_id, start_date, end_date in ((current["id"], "2026-01-01", None), (future["id"], "2027-01-01", None), (ended["id"], "2026-01-01", "2026-01-02")):
        payload = {"account_id": account["id"], "device_id": device_id, "start_date": start_date}
        if end_date:
            payload["end_date"] = end_date
        assert admin.post("/api/device-assignments", json=payload).status_code == 201
    assert {item["device_number"] for item in employee.get("/api/devices").json()} == {"D-CURRENT"}


def test_inactive_entities_are_rejected_by_related_mutations() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Inactive entities", "vendor": "Vendor"}).json()
    inactive_account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Inactive", "identifier": "inactive@example.com", "status": "inactive"}).json()
    active_account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Active", "identifier": "active@example.com"}).json()
    inactive_device = admin.post("/api/devices", json={"name": "Inactive", "device_number": "D-INACTIVE", "device_type": "laptop", "status": "inactive"}).json()
    assert admin.post("/api/subscriptions", json={"account_id": inactive_account["id"], "plan_name": "Blocked", "billing_cycle": "monthly", "amount": "10", "start_date": "2026-01-01", "next_renewal_date": "2026-02-01"}).status_code == 422
    assert admin.post("/api/device-assignments", json={"account_id": active_account["id"], "device_id": inactive_device["id"], "start_date": "2026-01-01"}).status_code == 422
    subscription = admin.post("/api/subscriptions", json={"account_id": active_account["id"], "plan_name": "Annual", "billing_cycle": "annual", "amount": "120", "start_date": "2026-01-01", "next_renewal_date": "2027-01-01"}).json()
    assert admin.delete(f"/api/subscriptions/{subscription['id']}").status_code == 200
    assert admin.post(f"/api/subscriptions/{subscription['id']}/renewals", json={"renewed_at": "2026-01-01T09:00:00+08:00", "amount": "120", "currency": "CNY", "next_renewal_date": "2027-01-01"}).status_code == 422


def test_renewal_writes_separate_subscription_mutation_audit() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Renewal audit", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Renewal", "identifier": "renewal@example.com"}).json()
    subscription = admin.post("/api/subscriptions", json={"account_id": account["id"], "plan_name": "Annual", "billing_cycle": "annual", "amount": "100", "start_date": "2026-01-01", "next_renewal_date": "2027-01-01"}).json()
    assert admin.post(f"/api/subscriptions/{subscription['id']}/renewals", json={"renewed_at": "2026-01-01T09:00:00+08:00", "amount": "120", "currency": "CNY", "next_renewal_date": "2028-01-01"}).status_code == 201
    with SessionLocal() as db:
        event = db.query(AuditLog).filter(AuditLog.entity_type == "subscription", AuditLog.entity_id == subscription["id"], AuditLog.action == "update").one()
        assert event.before_data["amount"] == "100.00"
        assert event.after_data["amount"] == "120.00"
        assert event.before_data["next_renewal_date"] == "2027-01-01"
        assert event.after_data["next_renewal_date"] == "2028-01-01"


def test_admin_can_list_and_read_device_assignment_history() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Device history", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "History", "identifier": "history@example.com"}).json()
    device = admin.post("/api/devices", json={"name": "History device", "device_number": "D-HISTORY", "device_type": "laptop"}).json()
    assignment = admin.post("/api/device-assignments", json={"account_id": account["id"], "device_id": device["id"], "start_date": "2026-01-01"}).json()
    assert admin.get("/api/device-assignments").json()[0]["id"] == assignment["id"]
    assert admin.get(f"/api/device-assignments/{assignment['id']}").json()["device_id"] == device["id"]


def test_tool_name_update_returns_conflict_response() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    first = admin.post("/api/tools", json={"name": "First tool", "vendor": "Vendor"}).json()
    second = admin.post("/api/tools", json={"name": "Second tool", "vendor": "Vendor"}).json()
    response = admin.patch(f"/api/tools/{first['id']}", json={"name": second["name"]})
    assert response.status_code == 409


def test_account_update_rejects_inactive_and_archived_records_without_mutating_history() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Account update guards", "vendor": "Vendor"}).json()
    inactive = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Inactive", "identifier": "inactive-update@example.com", "status": "inactive"}).json()
    inactive_response = admin.patch(f"/api/accounts/{inactive['id']}", json={"registered_name": "Changed"})
    assert inactive_response.status_code == 422
    assert admin.get(f"/api/accounts/{inactive['id']}").json()["registered_name"] == "Inactive"

    archived = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Archived", "identifier": "archived-update@example.com"}).json()
    assert admin.delete(f"/api/accounts/{archived['id']}").status_code == 200
    archived_response = admin.patch(f"/api/accounts/{archived['id']}", json={"registered_name": "Changed"})
    assert archived_response.status_code == 422
    assert admin.get(f"/api/accounts/{archived['id']}").json()["registered_name"] == "Archived"


def test_device_update_rejects_inactive_and_archived_records_without_mutating_history() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    inactive = admin.post("/api/devices", json={"name": "Inactive device", "device_number": "D-INACTIVE-UPDATE", "device_type": "laptop", "status": "inactive"}).json()
    inactive_response = admin.patch(f"/api/devices/{inactive['id']}", json={"name": "Changed"})
    assert inactive_response.status_code == 422

    archived = admin.post("/api/devices", json={"name": "Archived device", "device_number": "D-ARCHIVED-UPDATE", "device_type": "laptop"}).json()
    with SessionLocal() as db:
        device = db.get(Device, archived["id"])
        assert device is not None
        device.archived_at = shanghai_now()
        db.commit()
    archived_response = admin.patch(f"/api/devices/{archived['id']}", json={"name": "Changed"})
    assert archived_response.status_code == 422
    with SessionLocal() as db:
        saved = db.get(Device, archived["id"])
        assert saved is not None
        assert saved.name == "Archived device"


def test_subscription_update_rejects_inactive_and_archived_records_without_mutating_history() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Subscription update guards", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Account", "identifier": "subscription-update@example.com"}).json()
    inactive = admin.post("/api/subscriptions", json={"account_id": account["id"], "plan_name": "Inactive", "billing_cycle": "monthly", "amount": "10", "start_date": "2026-01-01", "next_renewal_date": "2026-02-01", "status": "inactive"}).json()
    inactive_response = admin.patch(f"/api/subscriptions/{inactive['id']}", json={"plan_name": "Changed"})
    assert inactive_response.status_code == 422
    assert admin.get(f"/api/subscriptions?account_id={account['id']}").json()[0]["plan_name"] == "Inactive"

    archived = admin.post("/api/subscriptions", json={"account_id": account["id"], "plan_name": "Archived", "billing_cycle": "monthly", "amount": "20", "start_date": "2026-01-01", "next_renewal_date": "2026-02-01"}).json()
    assert admin.delete(f"/api/subscriptions/{archived['id']}").status_code == 200
    archived_response = admin.patch(f"/api/subscriptions/{archived['id']}", json={"plan_name": "Changed"})
    assert archived_response.status_code == 422
    with SessionLocal() as db:
        saved = db.get(Subscription, archived["id"])
        assert saved is not None
        assert saved.plan_name == "Archived"


def test_inactive_subscription_renewal_is_rejected_without_mutating_history() -> None:
    admin = logged_in("admin@example.com", "admin-password")
    tool = admin.post("/api/tools", json={"name": "Inactive renewal guard", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={"tool_id": tool["id"], "registered_name": "Account", "identifier": "inactive-renewal@example.com"}).json()
    subscription = admin.post(
        "/api/subscriptions",
        json={
            "account_id": account["id"],
            "plan_name": "Inactive",
            "billing_cycle": "monthly",
            "amount": "10",
            "start_date": "2026-01-01",
            "next_renewal_date": "2026-02-01",
            "status": "inactive",
        },
    ).json()

    response = admin.post(
        f"/api/subscriptions/{subscription['id']}/renewals",
        json={"renewed_at": "2026-01-01T09:00:00+08:00", "amount": "20", "currency": "CNY", "next_renewal_date": "2026-03-01"},
    )

    assert response.status_code == 422
    with SessionLocal() as db:
        saved = db.get(Subscription, subscription["id"])
        assert saved is not None
        assert str(saved.amount) == "10.00"
        assert saved.next_renewal_date == date(2026, 2, 1)
        assert db.query(Renewal).filter(Renewal.subscription_id == subscription["id"]).count() == 0
