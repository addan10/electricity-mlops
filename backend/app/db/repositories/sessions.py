"""Refresh-token sessions (PostgreSQL / asyncpg).

Stores one row per active refresh token. The raw refresh token is never
stored - only its SHA-256 hash - so a DB leak cannot forge tokens.

Rows are returned as dicts shaped like the former Mongo documents so the
service layer keeps its existing `row["_id"]`, `row["user_id"]` access.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


_SESSION_COLUMNS = (
    "id, user_id, refresh_token_hash, user_agent, ip, "
    "created_at, expires_at, revoked_at"
)


def _row_to_doc(row) -> dict | None:
    if row is None:
        return None
    return {
        "_id": str(row["id"]),
        "user_id": str(row["user_id"]),
        "refresh_token_hash": row["refresh_token_hash"],
        "user_agent": row["user_agent"],
        "ip": row["ip"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "revoked_at": row["revoked_at"],
    }


async def create_pending(
    pool: Any,
    *,
    user_id: str,
    expires_at: datetime,
    user_agent: str | None = None,
    ip: str | None = None,
) -> str:
    """Insert a session row with an empty token hash. Returns the id."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO sessions (user_id, refresh_token_hash,
                                  user_agent, ip, created_at, expires_at)
            VALUES ($1::uuid, '', $2, $3, $4, $5)
            RETURNING id
            """,
            user_id, user_agent, ip, now, expires_at,
        )
    return str(row["id"])


async def set_token_hash(
    pool: Any, session_id: str, refresh_token_hash: str
) -> None:
    async with pool.acquire() as conn:
        try:
            await conn.execute(
                "UPDATE sessions SET refresh_token_hash = $2 WHERE id = $1::uuid",
                session_id, refresh_token_hash,
            )
        except Exception:
            return


async def get_active(
    pool: Any, session_id: str, refresh_token_hash: str
) -> dict | None:
    """Return the session only if it's active (not revoked, not expired)."""
    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(
                f"""
                SELECT {_SESSION_COLUMNS}
                  FROM sessions
                 WHERE id = $1::uuid
                   AND refresh_token_hash = $2
                   AND revoked_at IS NULL
                   AND expires_at > NOW()
                """,
                session_id, refresh_token_hash,
            )
        except Exception:
            return None
    return _row_to_doc(row)


async def revoke(pool: Any, session_id: str) -> None:
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            await conn.execute(
                """
                UPDATE sessions
                   SET revoked_at = $2
                 WHERE id = $1::uuid AND revoked_at IS NULL
                """,
                session_id, now,
            )
        except Exception:
            return


async def revoke_all_for_user(pool: Any, user_id: str) -> int:
    """Revoke every active session owned by this user. Returns the number
    of sessions actually revoked by this call."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE sessions
                   SET revoked_at = $2
                 WHERE user_id = $1::uuid AND revoked_at IS NULL
                """,
                user_id, now,
            )
        except Exception:
            return 0
    return _tag_count(result)


async def revoke_all_except(
    pool: Any, user_id: str, keep_session_id: str
) -> int:
    """Revoke every active session owned by this user EXCEPT the one
    whose id is `keep_session_id`. Used after a password change: all
    other devices are kicked out while the caller stays signed in."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE sessions
                   SET revoked_at = $2
                 WHERE user_id = $1::uuid
                   AND revoked_at IS NULL
                   AND id <> $3::uuid
                """,
                user_id, now, keep_session_id,
            )
        except Exception:
            return 0
    return _tag_count(result)


async def revoke_for_user(
    pool: Any, user_id: str, session_id: str
) -> bool:
    """Revoke a specific session only if it belongs to this user.

    Scoping by user_id is the critical guard: without it any logged-in
    user could revoke someone else's session by guessing session ids.
    Returns True when a row was flipped from active to revoked.
    """
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE sessions
                   SET revoked_at = $3
                 WHERE id = $2::uuid
                   AND user_id = $1::uuid
                   AND revoked_at IS NULL
                """,
                user_id, session_id, now,
            )
        except Exception:
            return False
    return result.endswith(" 1")


async def list_active_for_user(pool: Any, user_id: str) -> list[dict]:
    """All active (not revoked, not expired) sessions for this user,
    newest first. Used by GET /auth/sessions. The refresh_token_hash
    field is omitted because it is as sensitive as the raw token."""
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(
                """
                SELECT id, user_id, user_agent, ip,
                       created_at, expires_at, revoked_at
                  FROM sessions
                 WHERE user_id = $1::uuid
                   AND revoked_at IS NULL
                   AND expires_at > NOW()
                 ORDER BY created_at DESC
                """,
                user_id,
            )
        except Exception:
            return []
    return [
        {
            "_id": str(r["id"]),
            "user_id": str(r["user_id"]),
            "user_agent": r["user_agent"],
            "ip": r["ip"],
            "created_at": r["created_at"],
            "expires_at": r["expires_at"],
            "revoked_at": r["revoked_at"],
        }
        for r in rows
    ]


async def count_active(pool: Any) -> int:
    """Total active sessions across every user, right now."""
    async with pool.acquire() as conn:
        return int(
            await conn.fetchval(
                """
                SELECT COUNT(*) FROM sessions
                 WHERE revoked_at IS NULL AND expires_at > NOW()
                """
            )
        )


async def ensure_indexes(pool: Any) -> None:
    """No-op; indexes live in 001_initial_schema.sql."""
    return None


# --- helpers ----------------------------------------------------------------


def _tag_count(command_tag: str) -> int:
    """asyncpg returns command tags like 'UPDATE 3'. Extract the count."""
    try:
        return int(command_tag.rsplit(" ", 1)[-1])
    except Exception:
        return 0
