"""Engine and transaction handling for SQLite."""
import functools
import logging
import time
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable

log = logging.getLogger(__name__)
_engine = None
_factory: sessionmaker | None = None


def _configure(engine) -> None:
    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection, _record):
        # We issue BEGIN ourselves (see below) so that writers can take the lock up front.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn):
        immediate = conn.get_execution_options().get("immediate", False)
        conn.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")


def get_engine():
    global _engine, _factory
    if _engine is None:
        _engine = create_engine(get_settings().sqlalchemy_url, connect_args={"check_same_thread": False})
        _configure(_engine)
        _factory = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    """Used by tests and scripts after changing DATABASE_URL."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = _factory = None


@contextmanager
def read_session():
    get_engine()
    with _factory() as session:
        yield session


@contextmanager
def write_session():
    """One atomic write transaction: commits on success, rolls back on any error."""
    get_engine()
    with _factory() as session:
        with session.begin():
            session.connection(execution_options={"immediate": True})
            yield session


def retry_on_lock(func):
    """Bounded retry for transient 'database is locked' errors. Safe because the whole
    transaction rolled back before the retry."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        for attempt in range(3):
            try:
                return func(*args, **kwargs)
            except OperationalError as exc:
                if "locked" not in str(exc).lower() or attempt == 2:
                    log.error("database error", exc_info=True)
                    raise ServiceUnavailable("The database is busy or unavailable, please try again") from exc
                time.sleep(0.2 * (attempt + 1))
    return wrapper
