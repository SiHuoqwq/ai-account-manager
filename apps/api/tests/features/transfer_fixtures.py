"""All restore targets are created by this fixture, even with a PostgreSQL DSN."""
import os
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.auth.dependencies import require_user
from app.db.base import Base
from app.db.session import get_db
from app.features.import_export.router import router
from app.models import User


@pytest.fixture(params=["sqlite", "postgresql"])
def transfer_api(request, tmp_path, monkeypatch):
    maintenance = None
    if request.param == "postgresql":
        dsn = os.environ.get("TASK7_TEST_POSTGRES_URL")
        if not dsn:
            pytest.skip("Set TASK7_TEST_POSTGRES_URL to enable disposable PostgreSQL tests")
        url = make_url(dsn)
        assert url.get_backend_name() == "postgresql"
        name = "task7_test_" + uuid4().hex
        maintenance = create_engine(url, isolation_level="AUTOCOMMIT")
        with maintenance.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
        url = url.set(database=name)
    else:
        url = f"sqlite:///{(tmp_path / 'target.sqlite3').as_posix()}"
    engine = create_engine(url)
    try:
        Base.metadata.create_all(engine)
        monkeypatch.setenv("AI_DATA_STORAGE", str(tmp_path / "storage"))
        with Session(engine, expire_on_commit=False) as db:
            admin = User(email="admin@example.com", role="admin", password_hash="private-hash")
            staff = User(email="staff@example.com", role="employee", password_hash="private-hash")
            db.add_all([admin, staff])
            db.commit()
        current = [admin]
        def sessions():
            with Session(engine) as db:
                yield db
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = sessions
        app.dependency_overrides[require_user] = lambda: current[0]
        with TestClient(app) as client:
            yield client, engine, current, staff
    finally:
        engine.dispose()
        if maintenance is not None:
            with maintenance.connect() as conn:
                conn.execute(text(f'DROP DATABASE "{name}"'))
            maintenance.dispose()
