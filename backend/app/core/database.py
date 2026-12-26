"""SQLAlchemy engine, session factory and the FastAPI `get_db` dependency."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

# pool_pre_ping: test a pooled connection before use, so a database restart
# does not surface as a random 500 on the next request.
engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Parent class of every ORM model; holds the shared table metadata."""


def get_db() -> Iterator[Session]:
    """One database session per HTTP request, always closed afterwards."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
