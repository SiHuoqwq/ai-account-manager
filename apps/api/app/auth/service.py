import hashlib
import hmac
import json
import os
import secrets
from collections.abc import Iterator
from datetime import timedelta
from typing import MutableMapping

from sqlalchemy import select, text

from app.db.base import as_shanghai, shanghai_now
from app.db.session import SessionLocal
from app.models import Session as SessionRecord
from app.models.user import User, UserRole


_SESSION_TTL_SECONDS = 60 * 60 * 8


class _UserCompatibilityStore(MutableMapping[str, User]):
    """Compatibility mapping for the Task 2 test and bootstrap interfaces."""

    def __init__(self) -> None:
        self._cache: dict[str, User] = {}

    def __getitem__(self, email: str) -> User:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email.lower()))
            if user is None:
                raise KeyError(email)
            self._cache[email.lower()] = user
            return user

    def __setitem__(self, email: str, user: User) -> None:
        self._cache[email.lower()] = user

    def __delitem__(self, email: str) -> None:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email.lower()))
            if user is None:
                raise KeyError(email)
            user.is_active = False
            db.commit()
        self._cache.pop(email.lower(), None)

    def __iter__(self) -> Iterator[str]:
        with SessionLocal() as db:
            yield from (user.email for user in db.scalars(select(User).order_by(User.email)).all())

    def __len__(self) -> int:
        with SessionLocal() as db:
            return len(db.scalars(select(User)).all())

    def clear(self) -> None:
        with SessionLocal() as db:
            for user in db.scalars(select(User)).all():
                user.is_active = False
            db.commit()
        self._cache.clear()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
    return f"pbkdf2_sha256$240000${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(candidate.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def add_user(email: str, password: str, role: str, *, is_active: bool = True) -> User:
    normalized_email = email.lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == normalized_email))
        if user is None:
            user = User(email=normalized_email, password_hash=hash_password(password), role=UserRole(role), is_active=is_active)
            db.add(user)
        else:
            user.password_hash = hash_password(password)
            user.role = UserRole(role)
            user.is_active = is_active
        db.commit()
        db.refresh(user)
        USERS._cache[normalized_email] = user
        return user


def _bootstrap_records() -> list[dict]:
    raw_users = os.getenv("AI_MANAGER_BOOTSTRAP_USERS") or os.getenv("BOOTSTRAP_USERS") or ""
    if not raw_users:
        return []
    try:
        records = json.loads(raw_users)
        if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
            raise ValueError("bootstrap users must be a JSON list of objects")
        return records
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise RuntimeError("BOOTSTRAP_USERS must be valid user JSON") from error


def _ensure_bootstrap_users() -> None:
    records = _bootstrap_records()
    if not records:
        return
    with SessionLocal.begin() as db:
        if db.scalar(select(User.id).limit(1)) is not None:
            return
        for record in records:
            try:
                db.add(User(email=str(record["email"]).lower(), password_hash=hash_password(record["password"]),
                            role=UserRole(record["role"]), is_active=bool(record.get("is_active", True))))
            except (KeyError, TypeError, ValueError) as error:
                raise RuntimeError("BOOTSTRAP_USERS must contain email, password, and role") from error


USERS = _UserCompatibilityStore()


class _SessionCompatibilityStore:
    def __contains__(self, token: object) -> bool:
        if not isinstance(token, str):
            return False
        with SessionLocal() as db:
            session = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == _token_hash(token)))
            return session is not None and session.revoked_at is None and as_shanghai(session.expires_at) > shanghai_now()


SESSIONS = _SessionCompatibilityStore()


def authenticate(email: str, password: str) -> User | None:
    _ensure_bootstrap_users()
    normalized_email = email.lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == normalized_email))
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            return None
        USERS._cache[normalized_email] = user
        return user


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def revoke_session(token: str) -> None:
    with SessionLocal.begin() as db:
        session = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == _token_hash(token)))
        if session is not None and session.revoked_at is None:
            session.revoked_at = shanghai_now()


class StaleCredentialsError(ValueError):
    """The employee's credentials changed while the login was in progress."""


def create_session(user: User) -> str:
    token = secrets.token_urlsafe(32)
    now = shanghai_now()
    with SessionLocal() as db:
        # Serialize issuing a session with changes to the same user's credential.
        if db.get_bind().dialect.name == "sqlite":
            db.execute(text("BEGIN IMMEDIATE"))
        database_user = db.scalar(select(User).where(User.id == user.id).with_for_update())
        if database_user is None or not database_user.is_active or database_user.password_hash != user.password_hash:
            raise StaleCredentialsError("Login credentials changed")
        db.add(SessionRecord(user_id=database_user.id, token_hash=_token_hash(token), expires_at=now + timedelta(seconds=_SESSION_TTL_SECONDS), created_at=now, last_seen_at=now))
        db.commit()
    return token


def get_session_user(token: str | None) -> User | None:
    if not token:
        return None
    now = shanghai_now()
    with SessionLocal() as db:
        session = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == _token_hash(token)))
        if session is None or session.revoked_at is not None or as_shanghai(session.expires_at) <= now or not session.user.is_active:
            if session is not None:
                session.revoked_at = now
                db.commit()
            return None
        cached_user = USERS._cache.get(session.user.email)
        if cached_user is not None and not cached_user.is_active:
            session.revoked_at = now
            db.commit()
            return None
        session.last_seen_at = now
        db.commit()
        return session.user
