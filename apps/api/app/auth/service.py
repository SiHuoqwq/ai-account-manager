import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass

from app.models.user import User, UserRole

_SESSION_TTL_SECONDS = 60 * 60 * 8


@dataclass(frozen=True)
class Session:
    email: str
    expires_at: float


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
    return f"pbkdf2_sha256$240000${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(candidate.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def add_user(email: str, password: str, role: str, *, is_active: bool = True) -> User:
    user_role = UserRole(role)
    user = User(id=0, email=email.lower(), password_hash=hash_password(password), role=user_role, is_active=is_active)
    USERS[user.email] = user
    return user


def _load_bootstrap_users() -> dict[str, User]:
    raw_users = os.getenv("AI_MANAGER_BOOTSTRAP_USERS", "")
    if not raw_users:
        return {}
    try:
        records = json.loads(raw_users)
        if not isinstance(records, list):
            raise ValueError("bootstrap users must be a JSON list")
        users: dict[str, User] = {}
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("bootstrap user must be a JSON object")
            user = User(
                id=0,
                email=str(record["email"]).lower(),
                password_hash=hash_password(str(record["password"])),
                role=UserRole(str(record["role"])),
                is_active=bool(record.get("is_active", True)),
            )
            users[user.email] = user
        return users
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise RuntimeError("AI_MANAGER_BOOTSTRAP_USERS must be valid user JSON") from error


USERS: dict[str, User] = _load_bootstrap_users()
SESSIONS: dict[str, Session] = {}


def authenticate(email: str, password: str) -> User | None:
    user = USERS.get(email.lower())
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def create_session(user: User) -> str:
    token = secrets.token_urlsafe(32)
    import time

    SESSIONS[token] = Session(user.email, time.time() + _SESSION_TTL_SECONDS)
    return token


def get_session_user(token: str | None) -> User | None:
    if not token:
        return None
    session = SESSIONS.get(token)
    if session is None:
        return None
    import time

    if session.expires_at <= time.time():
        SESSIONS.pop(token, None)
        return None
    user = USERS.get(session.email)
    if user is None or not user.is_active:
        SESSIONS.pop(token, None)
        return None
    return user
