"""Hourly observations repository (PostgreSQL / asyncpg).

One row per region + timestamp. Upserts use ON CONFLICT on the composite
primary key (region, timestamp_utc) and preserve first-seen
`created_at` while refreshing the other fields.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


async def upsert_many(
    pool: Any,
    *,
    region: str,
    records: list[dict],
) -> dict:
    """Bulk upsert hourly records for a region.

    Each record must have keys:
        timestamp_utc (datetime), demand_mw, t2m, t2mdew, t2mwet,
        qv2m, rh2m, prectotcorr.

    Returns a summary dict with inserted/updated counts, total rows for
    the region, and the latest timestamp_utc.
    """
    if not records:
        return {
            "inserted_count": 0,
            "updated_count": 0,
            "total_records": 0,
            "latest_timestamp_utc": None,
        }

    now = datetime.now(timezone.utc)
    rows: list[tuple] = [
        (
            region,
            r["timestamp_utc"],
            float(r["demand_mw"]),
            float(r["t2m"]),
            float(r["t2mdew"]),
            float(r["t2mwet"]),
            float(r["qv2m"]),
            float(r["rh2m"]),
            float(r["prectotcorr"]),
            now,
            now,
            "ingestion",
        )
        for r in records
    ]

    upsert_sql = """
        INSERT INTO observations
            (region, timestamp_utc, demand_mw,
             t2m, t2mdew, t2mwet, qv2m, rh2m, prectotcorr,
             created_at, updated_at, source)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
        ON CONFLICT (region, timestamp_utc)
        DO UPDATE SET
            demand_mw = EXCLUDED.demand_mw,
            t2m = EXCLUDED.t2m,
            t2mdew = EXCLUDED.t2mdew,
            t2mwet = EXCLUDED.t2mwet,
            qv2m = EXCLUDED.qv2m,
            rh2m = EXCLUDED.rh2m,
            prectotcorr = EXCLUDED.prectotcorr,
            updated_at = EXCLUDED.updated_at
    """

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.executemany(upsert_sql, rows)

        total = int(
            await conn.fetchval(
                "SELECT COUNT(*) FROM observations WHERE region = $1", region
            )
        )
        latest = await conn.fetchval(
            "SELECT MAX(timestamp_utc) FROM observations WHERE region = $1",
            region,
        )

    # asyncpg's executemany doesn't report per-row insert-vs-update, so
    # the caller sees the whole batch as updated_count (it's used for
    # human-readable logs only).
    return {
        "inserted_count": 0,
        "updated_count": len(records),
        "total_records": total,
        "latest_timestamp_utc": latest,
    }


async def list_by_region(
    pool: Any,
    region: str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int | None = None,
) -> list[dict]:
    """Return observations for a region, oldest first."""
    conditions = ["region = $1"]
    args: list[Any] = [region]
    if start is not None:
        args.append(start)
        conditions.append(f"timestamp_utc >= ${len(args)}")
    if end is not None:
        args.append(end)
        conditions.append(f"timestamp_utc <= ${len(args)}")

    sql = f"""
        SELECT region, timestamp_utc, demand_mw,
               t2m, t2mdew, t2mwet, qv2m, rh2m, prectotcorr
          FROM observations
         WHERE {' AND '.join(conditions)}
         ORDER BY timestamp_utc ASC
    """
    if limit is not None:
        args.append(limit)
        sql += f" LIMIT ${len(args)}"

    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, *args)
    return [dict(r) for r in rows]


async def list_recent_by_region(
    pool: Any,
    region: str,
    *,
    limit: int,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[dict]:
    """Newest `limit` hourly rows for a region, returned oldest-first.

    The ORDER BY ... DESC LIMIT n runs server-side so we transfer only the
    rows we need. list_by_region() streams the whole region (50k+ rows for
    a 6-year series), which is several seconds over a cross-region link.
    """
    conditions = ["region = $1"]
    args: list[Any] = [region]
    if start is not None:
        args.append(start)
        conditions.append(f"timestamp_utc >= ${len(args)}")
    if end is not None:
        args.append(end)
        conditions.append(f"timestamp_utc <= ${len(args)}")
    args.append(limit)

    sql = f"""
        SELECT region, timestamp_utc, demand_mw,
               t2m, t2mdew, t2mwet, qv2m, rh2m, prectotcorr
          FROM observations
         WHERE {' AND '.join(conditions)}
         ORDER BY timestamp_utc DESC
         LIMIT ${len(args)}
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, *args)
    # Reverse so callers still get chronological order.
    return [dict(r) for r in reversed(rows)]


async def aggregate_daily_by_region(
    pool: Any,
    region: str,
    *,
    limit: int,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[dict]:
    """Newest `limit` day-mean rows for a region, oldest-first.

    Averaging in SQL keeps a 400-day window at 400 rows on the wire
    instead of ~9,600 hourly rows.
    """
    conditions = ["region = $1"]
    args: list[Any] = [region]
    if start is not None:
        args.append(start)
        conditions.append(f"timestamp_utc >= ${len(args)}")
    if end is not None:
        args.append(end)
        conditions.append(f"timestamp_utc <= ${len(args)}")
    args.append(limit)

    sql = f"""
        SELECT day AS timestamp_utc, demand_mw,
               t2m, t2mdew, t2mwet, qv2m, rh2m, prectotcorr
          FROM (
            SELECT date_trunc('day', timestamp_utc) AS day,
                   AVG(demand_mw)::float8   AS demand_mw,
                   AVG(t2m)::float8         AS t2m,
                   AVG(t2mdew)::float8      AS t2mdew,
                   AVG(t2mwet)::float8      AS t2mwet,
                   AVG(qv2m)::float8        AS qv2m,
                   AVG(rh2m)::float8        AS rh2m,
                   AVG(prectotcorr)::float8 AS prectotcorr
              FROM observations
             WHERE {' AND '.join(conditions)}
             GROUP BY day
             ORDER BY day DESC
             LIMIT ${len(args)}
          ) recent
         ORDER BY timestamp_utc ASC
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, *args)
    return [dict(r) for r in rows]


async def ensure_indexes(pool: Any) -> None:
    """No-op; the composite PK (region, timestamp_utc) lives in
    001_initial_schema.sql."""
    return None
