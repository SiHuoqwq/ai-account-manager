import os

import pytest
from _pytest.tmpdir import TempPathFactory


def pytest_configure(config) -> None:
    temp_path_factory = TempPathFactory.from_config(config)
    database_directory = temp_path_factory.mktemp("database")
    database_path = database_directory / "ai_manager.sqlite3"
    os.environ["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"


@pytest.fixture(autouse=True)
def database_schema() -> None:
    from app.db.base import Base
    from app.db.session import engine
    import app.models  # noqa: F401

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
