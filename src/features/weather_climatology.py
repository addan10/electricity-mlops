"""
Historical Weather Climatology Generator.

Builds an estimated 366-day x 24-hour weather profile from historical
Columbus observations. The profile is a climatological estimate, NOT
an actual weather forecast.

Important:
- Historical timestamps are converted from UTC to America/New_York.
- Month/day is mapped to a leap-year reference calendar (2024), avoiding
  the one-day shift after February in non-leap years.
- Temperature and humidity variables use the median of a seasonal window.
- Precipitation uses occurrence probability and wet-hour intensity.
  PRECTOTCORR is saved as expected precipitation (probability * intensity).
- Missing values are interpolated in calendar order, not sorted by value.
- For leakage-safe backtesting, rebuild each profile using only data
  available before that forecast origin.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "LOS ALAMOS_cleaned.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "weather_climatology"
)

LOCAL_TIMEZONE = "America/New_York"
REFERENCE_YEAR = 2024
DAY_WINDOW = 7

WEATHER_COLUMNS = [
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]

# Precipitation threshold: values above zero count as wet observations.
PRECIPITATION_COLUMN = "PRECTOTCORR"


# ---------------------------------------------------------
# 2. LOAD HISTORICAL WEATHER DATA
# ---------------------------------------------------------

def load_weather_data():
    """Load cleaned historical weather and create local calendar fields."""

    print("Loading historical weather data...")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input dataset not found: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    timestamp_column = "UTC Time at End of Hour"
    required_columns = [timestamp_column, *WEATHER_COLUMNS]

    missing_columns = [
        column for column in required_columns if column not in df.columns
    ]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    # Parse source timestamps as UTC, then convert to Columbus local time.
    df[timestamp_column] = pd.to_datetime(
        df[timestamp_column], utc=True, errors="coerce"
    )

    for column in WEATHER_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=[timestamp_column]).copy()

    df["local_timestamp"] = (
        df[timestamp_column].dt.tz_convert(LOCAL_TIMEZONE)
    )

    # Map each local month/day to the corresponding day in leap year 2024.
    # This keeps March 1 aligned as March 1 in both leap and non-leap years.
    local_dates = df["local_timestamp"].dt.strftime("%m-%d")
    reference_dates = pd.to_datetime(
        f"{REFERENCE_YEAR}-" + local_dates,
        format="%Y-%m-%d",
        errors="coerce",
    )

    # A non-leap year has no February 29; actual leap-day rows map correctly.
    df["calendar_day"] = reference_dates.dt.dayofyear
    df["local_hour"] = df["local_timestamp"].dt.hour

    # Keep rows with at least one available weather feature.
    df = df.dropna(subset=WEATHER_COLUMNS, how="all").copy()

    print(f"Historical weather observations: {len(df):,}")
    print(
        "Historical local date range: "
        f"{df['local_timestamp'].min()} to "
        f"{df['local_timestamp'].max()}"
    )
    print(f"Reference calendar year: {REFERENCE_YEAR}")

    return df


# ---------------------------------------------------------
# 3. CREATE REFERENCE CALENDAR
# ---------------------------------------------------------

def create_calendar_reference():
    """Return all 366 days in the leap-year reference calendar."""

    calendar = pd.date_range(
        start=f"{REFERENCE_YEAR}-01-01",
        end=f"{REFERENCE_YEAR}-12-31",
        freq="D",
    )
    return calendar.dayofyear.to_numpy()


# ---------------------------------------------------------
# 4. BUILD HOURLY WEATHER CLIMATOLOGY
# ---------------------------------------------------------

def build_weather_profile(df):
    """
    Build a seasonal median profile for ordinary weather variables.

    For precipitation, calculate:
    - probability of precipitation in the seasonal window
    - mean amount conditional on a wet observation
    - expected precipitation = probability * wet-hour mean

    The expected amount is used as PRECTOTCORR in the final profile.
    """

    print("\nBuilding historical hourly weather profiles...")

    calendar_days = create_calendar_reference()
    historical_days = df["calendar_day"].to_numpy()
    historical_hours = df["local_hour"].to_numpy()

    profile_records = []

    for target_day in calendar_days:
        # Circular distance allows late-December observations to support
        # early-January profiles and vice versa.
        day_distance = np.abs(historical_days - target_day)
        circular_distance = np.minimum(day_distance, 366 - day_distance)
        day_mask = circular_distance <= DAY_WINDOW

        for target_hour in range(24):
            selection_mask = day_mask & (historical_hours == target_hour)
            selected = df.loc[selection_mask, WEATHER_COLUMNS]

            record = {
                "day_of_year": int(target_day),
                "local_hour": int(target_hour),
            }

            # Use medians for temperature, humidity, and water-vapour features.
            for column in WEATHER_COLUMNS:
                if column == PRECIPITATION_COLUMN:
                    continue

                valid_values = selected[column].dropna()
                record[column] = (
                    float(valid_values.median())
                    if not valid_values.empty
                    else np.nan
                )
                record[f"{column}_count"] = int(valid_values.shape[0])

            # Rainfall is intermittent; a median would usually erase it.
            precip = selected[PRECIPITATION_COLUMN].dropna()
            if precip.empty:
                rain_probability = np.nan
                wet_mean = np.nan
                expected_precip = np.nan
            else:
                wet_values = precip[precip > 0]
                rain_probability = float((precip > 0).mean())
                wet_mean = (
                    float(wet_values.mean())
                    if not wet_values.empty
                    else 0.0
                )
                expected_precip = rain_probability * wet_mean

            record["PRECTOTCORR_rain_probability"] = rain_probability
            record["PRECTOTCORR_wet_mean"] = wet_mean
            record["PRECTOTCORR"] = expected_precip
            record["PRECTOTCORR_count"] = int(precip.shape[0])

            profile_records.append(record)

    profile = pd.DataFrame(profile_records)

    expected_rows = 366 * 24
    if len(profile) != expected_rows:
        raise RuntimeError(
            f"Expected {expected_rows} rows, generated {len(profile)}."
        )

    print(f"Generated profile rows: {len(profile):,}")
    return profile


# ---------------------------------------------------------
# 5. FILL MISSING PROFILE VALUES IN CALENDAR ORDER
# ---------------------------------------------------------

def fill_missing_profile_values(profile):
    """
    Interpolate missing values along calendar days for each local hour.

    IMPORTANT: sort_index() preserves calendar order. Sorting values would
    incorrectly move cold/hot values to unrelated dates.
    """

    print("\nChecking missing climatology values...")
    profile = profile.copy()

    columns_to_fill = [
        *[c for c in WEATHER_COLUMNS if c != PRECIPITATION_COLUMN],
        "PRECTOTCORR",
        "PRECTOTCORR_rain_probability",
        "PRECTOTCORR_wet_mean",
    ]

    for column in columns_to_fill:
        missing_before = int(profile[column].isna().sum())

        for hour in range(24):
            # Keep original row indices, which represent calendar order.
            hour_mask = profile["local_hour"] == hour
            hour_values = profile.loc[hour_mask, column].sort_index()

            filled_values = hour_values.interpolate(
                method="linear",
                limit_direction="both",
            )

            profile.loc[hour_values.index, column] = filled_values.to_numpy()

        missing_after = int(profile[column].isna().sum())

        print(
            f"{column}: missing before={missing_before}, "
            f"missing after={missing_after}"
        )

        if missing_after > 0:
            raise ValueError(f"Could not fill all missing values for {column}.")

    # Clamp probability to its valid range and prevent negative rainfall.
    profile["PRECTOTCORR_rain_probability"] = (
        profile["PRECTOTCORR_rain_probability"].clip(0, 1)
    )
    profile["PRECTOTCORR_wet_mean"] = (
        profile["PRECTOTCORR_wet_mean"].clip(lower=0)
    )
    profile["PRECTOTCORR"] = profile["PRECTOTCORR"].clip(lower=0)

    return profile


# ---------------------------------------------------------
# 6. SAVE PROFILE
# ---------------------------------------------------------

def save_weather_profile(profile):
    """Save the generated climatology CSV."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / "historical_weather_profile.csv"

    profile.to_csv(output_file, index=False)

    print("\nWeather profile saved:")
    print(output_file)


# ---------------------------------------------------------
# 7. DISPLAY SUMMARY
# ---------------------------------------------------------

def display_summary(profile):
    """Display profile coverage and weather feature statistics."""

    print("\n" + "=" * 65)
    print("HISTORICAL WEATHER CLIMATOLOGY SUMMARY")
    print("=" * 65)

    print(f"Total profile records: {len(profile):,}")
    print(f"Unique calendar days: {profile['day_of_year'].nunique()}")
    print(f"Unique local hours: {profile['local_hour'].nunique()}")

    print("\nWeather feature summary:")
    print(profile[WEATHER_COLUMNS].describe().round(3))

    print("\nPrecipitation profile summary:")
    print(
        profile[
            [
                "PRECTOTCORR",
                "PRECTOTCORR_rain_probability",
                "PRECTOTCORR_wet_mean",
            ]
        ].describe().round(4)
    )

    print("\nFirst 10 profile records:")
    print(
        profile[
            ["day_of_year", "local_hour", *WEATHER_COLUMNS]
        ].head(10).to_string(index=False)
    )


# ---------------------------------------------------------
# 8. MAIN EXECUTION
# ---------------------------------------------------------

def main():
    """Run the historical weather climatology generation pipeline."""

    print("\nStarting weather climatology generation...")

    historical_df = load_weather_data()
    profile = build_weather_profile(historical_df)
    profile = fill_missing_profile_values(profile)

    save_weather_profile(profile)
    display_summary(profile)

    print("\nWeather climatology generation completed successfully.")


if __name__ == "__main__":
    main()
