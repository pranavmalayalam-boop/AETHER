import os
from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base


def resolve_database_url(configured_url: str | None = None) -> str:
    """Return configured PostgreSQL URL or a safe SQLite fallback for local dev / ephemeral Vercel demo."""
    url = (configured_url if configured_url is not None else get_settings().database_url).strip()
    if url:
        return url
    # Vercel serverless filesystem is read-only outside /tmp; /tmp SQLite is ephemeral/demo-only
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/aether_demo.db"
    return "sqlite:///./aether_dev.db"


def create_db_engine(database_url: str | None = None) -> Engine:
    url = resolve_database_url(database_url)
    is_sqlite = url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db_schema(target_engine: Engine | None = None) -> None:
    """Ensure tables exist when running in local SQLite dev/test mode."""
    Base.metadata.create_all(bind=target_engine or engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connectivity(target_engine: Engine | None = None) -> dict[str, str | bool]:
    """Run a lightweight connectivity check without crashing startup if DB is unconfigured."""
    eng = target_engine or engine
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"connected": True, "dialect": eng.dialect.name}
    except Exception as exc:
        return {"connected": False, "dialect": eng.dialect.name, "error": str(exc)}
