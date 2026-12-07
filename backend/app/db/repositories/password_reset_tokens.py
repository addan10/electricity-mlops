"""Password reset tokens (PostgreSQL / asyncpg).

One row per outstanding reset request. The raw token that was emailed
to the user is NEVER stored - only its SHA-256 hash - so a DB leak
cannot be replayed to seize an account (guide section 6).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


_TOKEN_COLUMNS = "id, user_id, token_hash, created_at, expires_at, used_at"


def _row_to_doc(row) -> dict | None:
    if row is None:
        return None
    return {
        "_id": str(row["id"]),
        "user_id": str(row["user_id"]),
        "token_hash": row["token_hash"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "used_at": row["used_at"],
    }


async def create(
    pool: Any,
    *,
    user_id: str,
    token_hash: str,
    expires_at: datetime,
) -> str:
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO password_reset_tokens
                (user_id, token_hash, created_at, expires_at)
            VALUES ($1::uuid, $2, $3, $4)
            RETURNING id
            """,
            user_id, token_hash, now, expires_at,
        )
    return str(row["id"])


async def find_active_by_hash(
    pool: Any, token_hash: str
) -> dict | None:
    """Return the row ONLY if the token is unused and not yet expired."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"""
            SELECT {_TOKEN_COLUMNS}
              FROM password_reset_tokens
             WHERE token_hash = $1
               AND used_at IS NULL
               AND expires_at > NOW()
            """,
            token_hash,
        )
    return _row_to_doc(row)


async def mark_used(pool: Any, token_id: str) -> bool:
    """Flip used_at. Returns True if it flipped (i.e. was active)."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE password_reset_tokens
                   SET used_at = $2
                 WHERE id = $1::uuid AND used_at IS NULL
                """,
                token_id, now,
            )
        except Exception:
            return False
    return result.endswith(" 1")


async def revoke_all_for_user(pool: Any, user_id: str) -> int:
    """Invalidate every outstanding reset token for this user.

    Called when a new reset is requested (so only the newest token is
    usable) and after a successful reset (defense in depth)."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE password_reset_tokens
                   SET used_at = $2
                 WHERE user_id = $1::uuid AND used_at IS NULL
                """,
                user_id, now,
            )
        except Exception:
            return 0
    try:
        return int(result.rsplit(" ", 1)[-1])
    except Exception:
        return 0


async def ensure_indexes(pool: Any) -> None:
    """No-op; indexes live in 001_initial_schema.sql."""
    return None
