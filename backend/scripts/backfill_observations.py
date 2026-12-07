"""Bulk-load cleaned region CSVs into the `observations` table on Supabase.

Reads every `data/processed/<region>_cleaned.csv` and copies all rows
into Postgres. Uses asyncpg's binary COPY so loading ~50k hourly rows
per region is a few seconds each, not minutes.

Region id convention: lowercased filename stem (so "EL PASO" -> "el paso").
Matches the region keys the backend uses elsewhere.

Safe to re-run: the composite PK (region, timestamp_utc) means a re-run
with the SAME csv is a no-op after the first load. If the CSVs change,
delete the rows for that region first and re-run, or UPDATE in place.
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import asyncpg
import pandas as pd
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def _parse_region(csv_path: Path) -> str:
    """Filename stem minus the `_cleaned` suffix, lowercased."""
    stem = csv_path.stem
    if stem.endswith("_cleaned"):
        stem = stem[: -len("_cleaned")]
    return stem.lower()


def _read_region_csv(csv_path: Path, region: str) -> list[tuple]:
    df = pd.read_csv(csv_path)

    # Map CSV columns to the observations columns in the exact order asyncpg
    # will send to COPY. Timestamp column arrives as "UTC Time at End of Hour".
    rename = {
        "UTC Time at End of Hour": "timestamp_utc",
        "Demand (MW)": "demand_mw",
        "T2M": "t2m",
        "T2MDEW": "t2mdew",
        "T2MWET": "t2mwet",
        "QV2M": "qv2m",
        "RH2M": "rh2m",
        "PRECTOTCORR": "prectotcorr",
    }
    missing = set(rename) - set(df.columns)
    if missing:
        raise RuntimeError(
            f"{csv_path.name}: missing CSV columns {sorted(missing)}"
        )
    df = df.rename(columns=rename)

    # Parse timestamps as UTC-aware datetimes.
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    # Drop rows with any NaN in the feature set so the NOT NULL columns
    # on the Postgres side never fail.
    feats = [
        "demand_mw", "t2m", "t2mdew", "t2mwet",
        "qv2m", "rh2m", "prectotcorr",
    ]
    before = len(df)
    df = df.dropna(subset=["timestamp_utc", *feats])
    dropped = before - len(df)
    if dropped:
        print(f"  dropped {dropped} rows with NaN")

    now = datetime.now(timezone.utc)
    rows: list[tuple] = []
    for r in df.itertuples(index=False):
        rows.append(
            (
                region,
                r.timestamp_utc.to_pydatetime(),
                float(r.demand_mw),
                float(r.t2m),
                float(r.t2mdew),
                float(r.t2mwet),
                float(r.qv2m),
                float(r.rh2m),
                float(r.prectotcorr),
                now,
                now,
                "backfill",
            )
        )
    return rows


async def _load_region(
    pool: asyncpg.Pool, csv_path: Path
) -> dict:
    region = _parse_region(csv_path)
    print(f"-> {csv_path.name}  region={region!r}")

    rows = _read_region_csv(csv_path, region)
    if not rows:
        return {"region": region, "inserted": 0, "existing": 0, "total": 0}

    async with pool.acquire() as conn:
        async with conn.transaction():
            # 1. Stage into a TEMP table (schema matches observations exactly).
            await conn.execute(
                """
                CREATE TEMP TABLE obs_stage (LIKE observations INCLUDING DEFAULTS)
                ON COMMIT DROP
                """
            )
            # 2. Binary COPY into the temp table - the fastest bulk load path.
            await conn.copy_records_to_table(
                "obs_stage",
                records=rows,
                columns=[
                    "region", "timestamp_utc", "demand_mw",
                    "t2m", "t2mdew", "t2mwet",
                    "qv2m", "rh2m", "prectotcorr",
                    "created_at", "updated_at", "source",
                ],
            )
            # 3. Merge into observations. ON CONFLICT DO NOTHING keeps the
            # first-write-wins semantics the application layer uses.
            inserted = await conn.fetchval(
                """
                WITH ins AS (
                    INSERT INTO observations (
                        region, timestamp_utc, demand_mw,
                        t2m, t2mdew, t2mwet, qv2m, rh2m, prectotcorr,
                        created_at, updated_at, source
                    )
                    SELECT region, timestamp_utc, demand_mw,
                           t2m, t2mdew, t2mwet, qv2m, rh2m, prectotcorr,
                           created_at, updated_at, source
                      FROM obs_stage
                    ON CONFLICT (region, timestamp_utc) DO NOTHING
                    RETURNING 1
                )
                SELECT COUNT(*) FROM ins
                """
            )

        total = await conn.fetchval(
            "SELECT COUNT(*) FROM observations WHERE region = $1", region
        )

    inserted = int(inserted or 0)
    existing = len(rows) - inserted
    print(f"   csv_rows={len(rows):>6}  inserted={inserted:>6}  skipped={existing:>6}  table_total={total}")
    return {
        "region": region,
        "inserted": inserted,
        "existing": existing,
        "total": total,
    }


async def main() -> int:
    _load_env()
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        print("ERROR: DATABASE_URL not set.", file=sys.stderr)
        return 2

    processed = PROJECT_ROOT / "data" / "processed"
    csvs = sorted(processed.glob("*_cleaned.csv"))
    if not csvs:
        print(f"ERROR: no *_cleaned.csv in {processed}", file=sys.stderr)
        return 2

    print(f"found {len(csvs)} cleaned CSV(s) under {processed}")
    print(f"target: {url.split('@')[-1]}")
    print()

    pool = await asyncpg.create_pool(
        dsn=url, min_size=1, max_size=4,
        statement_cache_size=0, command_timeout=120,
    )
    try:
        results = []
        for csv in csvs:
            try:
                r = await _load_region(pool, csv)
                results.append(r)
            except Exception as exc:
                print(f"   FAILED: {type(exc).__name__}: {exc}")
    finally:
        await pool.close()

    print()
    print("=" * 60)
    print(f"{'region':<20} {'inserted':>10} {'existing':>10} {'total':>10}")
    print("-" * 60)
    for r in results:
        print(f"{r['region']:<20} {r['inserted']:>10} {r['existing']:>10} {r['total']:>10}")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
