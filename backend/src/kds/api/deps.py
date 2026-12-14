"""FastAPI dependencies."""

from collections.abc import Generator

from sqlalchemy.orm import Session

from kds.db.session import get_session_factory


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
