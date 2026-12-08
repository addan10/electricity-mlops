"""PostgreSQL / Supabase connection pool, opened + closed by the FastAPI lifespan.

Rules:
  - If DATABASE_URL is empty, we skip Postgres entirely and log a warning.
  - If DATABASE_URL is set but the server is unreachable, we log and continue
    without Postgres (so the forecast endpoint still works on CSV).
  - Callers use get_db() to fetch the active asyncpg Pool. Call
    is_connected() first if the database might not be available.

The public API is intentionally the same shape as the old `backend.app.db.mongo`
module (`connect` / `disconnect` / `is_connected` / `get_db`), so the service
layer and repositories keep the same pattern:

    db = get_db()
    row = await repo.find_by_email(db, email)

Here `db` is an asyncpg Pool rather than a Mongo database handle; every repo
function does `async with db.acquire() as conn` internally.
"""

from __future__ import annotations

import logging

from backend.app.core.settings import get_settings


logger = logging.getLogger(__name__)


class PgState:
    """Process-wide holder for the asyncpg Pool."""
    pool = None  # type: ignore[assignment]


async def connect() -> bool:
    """Try to open a pool against DATABASE_URL. Return True if connected."""
    settings = get_settings()

    if not settings.DATABASE_URL:
        logger.info("DATABASE_URL not set - running without PostgreSQL")
        return False

    try:
        import asyncpg
    except ImportError:
        logger.warning("asyncpg is not installed - running without PostgreSQL")
        return False

    try:
        pool = await asyncpg.create_pool(
            dsn=settings.DATABASE_URL,
            # Pre-open a handful of connections at startup. Opening one
            # lazily costs a TLS handshake to the database region
            # (~200-400 ms from here), which serialises the concurrent
            # queries in admin analytics on their first run.
            min_size=5,
            max_size=10,
            # Supabase sits behind pgbouncer in transaction mode on the
            # pooled port (6543). Disable server-side prepared-statement
            # caching so connections from different requests don't clash.
            statement_cache_size=0,
            command_timeout=30,
        )
        # Smoke-test one acquire + query so we fail fast on bad creds.
        async with pool.acquire() as conn:
            await conn.execute("SELECT 1")
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "PostgreSQL connection failed: %s - continuing without it", exc
        )
        return False

    PgState.pool = pool
    logger.info("PostgreSQL connected (pool opened)")
    return True


async def disconnect() -> None:
    """Close the asyncpg pool if it was opened."""
    if PgState.pool is not None:
        try:
            await PgState.pool.close()
        finally:
            PgState.pool = None
            logger.info("PostgreSQL disconnected")


def is_connected() -> bool:
    """True when the pool is active for this process."""
    return PgState.pool is not None


def get_db():
    """Return the active asyncpg Pool, or raise if Postgres is off.

    The name mirrors the old Mongo helper so service-layer code stays
    unchanged. Repositories acquire a connection from the pool when
    they need one.
    """
    if PgState.pool is None:
        raise RuntimeError("PostgreSQL is not connected")
    return PgState.pool
