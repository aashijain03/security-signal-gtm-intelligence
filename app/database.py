from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """Naive UTC, because SQLite does not keep timezone information."""
    return datetime.now(UTC).replace(tzinfo=None)


SessionLocal = sessionmaker(expire_on_commit=False)
_engine: Engine | None = None


def configure_database(url: str) -> Engine:
    """(Re)bind sessions to a database and create any missing tables."""
    global _engine
    is_sqlite = url.startswith("sqlite")
    engine = create_engine(url, connect_args={"check_same_thread": False} if is_sqlite else {})
    if is_sqlite:
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))

    from app import models  # noqa: F401  (registers tables on Base)

    Base.metadata.create_all(engine)
    SessionLocal.configure(bind=engine)
    _engine = engine
    return engine


def init_db() -> None:
    if _engine is None:
        configure_database(get_settings().database_url)


def get_db() -> Iterator[Session]:
    init_db()
    with SessionLocal() as session:
        yield session
