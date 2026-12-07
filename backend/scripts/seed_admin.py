"""Admin seed CLI (PostgreSQL / Supabase).

Reads ADMIN_EMAIL and ADMIN_PASSWORD from the environment (or the .env
file at the project root) and either:
  - creates a new admin account, or
  - promotes an existing user with that email to role="admin" and resets
    their password to the provided one.

Run from the project root:
    python -m backend.scripts.seed_admin

Required env vars:
    DATABASE_URL
    ADMIN_EMAIL
    ADMIN_PASSWORD   (at least 10 chars, 1 letter, 1 digit)
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from datetime import datetime, timezone


def _load_env() -> None:
    """Best-effort .env loader; silently skipped if python-dotenv is missing."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    try:
        from backend.app.core.settings import PROJECT_ROOT
        load_dotenv(PROJECT_ROOT / ".env", override=False)
    except Exception:
        load_dotenv(override=False)


def _check_password_strength(password: str) -> str | None:
    """Return an error message or None if the password is strong enough."""
    if len(password) < 10:
        return "ADMIN_PASSWORD must be at least 10 characters."
    if not re.search(r"[A-Za-z]", password):
        return "ADMIN_PASSWORD must contain at least one letter."
    if not re.search(r"\d", password):
        return "ADMIN_PASSWORD must contain at least one digit."
    return None


async def _main() -> int:
    _load_env()

    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "").strip()

    if not email or not password:
        print(
            "ERROR: Set ADMIN_EMAIL and ADMIN_PASSWORD in the environment or .env.",
            file=sys.stderr,
        )
        return 2

    pw_error = _check_password_strength(password)
    if pw_error:
        print(f"ERROR: {pw_error}", file=sys.stderr)
        return 2

    from backend.app.core.security import hash_password
    from backend.app.core.settings import get_settings
    from backend.app.db.postgres import connect, disconnect, get_db
    from backend.app.db.repositories import users as users_repo

    settings = get_settings()
    if not settings.DATABASE_URL:
        print("ERROR: DATABASE_URL is not set.", file=sys.stderr)
        return 2

    connected = await connect()
    if not connected:
        print(
            "ERROR: Could not connect to PostgreSQL. Check DATABASE_URL.",
            file=sys.stderr,
        )
        return 2

    try:
        db = get_db()
        hashed = hash_password(password)
        now = datetime.now(timezone.utc)

        existing = await users_repo.find_by_email(db, email)

        if existing is None:
            user = await users_repo.create(
                db, email=email, password_hash=hashed, role="admin"
            )
            print(f"Created admin: {email} (id={user['_id']})")
        else:
            async with db.acquire() as conn:
                await conn.execute(
                    """
                    UPDATE users
                       SET role = 'admin',
                           password_hash = $2,
                           status = 'active',
                           updated_at = $3
                     WHERE id = $1::uuid
                    """,
                    existing["_id"], hashed, now,
                )
            print(f"Promoted existing user to admin: {email} (id={existing['_id']})")
        return 0
    finally:
        await disconnect()


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
