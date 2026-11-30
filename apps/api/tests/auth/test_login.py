from fastapi.testclient import TestClient

from app.main import app
from app.auth.service import USERS, add_user


def setup_function() -> None:
    add_user("employee@example.com", "employee-password", "employee")
    add_user("admin@example.com", "admin-password", "admin")


def test_successful_login_sets_httponly_session_cookie() -> None:
    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": "employee@example.com", "password": "employee-password"},
    )

    assert response.status_code == 200
    assert response.json() == {"email": "employee@example.com", "role": "employee"}
    cookie = response.headers["set-cookie"]
    assert "session=" in cookie
    assert "HttpOnly" in cookie


def test_invalid_credentials_are_rejected() -> None:
    response = TestClient(app).post(
        "/api/auth/login",
        json={"email": "employee@example.com", "password": "wrong"},
    )

    assert response.status_code == 401


def test_password_is_hashed_without_plaintext_storage() -> None:
    user = USERS["employee@example.com"]
    assert user.password_hash != "employee-password"
    assert "employee-password" not in user.password_hash


def test_inactive_user_cannot_use_existing_session() -> None:
    from app.auth.service import SESSIONS, create_session, get_session_user

    user = USERS["employee@example.com"]
    token = create_session(user)
    add_user("employee@example.com", "employee-password", "employee", is_active=False)

    assert get_session_user(token) is None
    assert token not in SESSIONS
