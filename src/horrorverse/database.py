"""SQLAlchemy connection utilities for the local PostgreSQL database."""
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from horrorverse.config import settings


def build_engine() -> Engine:
    return create_engine(settings.database_url, pool_pre_ping=True)


engine = build_engine()


def check_database_connection() -> bool:
    """Return True when PostgreSQL accepts a simple query."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
