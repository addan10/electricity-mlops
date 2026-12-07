"""Load and combine historical + live hourly observations.

Rules:
  - Cleaned historical data lives in a CSV per region (resolved via the
    regions registry: DATA_DIR/processed/<cleaned_csv_name>).
  - Live data lives EITHER in Mongo (observations collection) when Mongo
    is on, OR in a fallback CSV (DATA_DIR/live/demand_history.csv) when
    Mongo is off. Live rows override historical rows at matching
    timestamps.
  - load_unified_history(region_id)       -> sync, CSV + CSV (safe to call from to_thread).
  - load_unified_history_async(region_id) -> async, CSV historical + Mongo-or-CSV live.

A missing region_id falls back to settings.ACTIVE_REGION for backwards
compatibility with older callers (tests, readiness probes).
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import numpy as np
import pandas as pd

from backend.app.core import regions as regions_registry
from backend.app.core.settings import get_settings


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
ALL_COLUMNS = [TIMESTAMP_COLUMN, *FEATURE_COLUMNS]

# Maps simple Mongo/API field names to the CSV column names the model expects.
MONGO_TO_CSV = {
    "timestamp_utc": TIMESTAMP_COLUMN,
    "demand_mw": "Demand (MW)",
    "t2m": "T2M",
    "t2mdew": "T2MDEW",
    "t2mwet": "T2MWET",
    "qv2m": "QV2M",
    "rh2m": "RH2M",
    "prectotcorr": "PRECTOTCORR",
}


def _resolve_region_id(region_id: str | None) -> str:
    if region_id:
        return region_id.lower()
    return get_settings().ACTIVE_REGION.lower()


def _cleaned_csv_for(region_id: str) -> Path:
    cfg = regions_registry.get_region(region_id)
    if cfg is None:
        raise FileNotFoundError(f"Unknown region: {region_id}")
    path = regions_registry.cleaned_csv_path(cfg)
    if path is None:
        raise FileNotFoundError(
            f"Region '{region_id}' has no cleaned dataset configured."
        )
    return path


def _load_dataset(path: Path, dataset_name: str) -> pd.DataFrame:
    """Load one CSV; validate columns, types, and timestamps."""
    if not path.exists():
        if dataset_name == "live":
            return pd.DataFrame(columns=ALL_COLUMNS)
        raise FileNotFoundError(f"{dataset_name} dataset not found: {path}")

    data = pd.read_csv(path)

    missing = [c for c in ALL_COLUMNS if c not in data.columns]
    if missing:
        raise ValueError(f"{dataset_name} dataset is missing columns: {missing}")

    data = data[ALL_COLUMNS].copy()
    data[TIMESTAMP_COLUMN] = pd.to_datetime(
        data[TIMESTAMP_COLUMN], utc=True, errors="raise"
    )
    data[FEATURE_COLUMNS] = data[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")

    values = data[FEATURE_COLUMNS].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"{dataset_name} dataset contains invalid feature values.")

    if data[TIMESTAMP_COLUMN].duplicated().any():
        raise ValueError(f"{dataset_name} dataset contains duplicate timestamps.")

    return data


def _load_cleaned_csv(region_id: str | None) -> pd.DataFrame:
    rid = _resolve_region_id(region_id)
    return _load_dataset(_cleaned_csv_for(rid), "historical")


def _load_live_csv() -> pd.DataFrame:
    settings = get_settings()
    return _load_dataset(settings.live_history_csv, "live")


def _rows_to_dataframe(rows: list[dict]) -> pd.DataFrame:
    """Convert Mongo observation docs into a DataFrame with CSV column names."""
    if not rows:
        return pd.DataFrame(columns=ALL_COLUMNS)

    mapped = []
    for r in rows:
        mapped.append({csv_col: r[key] for key, csv_col in MONGO_TO_CSV.items()})

    df = pd.DataFrame(mapped)
    df[TIMESTAMP_COLUMN] = pd.to_datetime(df[TIMESTAMP_COLUMN], utc=True)
    df[FEATURE_COLUMNS] = df[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")

    values = df[FEATURE_COLUMNS].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Database live rows contain invalid feature values.")

    return df


async def _load_live_db(region_id: str) -> pd.DataFrame:
    from backend.app.db.postgres import get_db
    from backend.app.db.repositories import observations as observations_repo

    db = get_db()
    rows = await observations_repo.list_by_region(db, region_id)
    return _rows_to_dataframe(rows)


def _merge(historical: pd.DataFrame, live: pd.DataFrame) -> pd.DataFrame:
    combined = pd.concat([historical, live], ignore_index=True)
    combined = combined.drop_duplicates(subset=[TIMESTAMP_COLUMN], keep="last")
    return combined.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)


def load_unified_history(region_id: str | None = None) -> pd.DataFrame:
    """Sync: cleaned CSV + live CSV. Used from sync callers."""
    return _merge(_load_cleaned_csv(region_id), _load_live_csv())


async def load_unified_history_async(
    region_id: str | None = None,
) -> pd.DataFrame:
    """Async: cleaned CSV + (Postgres live if connected, else live CSV)."""
    from backend.app.db.postgres import is_connected

    rid = _resolve_region_id(region_id)
    historical = await asyncio.to_thread(_load_cleaned_csv, rid)
    if is_connected():
        live = await _load_live_db(rid)
    else:
        live = await asyncio.to_thread(_load_live_csv)
    return _merge(historical, live)
