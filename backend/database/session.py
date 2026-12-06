"""
SQLAlchemy engine, session factory, and declarative base.
Supports PostgreSQL in production and SQLite in local development.
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.core.config import settings


def normalize_database_url(db_url: str) -> str:
    """
    Normalize PostgreSQL URLs to explicitly use the Psycopg 3 driver (`postgresql+psycopg`)
    while preserving SQLite URLs for local development.
    """
    if db_url.startswith("postgres://"):
        return "postgresql+psycopg://" + db_url[len("postgres://"):]
    if db_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + db_url[len("postgresql://"):]
    if db_url.startswith("postgresql+psycopg2://"):
        return "postgresql+psycopg://" + db_url[len("postgresql+psycopg2://"):]
    return db_url


def _build_engine():
    db_url = normalize_database_url(settings.DATABASE_URL)
    connect_args = {}
    if db_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    engine_obj = create_engine(
        db_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )

    # Enable SQLite foreign key constraints explicitly
    if db_url.startswith("sqlite"):
        @event.listens_for(engine_obj, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine_obj


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency yielding a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

