import hashlib
import hmac
import secrets
from dataclasses import dataclass

from app.models.user import User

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


def _user(email: str, password: str, role: str) -> User:
    user = User(id=0, email=email, password_hash=hash_password(password), role=role, is_active=True)
    return user


USERS: dict[str, User] = {
    "employee@example.com": _user("employee@example.com", "employee-password", "employee"),
    "admin@example.com": _user("admin@example.com", "admin-password", "admin"),
}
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
    return USERS.get(session.email)
