"""Admin service: user listing, status + role updates, system info.

Safety rules:
  - An admin cannot demote themselves (prevents a last-admin lockout).
  - An admin cannot deactivate themselves (same reason).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from backend.app.core.errors import AppError
from backend.app.core.settings import get_settings
from backend.app.db.postgres import get_db, is_connected
from backend.app.db.repositories import (
    forecasts as forecasts_repo,
    sessions as sessions_repo,
    users as users_repo,
)
from backend.app.schemas.admin import (
    AdminAnalyticsResponse,
    AnalyticsEvent,
    AnalyticsTotals,
    CustomerActivity,
    DayCount,
    RegionCount,
    StatusCount,
    SystemInfoResponse,
    UserListResponse,
)
from backend.app.schemas.auth import UserPublic
from backend.app.services.auth_service import AuthUnavailableError


logger = logging.getLogger(__name__)


class AdminForbiddenError(AppError):
    """Admin tried to perform a self-destructive action."""
    code = "admin_forbidden"
    http_status = 400


class UserNotFoundError(AppError):
    code = "user_not_found"
    http_status = 404


def _public(doc: dict) -> UserPublic:
    return UserPublic(
        id=str(doc["_id"]),
        email=doc["email"],
        role=doc.get("role", "user"),
        status=doc.get("status", "active"),
        is_email_verified=bool(doc.get("is_email_verified", False)),
        last_login_at=doc.get("last_login_at"),
        created_at=doc["created_at"],
    )


def _require_db():
    if not is_connected():
        raise AuthUnavailableError(
            "Admin endpoints require PostgreSQL. "
            "Set DATABASE_URL in .env and restart.",
        )


async def list_users(
    *, limit: int = 100, offset: int = 0
) -> UserListResponse:
    _require_db()
    db = get_db()
    docs = await users_repo.list_all(db, limit=limit, offset=offset)
    total = await users_repo.count_all(db)
    return UserListResponse(
        count=len(docs),
        total=total,
        items=[_public(d) for d in docs],
    )


async def set_user_status(
    *, user_id: str, status: str, actor_id: str
) -> UserPublic:
    # Self-destructive guards run BEFORE the DB check so direct API calls
    # always get a clear 400, even when Mongo happens to be off.
    if user_id == actor_id and status != "active":
        raise AdminForbiddenError(
            "Admins cannot deactivate their own account.",
            details={"actor_id": actor_id},
        )
    _require_db()
    db = get_db()
    doc = await users_repo.update_status(db, user_id, status)
    if doc is None:
        raise UserNotFoundError(f"User not found: {user_id}")
    logger.info("admin_update_status user=%s status=%s by=%s", user_id, status, actor_id)
    return _public(doc)


async def delete_user(*, user_id: str, actor_id: str) -> None:
    """Hard-delete a user. Cascading foreign keys handle their sessions,
    reset tokens and verification tokens; forecasts have user_id set to
    NULL so the row survives (the forecast payload itself is still
    useful for analytics). Admins cannot delete themselves."""
    if user_id == actor_id:
        raise AdminForbiddenError(
            "Admins cannot delete their own account.",
            details={"actor_id": actor_id},
        )
    _require_db()
    db = get_db()
    removed = await users_repo.delete_by_id(db, user_id)
    if not removed:
        raise UserNotFoundError(f"User not found: {user_id}")
    logger.info("admin_delete_user user=%s by=%s", user_id, actor_id)


async def set_user_role(
    *, user_id: str, role: str, actor_id: str
) -> UserPublic:
    # Self-demote guard runs BEFORE the DB check so direct API calls
    # always get a clear 400, even when Mongo happens to be off.
    if user_id == actor_id and role != "admin":
        raise AdminForbiddenError(
            "Admins cannot demote themselves.",
            details={"actor_id": actor_id},
        )
    _require_db()
    db = get_db()
    doc = await users_repo.update_role(db, user_id, role)
    if doc is None:
        raise UserNotFoundError(f"User not found: {user_id}")
    logger.info("admin_update_role user=%s role=%s by=%s", user_id, role, actor_id)
    return _public(doc)


def system_info(*, model_loaded: bool) -> SystemInfoResponse:
    """Expanded readiness info. Not DB-gated - still works when Mongo is off."""
    settings = get_settings()
    return SystemInfoResponse(
        environment=settings.APP_ENV,
        active_region=settings.ACTIVE_REGION,
        active_model=settings.ACTIVE_MODEL_NAME,
        model_loaded=model_loaded,
        mongo_configured=bool(settings.DATABASE_URL),
        mongo_connected=is_connected(),
        data_reachable=settings.active_region_history_csv.exists(),
        jwt_enabled=settings.jwt_enabled,
    )


async def build_analytics() -> AdminAnalyticsResponse:
    """Aggregate platform metrics for the admin analytics dashboard.

    Every piece is tolerant of a cold database: when Mongo is off the
    numbers come back as zeros and the lists as empty, so the UI can
    still render a meaningful "nothing happening yet" view instead of
    a 503.
    """
    now = datetime.now(timezone.utc)

    if not is_connected():
        return AdminAnalyticsResponse(
            generated_at=now,
            totals=AnalyticsTotals(
                users=0,
                active_users=0,
                admins=0,
                sessions_active=0,
                forecasts_total=0,
                forecasts_last_24h=0,
                forecasts_last_7d=0,
            ),
            forecasts_by_region=[],
            forecasts_last_14_days=[],
            users_by_status=[],
            recent_events=[],
            customer_activity=[],
        )

    db = get_db()
    day_ago = now - timedelta(hours=24)
    week_ago = now - timedelta(days=7)

    # These twelve queries are independent, so issue them concurrently.
    # Run sequentially they cost twelve round-trips to the database
    # region (~4s from here); gathered they cost roughly one.
    (
        users_total,
        users_active,
        admins,
        sessions_active,
        f_total,
        f_day,
        f_week,
        by_region,
        by_day,
        by_status,
        # Recent events: newest 15 forecast runs, enriched below with the
        # user email so admins can see who is driving load.
        recent_docs,
        # Per-customer rollup for the "Customer activity" panel.
        activity_rows,
    ) = await asyncio.gather(
        users_repo.count_all(db),
        users_repo.count_by_status(db, "active"),
        users_repo.count_by_role(db, "admin"),
        sessions_repo.count_active(db),
        forecasts_repo.count_total(db),
        forecasts_repo.count_since(db, day_ago),
        forecasts_repo.count_since(db, week_ago),
        forecasts_repo.group_by_region(db),
        forecasts_repo.group_by_day(db, days=14),
        users_repo.group_by_status(db),
        forecasts_repo.list_recent_events(db, limit=15),
        forecasts_repo.group_by_user(db, limit=20),
    )

    # Build one id -> email map large enough to cover both the recent
    # events list and the activity rollup.
    user_ids = {str(d["user_id"]) for d in recent_docs if d.get("user_id")}
    user_ids.update(
        [a["user_id"] for a in activity_rows if a.get("user_id")]
    )
    email_map = await users_repo.find_many_by_ids(db, list(user_ids))

    events: list[AnalyticsEvent] = []
    for d in recent_docs:
        uid = str(d["user_id"]) if d.get("user_id") else None
        region = d.get("region") or None
        horizon = d.get("horizon_hours", 30)
        model_version = d.get("model_version", "")
        suffix = f" ({model_version})" if model_version else ""
        events.append(
            AnalyticsEvent(
                kind="forecast_run",
                message=f"Forecast run - {region or 'unknown'} / {horizon}h{suffix}",
                timestamp=d["created_at"],
                region=region,
                user_email=email_map.get(uid) if uid else None,
            )
        )

    customer_activity: list[CustomerActivity] = []
    for row in activity_rows:
        uid = row.get("user_id")
        if not uid:
            continue
        customer_activity.append(
            CustomerActivity(
                user_id=uid,
                user_email=email_map.get(uid, "unknown"),
                forecast_count=row.get("count", 0),
                last_run_at=row.get("last_run_at"),
                regions=row.get("regions", []),
            )
        )

    return AdminAnalyticsResponse(
        generated_at=now,
        totals=AnalyticsTotals(
            users=users_total,
            active_users=users_active,
            admins=admins,
            sessions_active=sessions_active,
            forecasts_total=f_total,
            forecasts_last_24h=f_day,
            forecasts_last_7d=f_week,
        ),
        forecasts_by_region=[RegionCount(**r) for r in by_region],
        forecasts_last_14_days=[DayCount(**r) for r in by_day],
        users_by_status=[StatusCount(**r) for r in by_status],
        recent_events=events,
        customer_activity=customer_activity,
    )