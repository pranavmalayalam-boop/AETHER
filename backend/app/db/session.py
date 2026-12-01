from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def resolve_database_url(configured_url: str | None = None) -> str:
    """Return configured PostgreSQL URL or a safe local SQLite development fallback."""
    url = (configured_url if configured_url is not None else get_settings().database_url).strip()
    if url:
        return url
    return "sqlite:///./aether_dev.db"


def create_db_engine(database_url: str | None = None) -> Engine:
    url = resolve_database_url(database_url)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, pool_pre_ping=True, connect_args=connect_args)


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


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
