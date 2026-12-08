"""Region service: list regions, one region's metadata, historical rows."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

import pandas as pd

from backend.app.core.errors import AppError, DatasetNotFoundError, ValidationError
from backend.app.core import regions as regions_registry
from backend.app.ml.registry import get_active_model_version
from backend.app.schemas.region import (
    HistoryPoint,
    HistoryResponse,
    Region,
    RegionListResponse,
)


class RegionNotFoundError(AppError):
    code = "region_not_found"
    http_status = 404


class RegionNotReadyError(AppError):
    code = "region_not_ready"
    http_status = 503


FEATURE_COLUMNS = [
    "Demand (MW)",
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]
TIMESTAMP_COLUMN = "UTC Time at End of Hour"


def _resolve_model_version(cfg: regions_registry.RegionConfig) -> str | None:
    """Return a version string for the region's declared model, or None."""
    if cfg.model_name is None or not regions_registry.has_model(cfg):
        return None
    # The registry today ships one version string per build; every loaded
    # checkpoint rides along on it. If/when per-model versions matter,
    # expand ml.registry to key by model_name.
    return get_active_model_version()


def _to_schema(cfg: regions_registry.RegionConfig) -> Region:
    return Region(
        id=cfg.id,
        name=cfg.name,
        timezone=cfg.timezone,
        has_data=regions_registry.has_cleaned_data(cfg),
        has_model=regions_registry.has_model(cfg),
        model_version=_resolve_model_version(cfg),
        model_mode=cfg.model_mode if regions_registry.has_model(cfg) else None,
    )


def list_regions() -> RegionListResponse:
    items = [_to_schema(r) for r in regions_registry.all_regions()]
    return RegionListResponse(count=len(items), items=items)


def get_region_metadata(region_id: str) -> Region:
    cfg = regions_registry.get_region(region_id)
    if cfg is None:
        raise RegionNotFoundError(f"Unknown region: {region_id}")
    return _to_schema(cfg)


def _load_cleaned(path: Path) -> pd.DataFrame:
    data = pd.read_csv(path)
    if TIMESTAMP_COLUMN not in data.columns:
        raise ValidationError(f"Dataset missing column: {TIMESTAMP_COLUMN}")
    data[TIMESTAMP_COLUMN] = pd.to_datetime(
        data[TIMESTAMP_COLUMN], utc=True, errors="raise"
    )
    data = data.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)
    return data


def _rows_to_cleaned_df(rows: list[dict]) -> pd.DataFrame:
    """Convert observation-table rows into the pandas DataFrame shape the
    rest of this service expects (CSV column names).

    Keeps the output identical whether the rows came from Postgres or from
    the on-disk CSV, so the resample/tail/schema code below works unchanged.
    """
    mapped = []
    for r in rows:
        mapped.append({
            TIMESTAMP_COLUMN: r["timestamp_utc"],
            "Demand (MW)": r.get("demand_mw"),
            "T2M": r.get("t2m"),
            "T2MDEW": r.get("t2mdew"),
            "T2MWET": r.get("t2mwet"),
            "QV2M": r.get("qv2m"),
            "RH2M": r.get("rh2m"),
            "PRECTOTCORR": r.get("prectotcorr"),
        })
    df = pd.DataFrame(mapped)
    if df.empty:
        return df
    df[TIMESTAMP_COLUMN] = pd.to_datetime(df[TIMESTAMP_COLUMN], utc=True)
    df = df.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)
    return df


def _db_region_key(region_id: str) -> str:
    """Map URL-safe region ids (`los_alamos`) to the key used in the
    observations table (`los alamos` with a space). The ingest script
    stores a lowercased filename stem; multi-word regions have spaces."""
    return region_id.lower().replace("_", " ")


async def get_region_history(
    region_id: str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    resolution: str = "hour",
    limit: int = 1000,
) -> HistoryResponse:
    """Return historical observations for a region.

    Data source:
      1. If Postgres is connected AND has rows for this region, use that
         (this is what runs on Render / in cloud deployments).
      2. Otherwise fall back to the cleaned CSV on disk.

    resolution="hour": raw hourly rows (no resampling).
    resolution="day":  day-mean resampling over the full dataset.
    The tail(limit) is applied last to keep responses small; pass start+end
    when you want a specific window.
    """
    cfg = regions_registry.get_region(region_id)
    if cfg is None:
        raise RegionNotFoundError(f"Unknown region: {region_id}")

    if resolution not in ("hour", "day"):
        raise ValidationError(f"Unsupported resolution: {resolution}")

    df: pd.DataFrame | None = None

    # ---- Data source 1: Postgres (preferred when available) ----
    from backend.app.db.postgres import get_db, is_connected
    from backend.app.db.repositories import observations as observations_repo

    db_rows_are_daily = False

    if is_connected():
        try:
            db = get_db()
            key = _db_region_key(region_id)
            if resolution == "day":
                # Average in SQL: a 400-day window costs 400 rows on the
                # wire instead of ~9,600 hourly ones.
                rows = await observations_repo.aggregate_daily_by_region(
                    db, key, limit=limit, start=start, end=end
                )
                db_rows_are_daily = True
            else:
                rows = await observations_repo.list_recent_by_region(
                    db, key, limit=limit, start=start, end=end
                )
            if rows:
                df = _rows_to_cleaned_df(rows)
        except Exception:
            # Defensive: if the DB round-trip fails we still try CSV below
            # instead of 503-ing the client.
            df = None
            db_rows_are_daily = False

    # ---- Data source 2: CSV fallback ----
    if df is None or df.empty:
        path = regions_registry.cleaned_csv_path(cfg)
        if path is None or not path.exists():
            raise DatasetNotFoundError(
                f"No cleaned dataset for region '{region_id}'.",
                details={"region": region_id},
            )
        df = await asyncio.to_thread(_load_cleaned, path)

    if start is not None:
        df = df[df[TIMESTAMP_COLUMN] >= start]
    if end is not None:
        df = df[df[TIMESTAMP_COLUMN] <= end]

    # Skip the pandas resample when Postgres already averaged per day.
    if resolution == "day" and not db_rows_are_daily:
        feature_in_df = [c for c in FEATURE_COLUMNS if c in df.columns]
        df = (
            df.set_index(TIMESTAMP_COLUMN)[feature_in_df]
              .resample("D")
              .mean()
              .dropna(how="all")
              .reset_index()
        )

    df = df.tail(limit)

    items: list[HistoryPoint] = []
    field_map = [
        ("T2M", "t2m"),
        ("T2MDEW", "t2mdew"),
        ("T2MWET", "t2mwet"),
        ("QV2M", "qv2m"),
        ("RH2M", "rh2m"),
        ("PRECTOTCORR", "prectotcorr"),
    ]
    for _, row in df.iterrows():
        kwargs: dict = {
            "timestamp_utc": row[TIMESTAMP_COLUMN],
            "demand_mw": float(row["Demand (MW)"]),
        }
        for csv_col, field in field_map:
            if csv_col in df.columns and pd.notna(row[csv_col]):
                kwargs[field] = float(row[csv_col])
        items.append(HistoryPoint(**kwargs))

    return HistoryResponse(
        region=region_id.lower(),
        resolution=resolution,
        count=len(items),
        start_utc=items[0].timestamp_utc if items else None,
        end_utc=items[-1].timestamp_utc if items else None,
        items=items,
    )