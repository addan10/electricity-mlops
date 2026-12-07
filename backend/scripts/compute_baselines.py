"""Honest baseline re-check.

Re-computes the standard demand-forecast baselines on the SAME evaluation
window Granite was tested on, so we can report an honest comparison in
docs/PROJECT_LOG.md and in the panel presentation.

Baselines computed (point predictions, one value per hour):
    persistence_1h         y_hat_t = y_{t - 1h}        (naive)
    seasonal_naive_24h     y_hat_t = y_{t - 24h}       (same hour, yesterday)
    seasonal_naive_168h    y_hat_t = y_{t - 168h}      (same hour, last week)
    climatology_dow_hour   y_hat_t = mean_{training} demand per (weekday, hour)

Metrics reported per baseline: MAE_MW, RMSE_MW, MAPE_percent, sMAPE_percent.

Usage:
    python -m backend.scripts.compute_baselines

Outputs:
    data/processed/backtesting/honest_baselines.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"

DEFAULT_CSV = DATA_DIR / "processed" / "columbus_cleaned.csv"
DEFAULT_WINDOW_SUMMARY = (
    DATA_DIR / "processed" / "backtesting" / "model_comparison_summary.json"
)
DEFAULT_OUTPUT = (
    DATA_DIR / "processed" / "backtesting" / "honest_baselines.json"
)


# ---- metrics ----

def _mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """MAPE in percent. Drops rows where y_true <= 0 to avoid divide-by-zero."""
    mask = y_true > 0
    if not mask.any():
        return float("nan")
    return float(
        np.mean(np.abs(y_true[mask] - y_pred[mask]) / y_true[mask]) * 100.0
    )


def _smape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Symmetric MAPE in percent. Safe when y_true is zero."""
    denom = (np.abs(y_true) + np.abs(y_pred)) / 2.0
    mask = denom > 0
    if not mask.any():
        return float("nan")
    return float(
        np.mean(np.abs(y_true[mask] - y_pred[mask]) / denom[mask]) * 100.0
    )


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    return {
        "MAE_MW": _mae(y_true, y_pred),
        "RMSE_MW": _rmse(y_true, y_pred),
        "MAPE_percent": _mape(y_true, y_pred),
        "sMAPE_percent": _smape(y_true, y_pred),
    }


# ---- data loading ----

def _load_demand(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    if "UTC Time at End of Hour" not in df.columns or "Demand (MW)" not in df.columns:
        raise ValueError(
            f"{csv_path.name}: missing 'UTC Time at End of Hour' or 'Demand (MW)'."
        )
    df["UTC Time at End of Hour"] = pd.to_datetime(
        df["UTC Time at End of Hour"], utc=True, errors="raise"
    )
    df = df.sort_values("UTC Time at End of Hour").reset_index(drop=True)
    return df[["UTC Time at End of Hour", "Demand (MW)"]].rename(
        columns={
            "UTC Time at End of Hour": "timestamp_utc",
            "Demand (MW)": "demand_mw",
        }
    )


def _load_window(summary_path: Path) -> tuple[pd.Timestamp, pd.Timestamp]:
    with open(summary_path, "r") as f:
        s = json.load(f)
    start = pd.Timestamp(s["evaluation_start"])
    end = pd.Timestamp(s["evaluation_end"])
    return start, end


# ---- baseline builders ----

def _lagged_prediction(df: pd.DataFrame, lag_hours: int) -> pd.DataFrame:
    """y_hat_t = y_{t - lag_hours}. Rows without enough history are dropped."""
    out = df.copy()
    out["predicted_mw"] = out["demand_mw"].shift(lag_hours)
    return out.dropna(subset=["predicted_mw"])


def _climatology_dow_hour(
    df: pd.DataFrame, train_end: pd.Timestamp
) -> pd.DataFrame:
    """Mean demand per (weekday, hour) computed from data BEFORE train_end.

    Applied to every row; rows for which no (weekday, hour) exists in the
    training set are dropped.
    """
    train = df[df["timestamp_utc"] < train_end].copy()
    if train.empty:
        return pd.DataFrame(columns=["timestamp_utc", "demand_mw", "predicted_mw"])

    train = train.assign(
        _wd=train["timestamp_utc"].dt.weekday,
        _hr=train["timestamp_utc"].dt.hour,
    )
    lookup = (
        train.groupby(["_wd", "_hr"])["demand_mw"]
        .mean()
        .reset_index()
        .rename(columns={"demand_mw": "predicted_mw"})
    )

    out = df.assign(
        _wd=df["timestamp_utc"].dt.weekday,
        _hr=df["timestamp_utc"].dt.hour,
    )
    out = out.merge(lookup, on=["_wd", "_hr"], how="left")
    out = out.dropna(subset=["predicted_mw"])
    return out[["timestamp_utc", "demand_mw", "predicted_mw"]]


def _score_on_window(
    predictions: pd.DataFrame, eval_timestamps: set
) -> tuple[dict, int]:
    inside = predictions[predictions["timestamp_utc"].isin(eval_timestamps)]
    if inside.empty:
        return {"MAE_MW": None, "RMSE_MW": None, "MAPE_percent": None, "sMAPE_percent": None}, 0
    y_true = inside["demand_mw"].to_numpy()
    y_pred = inside["predicted_mw"].to_numpy()
    return _metrics(y_true, y_pred), int(len(inside))


# ---- main ----

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recompute honest baselines on the Granite evaluation window.",
    )
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--window-summary", type=Path, default=DEFAULT_WINDOW_SUMMARY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)

    if not args.csv.exists():
        print(f"ERROR: cleaned CSV not found: {args.csv}", file=sys.stderr)
        return 2

    df = _load_demand(args.csv)
    print(f"Loaded {len(df):,} hourly rows from {args.csv.name}")

    if args.window_summary.exists():
        start, end = _load_window(args.window_summary)
        source = args.window_summary.name
    else:
        # Fallback: last 25% of the data as a sanity check.
        print(f"WARN: {args.window_summary} missing; using last 25% as eval window.")
        total = len(df)
        start = df["timestamp_utc"].iloc[int(total * 0.75)]
        end = df["timestamp_utc"].iloc[-1]
        source = "fallback_last_25pct"

    print(f"Eval window ({source}): {start.isoformat()} -> {end.isoformat()}")

    in_window = (df["timestamp_utc"] >= start) & (df["timestamp_utc"] <= end)
    eval_slice = df[in_window].copy()
    eval_timestamps = set(eval_slice["timestamp_utc"])
    print(f"Eval slice: {len(eval_slice):,} hours")

    results: dict = {
        "window": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "source": source,
            "rows": int(len(eval_slice)),
        },
        "baselines": {},
    }

    # Lag-based baselines use the FULL df (so the lagged value may come from
    # just before the window boundary; that is fine - it's still a real
    # historical value, not peeking into the future).
    for name, lag in (
        ("persistence_1h", 1),
        ("seasonal_naive_24h", 24),
        ("seasonal_naive_168h", 168),
    ):
        preds = _lagged_prediction(df, lag_hours=lag)
        metrics, rows = _score_on_window(preds, eval_timestamps)
        metrics["rows"] = rows
        results["baselines"][name] = metrics

    # Climatology is trained on data strictly BEFORE the eval window.
    clim_preds = _climatology_dow_hour(df, train_end=start)
    metrics, rows = _score_on_window(clim_preds, eval_timestamps)
    metrics["rows"] = rows
    results["baselines"]["climatology_dow_hour"] = metrics

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(results, f, indent=2, default=str)

    # Pretty print summary.
    print("")
    print(f"=== Honest baselines (eval window {start} -> {end}) ===")
    print(f"{'baseline':<24} {'MAE_MW':>8} {'RMSE_MW':>9} {'MAPE%':>8} {'sMAPE%':>8} {'rows':>7}")
    for name, m in results["baselines"].items():
        def _fmt(v):
            return "   n/a" if v is None else f"{v:8.2f}"
        print(
            f"{name:<24} "
            f"{_fmt(m['MAE_MW']):>8} "
            f"{_fmt(m['RMSE_MW']):>9} "
            f"{_fmt(m['MAPE_percent']):>8} "
            f"{_fmt(m['sMAPE_percent']):>8} "
            f"{m['rows']:>7}"
        )
    print("")
    print(f"Wrote: {args.output}")

    # Compare against the number the old summary reported.
    if args.window_summary.exists():
        old = json.loads(args.window_summary.read_text())
        old_sn = old.get("seasonal_naive", {})
        new_sn = results["baselines"].get("seasonal_naive_168h", {})
        if old_sn and new_sn and new_sn.get("MAE_MW") is not None:
            print("")
            print("--- OLD summary vs this script ---")
            print(f"  old seasonal_naive MAE = {old_sn.get('MAE_MW'):.2f} MW")
            print(f"  new seasonal_naive MAE = {new_sn['MAE_MW']:.2f} MW")
            delta = old_sn.get("MAE_MW", 0) - new_sn["MAE_MW"]
            print(f"  delta                  = {delta:+.2f} MW")

    return 0


if __name__ == "__main__":
    sys.exit(main())