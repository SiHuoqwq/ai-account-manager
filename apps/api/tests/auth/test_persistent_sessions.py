import importlib

from app.auth import service
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.user import User


def setup_function() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    service.USERS.clear()


def test_session_survives_auth_service_reload() -> None:
    user = service.add_user("employee@example.com", "employee-password", "employee")
    token = service.create_session(user)

    reloaded_service = importlib.reload(service)

    session_user = reloaded_service.get_session_user(token)
    assert session_user is not None
    assert session_user.email == "employee@example.com"


def test_inactive_database_user_is_rejected_for_existing_session() -> None:
    user = service.add_user("employee@example.com", "employee-password", "employee")
    token = service.create_session(user)

    with SessionLocal() as db:
        database_user = db.get(User, user.id)
        assert database_user is not None
        database_user.is_active = False
        db.commit()

    assert service.get_session_user(token) is None
