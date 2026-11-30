from fastapi.testclient import TestClient

from app.auth.service import add_user
from app.main import app


def setup_function() -> None:
    add_user("employee@example.com", "employee-password", "employee")
    add_user("admin@example.com", "admin-password", "admin")


def login(email: str, password: str) -> TestClient:
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": password}).status_code == 200
    return client


def test_employee_cannot_infer_unassigned_accounts_from_people_or_devices() -> None:
    admin = login("admin@example.com", "admin-password")
    employee = login("employee@example.com", "employee-password")
    tool = admin.post("/api/tools", json={"name": "Hidden Tool", "vendor": "Vendor"}).json()
    account = admin.post(
        "/api/accounts",
        json={"tool_id": tool["id"], "registered_name": "Hidden", "identifier": "hidden@example.com"},
    ).json()
    admin.post(
        "/api/devices",
        json={"name": "Hidden device", "device_number": "H-001", "device_type": "laptop"},
    )

    assert employee.get("/api/accounts").json() == []
    assert employee.get("/api/people").status_code == 403
    assert employee.get("/api/accounts/999999").status_code == 404
    assert employee.get("/api/devices").json() == []
    assert account["identifier"] not in employee.get("/api/accounts").text


def test_shared_account_hides_other_members_devices_and_private_notes() -> None:
    admin = login("admin@example.com", "admin-password")
    employee = login("employee@example.com", "employee-password")
    people = {p["email"]: p["id"] for p in admin.get("/api/people").json()}
    staff_id = people["employee@example.com"]
    owner_id = people["admin@example.com"]
    tool = admin.post("/api/tools", json={"name": "Shared tool", "vendor": "Vendor"}).json()
    account = admin.post("/api/accounts", json={
        "tool_id": tool["id"], "registered_name": "Studio", "identifier": "studio@example.com",
        "shared": True, "owner_user_id": owner_id, "notes": "internal inventory note",
    }).json()
    for person in (owner_id, staff_id):
        assert admin.post("/api/assignments", json={
            "account_id": account["id"], "user_id": person, "start_date": "2020-01-01",
        }).status_code == 201
    device = admin.post("/api/devices", json={
        "device_number": "WS-02", "name": "Owner laptop", "device_type": "laptop", "user_id": owner_id,
    }).json()
    assert admin.post("/api/device-assignments", json={
        "account_id": account["id"], "device_id": device["id"], "start_date": "2020-01-01",
    }).status_code == 201
    detail = employee.get(f"/api/accounts/{account['id']}").json()
    assert detail["active_user_ids"] == [staff_id]
    assert detail["active_device_ids"] == []
    assert detail["notes"] is None
    assert employee.get("/api/devices").json() == []
