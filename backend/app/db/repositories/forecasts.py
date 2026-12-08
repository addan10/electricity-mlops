"""Forecast-run history repository (PostgreSQL / asyncpg).

One row per /forecast call. The full ForecastResponse is stored in the
JSONB `payload` column so the UI can replay it later on the Reports page.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any


_META_COLUMNS = (
    "id, user_id, region, horizon_hours, model_version, "
    "first_timestamp_utc, created_at"
)


def _meta_row(row) -> dict:
    return {
        "_id": str(row["id"]),
        "user_id": str(row["user_id"]) if row["user_id"] else None,
        "region": row["region"],
        "horizon_hours": int(row["horizon_hours"]),
        "model_version": row["model_version"],
        "first_timestamp_utc": row["first_timestamp_utc"],
        "created_at": row["created_at"],
    }


async def save(
    pool: Any,
    *,
    user_id: str | None,
    region: str,
    horizon_hours: int,
    model_version: str,
    forecast_payload: dict,
) -> str:
    """Insert one forecast record. Returns the row id as a string."""
    points = forecast_payload.get("forecast") or []
    first_ts_raw = points[0].get("timestamp_utc") if points else None
    first_ts: datetime | None
    if isinstance(first_ts_raw, datetime):
        first_ts = first_ts_raw
    else:
        first_ts = None

    now = datetime.now(timezone.utc)
    payload_json = json.dumps(forecast_payload, default=_json_default)

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO forecasts (user_id, region, horizon_hours,
                                   model_version, first_timestamp_utc,
                                   payload, created_at)
            VALUES (
                CASE WHEN $1::text = '' THEN NULL ELSE $1::uuid END,
                $2, $3, $4, $5, $6::jsonb, $7
            )
            RETURNING id
            """,
            user_id or "",
            region,
            horizon_hours,
            model_version,
            first_ts,
            payload_json,
            now,
        )
    return str(row["id"])


async def list_recent(
    pool: Any,
    *,
    region: str | None = None,
    user_id: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """Newest forecasts first. Filters by region / user_id when provided.

    Joins the owning user so an admin listing can show who ran each
    forecast without a second round-trip per row.
    """
    conditions: list[str] = []
    args: list[Any] = []
    if region is not None:
        args.append(region)
        conditions.append(f"f.region = ${len(args)}")
    if user_id is not None:
        args.append(user_id)
        conditions.append(f"f.user_id = ${len(args)}::uuid")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    args.append(limit)
    limit_param = f"${len(args)}"

    sql = f"""
        SELECT f.id, f.user_id, f.region, f.horizon_hours,
               f.model_version, f.first_timestamp_utc, f.created_at,
               u.email AS user_email
          FROM forecasts f
          LEFT JOIN users u ON u.id = f.user_id
        {where}
         ORDER BY f.created_at DESC
         LIMIT {limit_param}
    """

    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(sql, *args)
        except Exception:
            return []

    out: list[dict] = []
    for r in rows:
        out.append(
            {
                "id": str(r["id"]),
                "region": r["region"] or "",
                "horizon_hours": int(r["horizon_hours"]),
                "model_version": r["model_version"] or "",
                "created_at": r["created_at"],
                "first_timestamp_utc": r["first_timestamp_utc"],
                "user_id": str(r["user_id"]) if r["user_id"] else None,
                "user_email": r["user_email"],
            }
        )
    return out


async def find_by_id(
    pool: Any, forecast_id: str, *, user_id: str | None = None
) -> dict | None:
    """Return the full forecast row including the stored payload.

    `user_id` scopes the lookup: non-admin callers should pass their own
    id so they cannot read someone else's saved forecast by guessing a
    row id. Admin routes pass None to skip the ownership check.
    """
    args: list[Any] = [forecast_id]
    sql = f"""
        SELECT {_META_COLUMNS}, payload
          FROM forecasts
         WHERE id = $1::uuid
    """
    if user_id is not None:
        args.append(user_id)
        sql += f" AND user_id = ${len(args)}::uuid"

    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(sql, *args)
        except Exception:
            return None
    if row is None:
        return None

    payload = row["payload"]
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            payload = {}

    doc = _meta_row(row)
    doc["payload"] = payload or {}
    return doc


async def count_total(pool: Any) -> int:
    async with pool.acquire() as conn:
        return int(await conn.fetchval("SELECT COUNT(*) FROM forecasts"))


async def count_since(pool: Any, since: datetime) -> int:
    async with pool.acquire() as conn:
        return int(
            await conn.fetchval(
                "SELECT COUNT(*) FROM forecasts WHERE created_at >= $1", since
            )
        )


async def group_by_region(pool: Any) -> list[dict]:
    """Return [{region, count}, ...] sorted by count desc."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT COALESCE(region, 'unknown') AS region,
                   COUNT(*)::bigint AS count
              FROM forecasts
             GROUP BY region
             ORDER BY count DESC
            """
        )
    return [{"region": r["region"], "count": int(r["count"])} for r in rows]


async def group_by_day(pool: Any, days: int = 14) -> list[dict]:
    """Return [{day: 'YYYY-MM-DD', count: n}, ...] for the last `days` days.

    Every day in the window is present, including days with no runs. A
    chart fed only the non-empty days renders a single dot (or nothing)
    when activity is sparse; a zero-filled series draws a proper line
    and makes the gaps readable.
    """
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days - 1)
    start_day = start.replace(hour=0, minute=0, second=0, microsecond=0)

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT to_char(date_trunc('day', created_at AT TIME ZONE 'UTC'),
                           'YYYY-MM-DD') AS day,
                   COUNT(*)::bigint AS count
              FROM forecasts
             WHERE created_at >= $1
             GROUP BY day
             ORDER BY day ASC
            """,
            start_day,
        )

    counts = {r["day"]: int(r["count"]) for r in rows}
    out: list[dict] = []
    for i in range(days):
        day = (start_day + timedelta(days=i)).strftime("%Y-%m-%d")
        out.append({"day": day, "count": counts.get(day, 0)})
    return out


async def list_recent_events(pool: Any, limit: int = 15) -> list[dict]:
    """Return newest forecast rows with just the fields analytics needs."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"""
            SELECT {_META_COLUMNS}
              FROM forecasts
             ORDER BY created_at DESC
             LIMIT $1
            """,
            limit,
        )
    return [_meta_row(r) for r in rows]


async def group_by_user(pool: Any, limit: int = 20) -> list[dict]:
    """Per-user forecast activity: count, last run, favourite region.

    Returned fields: user_id, count, last_run_at, regions (distinct list).
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT user_id,
                   COUNT(*)::bigint AS count,
                   MAX(created_at) AS last_run_at,
                   array_agg(DISTINCT region) FILTER (WHERE region IS NOT NULL)
                       AS regions
              FROM forecasts
             WHERE user_id IS NOT NULL
             GROUP BY user_id
             ORDER BY count DESC, last_run_at DESC
             LIMIT $1
            """,
            limit,
        )
    out: list[dict] = []
    for r in rows:
        out.append(
            {
                "user_id": str(r["user_id"]) if r["user_id"] else None,
                "count": int(r["count"]),
                "last_run_at": r["last_run_at"],
                "regions": [x for x in (r["regions"] or []) if x],
            }
        )
    return out


async def count_by_user(pool: Any, user_id: str) -> int:
    async with pool.acquire() as conn:
        try:
            return int(
                await conn.fetchval(
                    "SELECT COUNT(*) FROM forecasts WHERE user_id = $1::uuid",
                    user_id,
                )
            )
        except Exception:
            return 0


async def group_by_region_for_user(pool: Any, user_id: str) -> list[dict]:
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(
                """
                SELECT COALESCE(region, 'unknown') AS region,
                       COUNT(*)::bigint AS count
                  FROM forecasts
                 WHERE user_id = $1::uuid
                 GROUP BY region
                 ORDER BY count DESC
                """,
                user_id,
            )
        except Exception:
            return []
    return [{"region": r["region"], "count": int(r["count"])} for r in rows]


async def ensure_indexes(pool: Any) -> None:
    """No-op; indexes live in 001_initial_schema.sql."""
    return None


# --- helpers ----------------------------------------------------------------


def _json_default(obj):
    """datetime -> ISO string for json.dumps(default=...)."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"not JSON serializable: {type(obj).__name__}")
