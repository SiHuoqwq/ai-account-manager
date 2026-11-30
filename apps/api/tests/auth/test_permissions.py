from fastapi.testclient import TestClient

from app.main import app
from app.auth.service import USERS, add_user


def setup_function() -> None:
    USERS.clear()
    add_user("employee@example.com", "employee-password", "employee")
    add_user("admin@example.com", "admin-password", "admin")


def test_employee_can_access_current_user() -> None:
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "employee@example.com", "password": "employee-password"})

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json() == {"email": "employee@example.com", "role": "employee"}


def test_employee_is_rejected_from_admin_route() -> None:
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "employee@example.com", "password": "employee-password"})

    response = client.get("/api/auth/admin-check")

    assert response.status_code == 403
