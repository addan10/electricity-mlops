"""Admin request / response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.schemas.auth import UserPublic


class UserListResponse(BaseModel):
    """GET /admin/users response."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    count: int
    total: int
    items: list[UserPublic]


class UserStatusUpdate(BaseModel):
    """PATCH /admin/users/{id}/status body."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "inactive"]


class UserRoleUpdate(BaseModel):
    """PATCH /admin/users/{id}/role body."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "admin"]


class SystemInfoResponse(BaseModel):
    """GET /admin/system response (expanded /health/ready)."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    environment: str
    active_region: str
    active_model: str
    model_loaded: bool
    mongo_configured: bool
    mongo_connected: bool
    data_reachable: bool
    jwt_enabled: bool


# ---- Analytics ----


class AnalyticsTotals(BaseModel):
    model_config = ConfigDict(extra="forbid")

    users: int
    active_users: int
    admins: int
    sessions_active: int
    forecasts_total: int
    forecasts_last_24h: int
    forecasts_last_7d: int


class RegionCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region: str
    count: int


class DayCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: str
    count: int


class StatusCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    count: int


class AnalyticsEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    message: str
    timestamp: datetime
    region: str | None = None
    user_email: str | None = None


class CustomerActivity(BaseModel):
    """Per-user prediction summary for the admin analytics view."""

    model_config = ConfigDict(extra="forbid")

    user_id: str
    user_email: str
    forecast_count: int
    last_run_at: datetime | None = None
    regions: list[str] = []


class AdminAnalyticsResponse(BaseModel):
    """GET /admin/analytics response."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    generated_at: datetime
    totals: AnalyticsTotals
    forecasts_by_region: list[RegionCount]
    forecasts_last_14_days: list[DayCount]
    users_by_status: list[StatusCount]
    recent_events: list[AnalyticsEvent]
    customer_activity: list[CustomerActivity] = []


# ---- Training ----

from pydantic import Field


class TrainingJobStart(BaseModel):
    """POST /admin/train/start body."""

    model_config = ConfigDict(extra="forbid")

    region: str = Field(min_length=1, max_length=64)
    model_name: str = Field(default="granite-electricity-finetuned", min_length=1, max_length=128)
    epochs: int = Field(default=5, ge=1, le=200)
    learning_rate: float = Field(default=1e-4, gt=0, le=1.0)
    batch_size: int = Field(default=32, ge=1, le=1024)


class TrainingJobPublic(BaseModel):
    """One item in a job list or a single-job response."""

    model_config = ConfigDict(extra="forbid")

    id: str
    user_id: str | None = None
    region: str
    model_name: str
    hyperparameters: dict
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    progress: float
    message: str
    log: list[str]
    metrics: dict
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class TrainingJobListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool = True
    count: int
    items: list[TrainingJobPublic]


class TrainingJobResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool = True
    job: TrainingJobPublic