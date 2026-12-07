"""History service: validation + persistence of hourly observations.

If Mongo is connected, observations are stored in the `observations`
collection. Otherwise, they are written to the live CSV (same format as
before). The public interface stays stable either way.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import numpy as np
import pandas as pd

from backend.app.core.errors import ValidationError
from backend.app.core.settings import get_settings
from backend.app.db.postgres import get_db, is_connected
from backend.app.db.repositories import observations as observations_repo


logger = logging.getLogger(__name__)

HISTORY_COLUMNS = [
    "UTC Time at End of Hour",
    "Demand (MW)",
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]
NUMERIC_COLUMNS = HISTORY_COLUMNS[1:]

FIELD_MAPPING = {
    "timestamp_utc": "UTC Time at End of Hour",
    "demand_mw": "Demand (MW)",
    "t2m": "T2M",
    "t2mdew": "T2MDEW",
    "t2mwet": "T2MWET",
    "qv2m": "QV2M",
    "rh2m": "RH2M",
    "prectotcorr": "PRECTOTCORR",
}


# ---------- validation (shared by CSV and Mongo paths) ----------

def _validate_records(records: list[dict]) -> pd.DataFrame:
    if not records:
        raise ValidationError("At least one observation is required.")

    normalized = []
    for rec in records:
        missing = [k for k in FIELD_MAPPING if k not in rec]
        if missing:
            raise ValidationError(f"Missing required fields: {missing}")
        normalized.append({csv: rec[api] for api, csv in FIELD_MAPPING.items()})

    data = pd.DataFrame(normalized)

    parsed = []
    for t in data["UTC Time at End of Hour"]:
        p = pd.Timestamp(t)
        if p.tzinfo is None:
            raise ValidationError("Timestamps must include a timezone or UTC offset.")
        parsed.append(p.tz_convert("UTC"))
    data["UTC Time at End of Hour"] = pd.to_datetime(parsed, utc=True)

    aligned = (
        (data["UTC Time at End of Hour"].dt.minute == 0)
        & (data["UTC Time at End of Hour"].dt.second == 0)
        & (data["UTC Time at End of Hour"].dt.microsecond == 0)
    )
    if not aligned.all():
        raise ValidationError("Observation timestamps must be aligned to full hours.")

    data[NUMERIC_COLUMNS] = data[NUMERIC_COLUMNS].apply(pd.to_numeric, errors="coerce")
    values = data[NUMERIC_COLUMNS].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValidationError("Observation features must be finite numeric values.")

    if (data["Demand (MW)"] <= 0).any():
        raise ValidationError("Demand must be greater than zero.")
    if not data["RH2M"].between(0, 100).all():
        raise ValidationError("Relative humidity must be between 0 and 100.")
    if (data["PRECTOTCORR"] < 0).any():
        raise ValidationError("Precipitation cannot be negative.")

    if data["UTC Time at End of Hour"].duplicated().any():
        raise ValidationError("Duplicate timestamps found in the incoming records.")

    return data[HISTORY_COLUMNS]


# ---------- CSV path ----------

def _history_path() -> Path:
    return get_settings().live_history_csv


def _initialize_history_file() -> None:
    path = _history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        pd.DataFrame(columns=HISTORY_COLUMNS).to_csv(path, index=False)


def _upsert_csv(incoming: pd.DataFrame) -> dict:
    """Write validated rows to the live CSV. Returns the summary dict."""
    _initialize_history_file()
    path = _history_path()

    existing = pd.read_csv(path, parse_dates=["UTC Time at End of Hour"])
    if not existing.empty:
        existing["UTC Time at End of Hour"] = pd.to_datetime(
            existing["UTC Time at End of Hour"], utc=True, errors="raise"
        )
        existing[NUMERIC_COLUMNS] = existing[NUMERIC_COLUMNS].apply(
            pd.to_numeric, errors="raise"
        )

    existing_ts = set(existing["UTC Time at End of Hour"])
    updated = sum(ts in existing_ts for ts in incoming["UTC Time at End of Hour"])
    inserted = len(incoming) - updated

    combined = pd.concat([existing, incoming], ignore_index=True)
    combined = combined.drop_duplicates(subset=["UTC Time at End of Hour"], keep="last")
    combined = combined.sort_values("UTC Time at End of Hour").reset_index(drop=True)

    tmp = path.with_suffix(".tmp")
    try:
        combined.to_csv(tmp, index=False)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()

    return {
        "inserted_count": inserted,
        "updated_count": updated,
        "total_records": len(combined),
        "latest_timestamp_utc": combined["UTC Time at End of Hour"].max(),
    }


# ---------- Mongo path ----------

async def _upsert_mongo(incoming: pd.DataFrame) -> dict:
    """Write validated rows into the observations collection."""
    settings = get_settings()
    region = settings.ACTIVE_REGION

    records = []
    for _, row in incoming.iterrows():
        records.append(
            {
                "timestamp_utc": row["UTC Time at End of Hour"].to_pydatetime(),
                "demand_mw": float(row["Demand (MW)"]),
                "t2m": float(row["T2M"]),
                "t2mdew": float(row["T2MDEW"]),
                "t2mwet": float(row["T2MWET"]),
                "qv2m": float(row["QV2M"]),
                "rh2m": float(row["RH2M"]),
                "prectotcorr": float(row["PRECTOTCORR"]),
            }
        )

    db = get_db()
    return await observations_repo.upsert_many(db, region=region, records=records)


# ---------- public ----------

async def upsert_history(records: list[dict]) -> dict:
    """Validate and persist records. Mongo if connected, CSV otherwise."""
    validated_df = _validate_records(records)

    if is_connected():
        return await _upsert_mongo(validated_df)
    return await asyncio.to_thread(_upsert_csv, validated_df)


async def get_history_readiness() -> dict:
    """Readiness view used by GET /history/readiness."""
    from backend.app.services.forecast_service import check_forecast_readiness_async
    return await check_forecast_readiness_async()