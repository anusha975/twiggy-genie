from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, configure_database, get_engine, get_session_factory
import app.models  # noqa: F401
from app.services.seed import seed_catalog


@pytest.fixture(scope="session")
def test_db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("db") / "test_twiggy.db"


@pytest.fixture()
def db_session(test_db_path: Path) -> Session:
    url = f"sqlite:///{test_db_path.as_posix()}"
    configure_database(url)
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = get_session_factory()()
    seed_catalog(session)
    try:
        yield session
    finally:
        session.close()
