"""Synchronous SQLAlchemy database setup (PostgreSQL 16+ primary; SQLite allowed for tests)."""
from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL_OVERRIDE") or settings.DATABASE_URL


def is_postgres_url(url: str | None = None) -> bool:
    u = url or get_database_url()
    return u.startswith("postgresql") or u.startswith("postgres://")


def psycopg_conn_string(url: str | None = None) -> str:
    """Convert SQLAlchemy postgresql+psycopg:// URL to plain postgresql:// for psycopg/LangGraph."""
    u = url or get_database_url()
    return u.replace("postgresql+psycopg://", "postgresql://", 1)


def _create_engine(url: str):
    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}, "future": True}
    return create_engine(url, **kwargs)


DATABASE_URL = get_database_url()
engine = _create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def reconfigure_engine(url: str) -> None:
    """Allow tests to switch engine cleanly before creating tables."""
    global DATABASE_URL, engine, SessionLocal
    DATABASE_URL = url
    engine = _create_engine(url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all relational tables and LangGraph checkpoint tables (on PostgreSQL)."""
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    if is_postgres_url(DATABASE_URL):
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            with PostgresSaver.from_conn_string(psycopg_conn_string(DATABASE_URL)) as cp:
                cp.setup()
        except Exception as exc:
            # Log clearly without crashing table creation during offline checks
            print(f"[db] Warning: could not run PostgresSaver.setup(): {exc}")
