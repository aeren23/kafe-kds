"""Pytest fixtures supporting SQLite (default) and PostgreSQL (TEST_DATABASE_URL)."""

from __future__ import annotations

import os
from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from kds.api.deps import get_db
from kds.api.main import create_app
from kds.clock import today as clock_today
from kds.db import Base
from kds.services.seeding import seed_database


@pytest.fixture()
def seed_date() -> date:
    """Default seed date anchored to today so short-lived lots never drift stale."""
    return clock_today()


@pytest.fixture()
def db_engine():
    """Create a clean engine per test (SQLite default, PG if TEST_DATABASE_URL set)."""
    pg_url = os.environ.get("TEST_DATABASE_URL")
    if pg_url:
        engine = create_engine(pg_url, pool_pre_ping=True)
    else:
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn, _conn_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine, seed_date: date) -> Generator[Session, None, None]:
    """Provide a seeded SQLAlchemy session on a fresh database."""
    factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)
    session = factory()
    seed_database(session, reset=True, seed_date=seed_date)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_engine, db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient backed by the seeded per-test database."""
    factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
