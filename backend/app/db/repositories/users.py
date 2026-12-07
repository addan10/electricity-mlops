"""User repository (PostgreSQL / asyncpg).

Rows are returned as plain dicts shaped like the former MongoDB documents,
with the Postgres `id` column surfaced as `_id` (string). Service code
reads these dicts via `doc["_id"]`, `doc["email"]`, etc. and was written
against the Mongo shape; this repository keeps that contract.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


_USER_COLUMNS = (
    "id, email, password_hash, role, status, "
    "is_email_verified, email_verified_at, last_login_at, "
    "password_changed_at, created_at, updated_at"
)


def _row_to_doc(row) -> dict | None:
    """Convert an asyncpg Record to the dict shape the service layer expects."""
    if row is None:
        return None
    return {
        "_id": str(row["id"]),
        "email": row["email"],
        "password_hash": row["password_hash"],
        "role": row["role"],
        "status": row["status"],
        "is_email_verified": bool(row["is_email_verified"]),
        "email_verified_at": row["email_verified_at"],
        "last_login_at": row["last_login_at"],
        "password_changed_at": row["password_changed_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


async def find_by_email(pool: Any, email: str) -> dict | None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"SELECT {_USER_COLUMNS} FROM users WHERE email = $1",
            email.lower(),
        )
    return _row_to_doc(row)


async def find_by_id(pool: Any, user_id: str) -> dict | None:
    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(
                f"SELECT {_USER_COLUMNS} FROM users WHERE id = $1::uuid",
                user_id,
            )
        except Exception:
            return None
    return _row_to_doc(row)


async def exists_by_email(pool: Any, email: str) -> bool:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT 1 FROM users WHERE email = $1 LIMIT 1", email.lower()
        )
    return row is not None


async def create(
    pool: Any,
    *,
    email: str,
    password_hash: str,
    role: str = "user",
) -> dict:
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"""
            INSERT INTO users (email, password_hash, role, status,
                               created_at, updated_at)
            VALUES ($1, $2, $3, 'active', $4, $4)
            RETURNING {_USER_COLUMNS}
            """,
            email.lower(),
            password_hash,
            role,
            now,
        )
    return _row_to_doc(row)  # type: ignore[return-value]


async def list_all(
    pool: Any, *, limit: int = 100, offset: int = 0
) -> list[dict]:
    """Return newest users first (for admin listing)."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"""
            SELECT {_USER_COLUMNS}
              FROM users
             ORDER BY created_at DESC
             LIMIT $1 OFFSET $2
            """,
            limit, offset,
        )
    return [_row_to_doc(r) for r in rows]  # type: ignore[misc]


async def count_all(pool: Any) -> int:
    async with pool.acquire() as conn:
        return int(await conn.fetchval("SELECT COUNT(*) FROM users"))


async def _update_field(
    pool: Any, user_id: str, field: str, value: str
) -> dict | None:
    """Set one top-level field + updated_at; return the fresh document."""
    allowed = {"status", "role"}
    if field not in allowed:
        raise ValueError(f"field not allowed: {field}")
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(
                f"""
                UPDATE users
                   SET {field} = $2, updated_at = $3
                 WHERE id = $1::uuid
             RETURNING {_USER_COLUMNS}
                """,
                user_id, value, now,
            )
        except Exception:
            return None
    return _row_to_doc(row)


async def update_status(
    pool: Any, user_id: str, status: str
) -> dict | None:
    """status should be 'active' or 'inactive'."""
    return await _update_field(pool, user_id, "status", status)


async def update_role(
    pool: Any, user_id: str, role: str
) -> dict | None:
    """role should be 'user' or 'admin'."""
    return await _update_field(pool, user_id, "role", role)


async def mark_email_verified(pool: Any, user_id: str) -> bool:
    """Flip `is_email_verified` to True. Idempotent: calling this on an
    already-verified user still returns True so the service layer can
    treat a reused token as a no-op success if it chooses to."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE users
                   SET is_email_verified = TRUE,
                       email_verified_at = $2,
                       updated_at = $2
                 WHERE id = $1::uuid
                """,
                user_id, now,
            )
        except Exception:
            return False
    return result.endswith(" 1")


async def touch_last_login(pool: Any, user_id: str) -> None:
    """Called after a successful authentication (guide section 5).
    Fire-and-forget: failures should never block a login."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            await conn.execute(
                """
                UPDATE users
                   SET last_login_at = $2, updated_at = $2
                 WHERE id = $1::uuid
                """,
                user_id, now,
            )
        except Exception:
            return


async def update_password_hash(
    pool: Any, user_id: str, password_hash: str
) -> bool:
    """Replace the stored password hash and bump `password_changed_at`.

    Returns True when a row was updated, False when the id is invalid
    or no row matched.
    """
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                """
                UPDATE users
                   SET password_hash = $2,
                       password_changed_at = $3,
                       updated_at = $3
                 WHERE id = $1::uuid
                """,
                user_id, password_hash, now,
            )
        except Exception:
            return False
    return result.endswith(" 1")


async def count_by_role(pool: Any, role: str) -> int:
    async with pool.acquire() as conn:
        return int(
            await conn.fetchval("SELECT COUNT(*) FROM users WHERE role = $1", role)
        )


async def count_by_status(pool: Any, status: str) -> int:
    async with pool.acquire() as conn:
        return int(
            await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE status = $1", status
            )
        )


async def group_by_status(pool: Any) -> list[dict]:
    """Return [{status, count}, ...] sorted by count desc."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT COALESCE(status, 'unknown') AS status, COUNT(*)::bigint AS count
              FROM users
             GROUP BY status
             ORDER BY count DESC
            """
        )
    return [{"status": r["status"], "count": int(r["count"])} for r in rows]


async def find_many_by_ids(pool: Any, ids: list[str]) -> dict:
    """Return {id_str: email} for the ids this function can resolve."""
    if not ids:
        return {}
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(
                "SELECT id, email FROM users WHERE id = ANY($1::uuid[])",
                ids,
            )
        except Exception:
            return {}
    return {str(r["id"]): r["email"] for r in rows}


async def delete_by_id(pool: Any, user_id: str) -> bool:
    """Hard-delete the user and let FK cascades (sessions, reset tokens,
    verification tokens) do the rest. Returns True when a row was
    deleted, False when the id is unknown or malformed."""
    async with pool.acquire() as conn:
        try:
            result = await conn.execute(
                "DELETE FROM users WHERE id = $1::uuid", user_id
            )
        except Exception:
            return False
    return result.endswith(" 1")


async def ensure_indexes(pool: Any) -> None:
    """No-op on Postgres: indexes are declared in 001_initial_schema.sql.

    Kept so the lifespan code can call it uniformly across every repo.
    """
    return None
