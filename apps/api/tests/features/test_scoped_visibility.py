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
