from datetime import date

from fastapi.testclient import TestClient

from app.auth.service import add_user
from app.db.session import SessionLocal
from app.main import app
from app.models import AuditLog, User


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
    assert visible.json()[0]["active_user_ids"] == [employee_id, second_id]

    all_accounts = admin.get("/api/accounts")
    assert all_accounts.status_code == 200
    assert all_accounts.json()[0]["identifier"] == "claude-team@example.com"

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
            "renewed_at": "2026-01-01T09:30:00+08:00",
            "amount": "1200.00",
            "currency": "CNY",
            "next_renewal_date": "2027-01-01",
        },
    )
    assert renewal.status_code == 201
    assert renewal.json()["next_renewal_date"] == "2027-01-01"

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
