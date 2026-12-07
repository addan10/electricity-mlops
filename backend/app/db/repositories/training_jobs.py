"""Training-job history repository (PostgreSQL / asyncpg).

One row per admin-triggered training run. The job row carries progress
and log lines so the UI can poll for status. The log is stored as a
JSONB array capped at MAX_LOG_LINES trailing entries.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


MAX_LOG_LINES = 200

_JOB_COLUMNS = (
    "id, user_id, region, model_name, hyperparameters, status, progress, "
    "message, log, metrics, created_at, started_at, completed_at"
)


def _row_to_doc(row) -> dict | None:
    if row is None:
        return None
    return {
        "_id": str(row["id"]),
        "user_id": str(row["user_id"]) if row["user_id"] else None,
        "region": row["region"],
        "model_name": row["model_name"],
        "hyperparameters": _as_json_dict(row["hyperparameters"]),
        "status": row["status"],
        "progress": float(row["progress"]),
        "message": row["message"],
        "log": _as_json_list(row["log"]),
        "metrics": _as_json_dict(row["metrics"]),
        "created_at": row["created_at"],
        "started_at": row["started_at"],
        "completed_at": row["completed_at"],
    }


async def create(
    pool: Any,
    *,
    user_id: str,
    region: str,
    model_name: str,
    hyperparameters: dict,
) -> str:
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO training_jobs (
                user_id, region, model_name, hyperparameters,
                status, progress, message, log, metrics, created_at
            )
            VALUES (
                CASE WHEN $1::text = '' THEN NULL ELSE $1::uuid END,
                $2, $3, $4::jsonb,
                'queued', 0.0, 'Queued', '[]'::jsonb, '{}'::jsonb,
                $5
            )
            RETURNING id
            """,
            user_id or "",
            region,
            model_name,
            json.dumps(hyperparameters or {}),
            now,
        )
    return str(row["id"])


async def update_progress(
    pool: Any,
    job_id: str,
    *,
    status: str | None = None,
    progress: float | None = None,
    message: str | None = None,
    append_log: str | None = None,
    metrics: dict | None = None,
) -> None:
    sets: list[str] = []
    args: list[Any] = [job_id]

    if status is not None:
        args.append(status)
        sets.append(f"status = ${len(args)}")
        if status == "running":
            args.append(datetime.now(timezone.utc))
            sets.append(f"started_at = ${len(args)}")
        if status in ("completed", "failed", "cancelled"):
            args.append(datetime.now(timezone.utc))
            sets.append(f"completed_at = ${len(args)}")

    if progress is not None:
        clamped = max(0.0, min(1.0, float(progress)))
        args.append(clamped)
        sets.append(f"progress = ${len(args)}")

    if message is not None:
        args.append(message)
        sets.append(f"message = ${len(args)}")

    if metrics is not None:
        args.append(json.dumps(metrics))
        sets.append(f"metrics = ${len(args)}::jsonb")

    if append_log is not None:
        # Append the new line and keep only the last MAX_LOG_LINES entries.
        # jsonb_build_array wraps the single new line; the slicing happens
        # at read time via the (jsonb || jsonb) concat below.
        args.append(json.dumps([append_log]))
        sets.append(
            # Keep the last MAX_LOG_LINES entries after appending.
            f"log = ("
            f"  SELECT COALESCE(jsonb_agg(elem), '[]'::jsonb)"
            f"    FROM ("
            f"      SELECT elem"
            f"        FROM jsonb_array_elements(log || ${len(args)}::jsonb)"
            f"             WITH ORDINALITY AS t(elem, ord)"
            f"       ORDER BY ord DESC"
            f"       LIMIT {MAX_LOG_LINES}"
            f"    ) s_desc"
            f")"
        )

    if not sets:
        return

    # When we appended a log line and slid the window, the aggregation
    # above produced newest-first; flip back to oldest-first for the UI.
    log_flip = ""
    if append_log is not None:
        log_flip = (
            ", log = ("
            "SELECT COALESCE(jsonb_agg(elem ORDER BY ord ASC), '[]'::jsonb) "
            "FROM jsonb_array_elements(log) WITH ORDINALITY AS t(elem, ord))"
        )

    sql = (
        f"UPDATE training_jobs SET {', '.join(sets)}{log_flip} "
        f"WHERE id = $1::uuid"
    )
    async with pool.acquire() as conn:
        try:
            await conn.execute(sql, *args)
        except Exception:
            return


async def find_by_id(pool: Any, job_id: str) -> dict | None:
    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(
                f"SELECT {_JOB_COLUMNS} FROM training_jobs WHERE id = $1::uuid",
                job_id,
            )
        except Exception:
            return None
    return _row_to_doc(row)


async def list_recent(pool: Any, *, limit: int = 25) -> list[dict]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"""
            SELECT {_JOB_COLUMNS}
              FROM training_jobs
             ORDER BY created_at DESC
             LIMIT $1
            """,
            limit,
        )
    return [_row_to_doc(r) for r in rows]  # type: ignore[misc]


async def has_running(pool: Any) -> bool:
    """True if any training job is currently queued or running. Used to
    stop two admins from triggering overlapping runs on the same box."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT 1 FROM training_jobs
             WHERE status IN ('queued', 'running')
             LIMIT 1
            """
        )
    return row is not None


async def ensure_indexes(pool: Any) -> None:
    """No-op; indexes live in 001_initial_schema.sql."""
    return None


# --- helpers ----------------------------------------------------------------


def _as_json_dict(value) -> dict:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _as_json_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except Exception:
            return []
        return parsed if isinstance(parsed, list) else []
    return []
