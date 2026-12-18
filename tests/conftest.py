import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import api
from app.db import Base, init_db

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_json():
    return lambda name: json.loads((FIX / name).read_text())


@pytest.fixture
def session_factory():
    """In-memory SQLite by default; set TEST_DATABASE_URL to run on Postgres."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        engine = create_engine(url)
        Base.metadata.drop_all(engine)
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    init_db(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def client(session_factory):
    def _db():
        s = session_factory()
        try:
            yield s
        finally:
            s.close()

    api.app.dependency_overrides[api.get_db] = _db
    with TestClient(api.app) as c:
        yield c
    api.app.dependency_overrides.clear()
