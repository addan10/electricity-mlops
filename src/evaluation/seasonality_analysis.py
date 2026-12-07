
"""
Electricity Demand Seasonality Analysis.

This script analyzes historical Columbus electricity demand
to understand daily, weekly, monthly and yearly patterns.

All seasonality calculations use Columbus local time.
The original dataset timestamps are stored in UTC.

Outputs:
- Hour-of-day demand profile
- Day-of-week demand profile
- Month-of-year demand profile
- Year-month demand summary
- April demand comparison by year
- Seasonality charts
"""

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


# ---------------------------------------------------------
# 1. Project configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "LOS ALAMOS_cleaned.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "seasonality"
)

# Columbus local timezone.
LOCAL_TIMEZONE = "America/New_York"

TIMESTAMP_COLUMN = "UTC Time at End of Hour"
TARGET_COLUMN = "Demand (MW)"


# ---------------------------------------------------------
# 2. Logging configuration
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. Load historical electricity data
# ---------------------------------------------------------

def load_data():
    """
    Load cleaned electricity data and convert timestamps
    from UTC to Columbus local time.

    Demand values are kept in MW.
    """

    logger.info("Loading historical electricity dataset...")

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_FILE}"
        )

    df = pd.read_csv(DATA_FILE)

    # Validate required columns.
    required_columns = [
        TIMESTAMP_COLUMN,
        TARGET_COLUMN,
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Parse timestamps as timezone-aware UTC values.
    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        utc=True,
        errors="coerce",
    )

    # Convert demand values into numeric MW values.
    # This handles strings such as "2,413".
    df[TARGET_COLUMN] = pd.to_numeric(
        df[TARGET_COLUMN]
        .astype("string")
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce",
    )

    # Remove invalid records.
    df = df.dropna(
        subset=[
            TIMESTAMP_COLUMN,
            TARGET_COLUMN,
        ]
    )

    # Sort observations chronologically.
    df = df.sort_values(
        TIMESTAMP_COLUMN
    ).reset_index(drop=True)

    # Convert UTC timestamps to Columbus local time.
    df["local_timestamp"] = (
        df[TIMESTAMP_COLUMN]
        .dt.tz_convert(LOCAL_TIMEZONE)
    )

    logger.info(
        "Loaded %s valid electricity observations.",
        len(df),
    )

    logger.info(
        "UTC range: %s to %s",
        df[TIMESTAMP_COLUMN].min(),
        df[TIMESTAMP_COLUMN].max(),
    )

    logger.info(
        "Local timezone: %s",
        LOCAL_TIMEZONE,
    )

    return df


# ---------------------------------------------------------
# 4. Create calendar features
# ---------------------------------------------------------

def create_calendar_features(df):
    """
    Extract calendar information from Columbus local timestamps.

    These features will help us understand electricity demand
    patterns by hour, weekday, month and year.
    """

    logger.info("Creating calendar features...")

    local_time = df["local_timestamp"]

    # Extract the local calendar hour.
    df["hour"] = local_time.dt.hour

    # Extract weekday: Monday = 0, Sunday = 6.
    df["weekday"] = local_time.dt.dayofweek

    # Extract month and year.
    df["month"] = local_time.dt.month
    df["year"] = local_time.dt.year

    # Create readable weekday and month labels.
    df["weekday_name"] = local_time.dt.day_name()
    df["month_name"] = local_time.dt.month_name()

    # Identify weekends.
    df["is_weekend"] = df["weekday"] >= 5

    # Create a year-month label for monthly trend analysis.
    df["year_month"] = local_time.dt.strftime("%Y-%m")

    return df


# ---------------------------------------------------------
# 5. Analyze hour-of-day seasonality
# ---------------------------------------------------------

def analyze_hourly_pattern(df):
    """
    Calculate average demand for each local hour.

    Example:
    Compare average demand at 8 AM, 12 PM and 8 PM.
    """

    logger.info("Analyzing hour-of-day demand patterns...")

    hourly_profile = (
        df.groupby("hour")[TARGET_COLUMN]
        .agg(
            average_demand_mw="mean",
            median_demand_mw="median",
            std_demand_mw="std",
            min_demand_mw="min",
            max_demand_mw="max",
            observations="count",
        )
        .reset_index()
    )

    hourly_profile.to_csv(
        OUTPUT_DIR / "hourly_demand_profile.csv",
        index=False,
    )

    return hourly_profile


# ---------------------------------------------------------
# 6. Analyze weekday seasonality
# ---------------------------------------------------------

def analyze_weekday_pattern(df):
    """
    Compare average demand across the seven weekdays.
    """

    logger.info("Analyzing weekday demand patterns...")

    weekday_profile = (
        df.groupby(["weekday", "weekday_name"])[TARGET_COLUMN]
        .agg(
            average_demand_mw="mean",
            median_demand_mw="median",
            std_demand_mw="std",
            observations="count",
        )
        .reset_index()
        .sort_values("weekday")
    )

    weekday_profile.to_csv(
        OUTPUT_DIR / "weekday_demand_profile.csv",
        index=False,
    )

    return weekday_profile


# ---------------------------------------------------------
# 7. Compare weekdays against weekends
# ---------------------------------------------------------

def analyze_weekend_effect(df):
    """
    Compare average electricity demand on weekdays and weekends.
    """

    logger.info("Comparing weekday and weekend demand...")

    weekend_profile = (
        df.groupby("is_weekend")[TARGET_COLUMN]
        .agg(
            average_demand_mw="mean",
            median_demand_mw="median",
            std_demand_mw="std",
            observations="count",
        )
        .reset_index()
    )

    # Replace boolean labels with readable names.
    weekend_profile["day_type"] = weekend_profile[
        "is_weekend"
    ].map(
        {
            False: "Weekday",
            True: "Weekend",
        }
    )

    weekend_profile.to_csv(
        OUTPUT_DIR / "weekday_vs_weekend.csv",
        index=False,
    )

    return weekend_profile


# ---------------------------------------------------------
# 8. Analyze month-of-year seasonality
# ---------------------------------------------------------

def analyze_monthly_pattern(df):
    """
    Calculate average demand for each calendar month
    across all available historical years.

    This gives a broad view of annual seasonality.
    """

    logger.info("Analyzing month-of-year demand patterns...")

    monthly_profile = (
        df.groupby(["month", "month_name"])[TARGET_COLUMN]
        .agg(
            average_demand_mw="mean",
            median_demand_mw="median",
            std_demand_mw="std",
            min_demand_mw="min",
            max_demand_mw="max",
            observations="count",
        )
        .reset_index()
        .sort_values("month")
    )

    monthly_profile.to_csv(
        OUTPUT_DIR / "monthly_demand_profile.csv",
        index=False,
    )

    return monthly_profile


# ---------------------------------------------------------
# 9. Analyze year-month trend
# ---------------------------------------------------------

def analyze_yearly_trend(df):
    """
    Calculate monthly demand statistics for each year.

    This helps identify long-term changes in electricity demand.
    """

    logger.info("Analyzing year-month demand trends...")

    yearly_trend = (
        df.groupby("year_month")[TARGET_COLUMN]
        .agg(
            average_demand_mw="mean",
            median_demand_mw="median",
            std_demand_mw="std",
            min_demand_mw="min",
            max_demand_mw="max",
            observations="count",
        )
        .reset_index()
    )

    yearly_trend.to_csv(
        OUTPUT_DIR / "year_month_demand_trend.csv",
        index=False,
    )

    return yearly_trend


# ---------------------------------------------------------
# 10. Compare April demand across historical years
# ---------------------------------------------------------

def analyze_april_pattern(df):
    """
    Compare April electricity demand across historical years.

    This is particularly important because our final objective
    is to forecast April 2025 demand.
    """

    logger.info("Comparing historical April demand...")

    # Keep only April observations.
    april_df = df[
        df["month"] == 4
    ].copy()

    april_profile = (
        april_df.groupby("year")[TARGET_COLUMN]
        .agg(
            average_demand_mw="mean",
            median_demand_mw="median",
            std_demand_mw="std",
            min_demand_mw="min",
            max_demand_mw="max",
            observations="count",
        )
        .reset_index()
        .sort_values("year")
    )

    april_profile.to_csv(
        OUTPUT_DIR / "april_demand_by_year.csv",
        index=False,
    )

    return april_profile


# ---------------------------------------------------------
# 11. Create seasonality charts
# ---------------------------------------------------------

def create_charts(
    hourly_profile,
    weekday_profile,
    monthly_profile,
    april_profile,
    yearly_trend,
):
    """
    Create separate charts for the main seasonality patterns.

    Charts are saved as PNG files for later inspection.
    """

    logger.info("Creating seasonality charts...")

    # Chart 1: Average demand by local hour.
    plt.figure(figsize=(10, 5))

    plt.plot(
        hourly_profile["hour"],
        hourly_profile["average_demand_mw"],
        marker="o",
    )

    plt.title("Average Electricity Demand by Hour")
    plt.xlabel("Local Hour of Day")
    plt.ylabel("Average Demand (MW)")
    plt.xticks(range(0, 24))
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "hourly_seasonality.png",
        dpi=150,
    )

    plt.close()

    # Chart 2: Average demand by weekday.
    plt.figure(figsize=(10, 5))

    plt.bar(
        weekday_profile["weekday_name"],
        weekday_profile["average_demand_mw"],
    )

    plt.title("Average Electricity Demand by Weekday")
    plt.xlabel("Weekday")
    plt.ylabel("Average Demand (MW)")
    plt.xticks(rotation=30)
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "weekday_seasonality.png",
        dpi=150,
    )

    plt.close()

    # Chart 3: Average demand by calendar month.
    plt.figure(figsize=(10, 5))

    plt.plot(
        monthly_profile["month_name"],
        monthly_profile["average_demand_mw"],
        marker="o",
    )

    plt.title("Average Electricity Demand by Month")
    plt.xlabel("Month")
    plt.ylabel("Average Demand (MW)")
    plt.xticks(rotation=30)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "monthly_seasonality.png",
        dpi=150,
    )

    plt.close()

    # Chart 4: April demand comparison across years.
    plt.figure(figsize=(9, 5))

    plt.plot(
        april_profile["year"],
        april_profile["average_demand_mw"],
        marker="o",
    )

    plt.title("Average April Electricity Demand by Year")
    plt.xlabel("Year")
    plt.ylabel("Average Demand (MW)")
    plt.xticks(april_profile["year"])
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "april_demand_comparison.png",
        dpi=150,
    )

    plt.close()

    # Chart 5: Monthly trend over all historical years.
    plt.figure(figsize=(13, 5))

    plt.plot(
        yearly_trend["year_month"],
        yearly_trend["average_demand_mw"],
    )

    plt.title("Historical Monthly Electricity Demand Trend")
    plt.xlabel("Year-Month")
    plt.ylabel("Average Demand (MW)")
    plt.xticks(rotation=60)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "yearly_demand_trend.png",
        dpi=150,
    )

    plt.close()

    logger.info("All seasonality charts saved successfully.")


# ---------------------------------------------------------
# 12. Main analysis pipeline
# ---------------------------------------------------------

def main():
    """
    Run the complete electricity demand seasonality analysis.
    """

    logger.info("Starting seasonality analysis...")

    # Create output directory if it does not exist.
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Load historical data.
    df = load_data()

    # Extract local calendar features.
    df = create_calendar_features(df)

    # Run all seasonality analyses.
    hourly_profile = analyze_hourly_pattern(df)

    weekday_profile = analyze_weekday_pattern(df)

    weekend_profile = analyze_weekend_effect(df)

    monthly_profile = analyze_monthly_pattern(df)

    yearly_trend = analyze_yearly_trend(df)

    april_profile = analyze_april_pattern(df)

    # Create charts.
    create_charts(
        hourly_profile,
        weekday_profile,
        monthly_profile,
        april_profile,
        yearly_trend,
    )

    # Print readable analysis results.
    print("\n========== HOURLY DEMAND PROFILE ==========")
    print(hourly_profile.to_string(index=False))

    print("\n========== WEEKDAY DEMAND PROFILE ==========")
    print(weekday_profile.to_string(index=False))

    print("\n========== WEEKDAY VS WEEKEND ==========")
    print(weekend_profile.to_string(index=False))

    print("\n========== MONTHLY DEMAND PROFILE ==========")
    print(monthly_profile.to_string(index=False))

    print("\n========== APRIL DEMAND BY YEAR ==========")
    print(april_profile.to_string(index=False))

    print("\n========== YEAR-MONTH TREND (LATEST 12) ==========")
    print(
        yearly_trend.tail(12).to_string(index=False)
    )

    print("\n========== OUTPUT DIRECTORY ==========")
    print(OUTPUT_DIR)

    logger.info("Seasonality analysis completed successfully.")


if __name__ == "__main__":
    main()
