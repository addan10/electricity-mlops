"""Admin endpoints: users management + system info. Admin role required."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request

from backend.app.api.deps import get_current_user, require_role
from backend.app.schemas.admin import (
    AdminAnalyticsResponse,
    SystemInfoResponse,
    TrainingJobListResponse,
    TrainingJobPublic,
    TrainingJobResponse,
    TrainingJobStart,
    UserListResponse,
    UserRoleUpdate,
    UserStatusUpdate,
)
from backend.app.schemas.auth import UserPublic
from backend.app.services.admin_service import (
    build_analytics,
    delete_user,
    list_users,
    set_user_role,
    set_user_status,
    system_info,
)
from backend.app.services.training_service import (
    get_job as training_get_job,
    list_jobs as training_list_jobs,
    start_job as training_start_job,
)


# Every endpoint below requires the admin role.
router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_role("admin"))],
)


@router.get(
    "/users",
    response_model=UserListResponse,
    response_model_by_alias=True,
)
async def admin_list_users(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> UserListResponse:
    """List users newest-first."""
    return await list_users(limit=limit, offset=offset)


@router.patch(
    "/users/{user_id}/status",
    response_model=UserPublic,
    response_model_by_alias=True,
)
async def admin_set_status(
    body: UserStatusUpdate,
    user_id: str = Path(..., description="User id (Mongo _id as hex)."),
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Activate or deactivate a user. Admins cannot deactivate themselves."""
    return await set_user_status(
        user_id=user_id,
        status=body.status,
        actor_id=current_user.id,
    )


@router.patch(
    "/users/{user_id}/role",
    response_model=UserPublic,
    response_model_by_alias=True,
)
async def admin_set_role(
    body: UserRoleUpdate,
    user_id: str = Path(..., description="User id (Mongo _id as hex)."),
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Promote to admin or demote to user. Admins cannot demote themselves."""
    return await set_user_role(
        user_id=user_id,
        role=body.role,
        actor_id=current_user.id,
    )


@router.delete(
    "/users/{user_id}",
    status_code=204,
)
async def admin_delete_user(
    user_id: str = Path(..., description="User id (UUID)."),
    current_user: UserPublic = Depends(get_current_user),
) -> None:
    """Hard-delete a user and cascade their sessions, forecasts, and tokens.

    Admins cannot delete their own account (would cause a lockout).
    """
    await delete_user(user_id=user_id, actor_id=current_user.id)


@router.get(
    "/system",
    response_model=SystemInfoResponse,
    response_model_by_alias=True,
)
async def admin_system(request: Request) -> SystemInfoResponse:
    """Expanded readiness: environment, active model, Mongo + JWT state."""
    model_loaded = getattr(request.app.state, "model", None) is not None
    return system_info(model_loaded=model_loaded)


@router.get(
    "/analytics",
    response_model=AdminAnalyticsResponse,
    response_model_by_alias=True,
)
async def admin_analytics() -> AdminAnalyticsResponse:
    """Platform analytics: user + session + forecast counts, time series,
    breakdowns and the newest activity. Everything degrades to zeros
    when Mongo is off, so the dashboard still renders."""
    return await build_analytics()


# ---------------------------------------------------------------------------
# Model training (admin only).
# ---------------------------------------------------------------------------


@router.post(
    "/train/start",
    response_model=TrainingJobResponse,
    response_model_by_alias=True,
    status_code=202,
)
async def admin_train_start(
    payload: TrainingJobStart,
    current_user: UserPublic = Depends(get_current_user),
) -> TrainingJobResponse:
    """Kick off a training job. Only one job can be running at a time;
    a second request returns 409 so overlapping runs cannot fight over
    the GPU or model folder."""
    job_id = await training_start_job(
        user_id=current_user.id,
        region=payload.region.lower(),
        model_name=payload.model_name,
        epochs=payload.epochs,
        learning_rate=payload.learning_rate,
        batch_size=payload.batch_size,
    )
    doc = await training_get_job(job_id)
    return TrainingJobResponse(job=TrainingJobPublic(**doc))


@router.get(
    "/train/jobs",
    response_model=TrainingJobListResponse,
    response_model_by_alias=True,
)
async def admin_train_list(
    limit: int = Query(default=25, ge=1, le=200),
) -> TrainingJobListResponse:
    """List recent training jobs newest-first for the training history view."""
    items = await training_list_jobs(limit=limit)
    return TrainingJobListResponse(
        count=len(items), items=[TrainingJobPublic(**i) for i in items]
    )


@router.get(
    "/train/jobs/{job_id}",
    response_model=TrainingJobResponse,
    response_model_by_alias=True,
)
async def admin_train_get(
    job_id: str = Path(..., description="Training job id (Mongo _id as hex)."),
) -> TrainingJobResponse:
    """Return a single job. The UI polls this to animate progress."""
    doc = await training_get_job(job_id)
    return TrainingJobResponse(job=TrainingJobPublic(**doc))