import os
from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, QueuePool

from app.core.config import settings


def build_engine(database_url: str, use_null_pool: bool = False) -> Engine:
    """Create a sync SQLAlchemy engine compatible with Supabase Supavisor/PgBouncer."""
    common_kwargs = {
        "pool_pre_ping": True,
        # Required for psycopg v3 when using PgBouncer / Supavisor transaction pooling.
        "connect_args": {"prepare_threshold": None},
    }
    if use_null_pool:
        return create_engine(database_url, poolclass=NullPool, **common_kwargs)

    return create_engine(
        database_url,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=10,
        pool_recycle=300,
        **common_kwargs,
    )


engine = build_engine(
    settings.normalized_database_url,
    use_null_pool=settings.DB_USE_NULL_POOL or bool(os.getenv("VERCEL")),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session]:
    """Yield a database session per request and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
