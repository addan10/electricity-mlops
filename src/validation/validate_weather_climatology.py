"""
Validate Historical Weather Climatology.

Compares original historical weather observations against the generated
366-day x 24-hour profile.

Checks:
1. Missing values and profile coverage
2. Weather feature distributions
3. Precipitation occurrence and intensity
4. Seasonal monthly temperature pattern
5. Monthly precipitation pattern
"""

from pathlib import Path

import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SOURCE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "columbus_cleaned.csv"
)

PROFILE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "weather_climatology"
    / "historical_weather_profile.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "weather_climatology"
    / "validation"
)

LOCAL_TIMEZONE = "America/New_York"
REFERENCE_YEAR = 2024

WEATHER_COLUMNS = [
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]


# ---------------------------------------------------------
# 2. LOAD ORIGINAL AND PROFILE DATA
# ---------------------------------------------------------

def load_data():
    """Load original weather observations and generated climatology."""

    print("Loading original historical weather...")

    original = pd.read_csv(SOURCE_FILE)
    profile = pd.read_csv(PROFILE_FILE)

    timestamp_column = "UTC Time at End of Hour"
    original[timestamp_column] = pd.to_datetime(
        original[timestamp_column], utc=True, errors="coerce"
    )

    for column in WEATHER_COLUMNS:
        original[column] = pd.to_numeric(original[column], errors="coerce")
        profile[column] = pd.to_numeric(profile[column], errors="coerce")

    original = original.dropna(subset=[timestamp_column]).copy()

    original["local_timestamp"] = (
        original[timestamp_column].dt.tz_convert(LOCAL_TIMEZONE)
    )

    original["month"] = original["local_timestamp"].dt.month
    original["local_hour"] = original["local_timestamp"].dt.hour

    # Use month/day rather than raw day-of-year so leap and non-leap years
    # refer to the same calendar date.
    local_dates = original["local_timestamp"].dt.strftime("%m-%d")
    reference_dates = pd.to_datetime(
        f"{REFERENCE_YEAR}-" + local_dates,
        format="%Y-%m-%d",
        errors="coerce",
    )
    original["day_of_year"] = reference_dates.dt.dayofyear

    # Map profile day numbers back to actual 2024 calendar dates.
    profile_dates = (
        pd.Timestamp(f"{REFERENCE_YEAR}-01-01")
        + pd.to_timedelta(profile["day_of_year"] - 1, unit="D")
    )
    profile["month"] = profile_dates.dt.month

    return original, profile


# ---------------------------------------------------------
# 3. DATA QUALITY AND COVERAGE
# ---------------------------------------------------------

def validate_data_quality(original, profile):
    """Check missing values, day/hour coverage, and duplicate keys."""

    print("\n" + "=" * 65)
    print("DATA QUALITY VALIDATION")
    print("=" * 65)

    print("\nOriginal weather missing values:")
    print(original[WEATHER_COLUMNS].isna().sum().to_string())

    print("\nGenerated profile missing values:")
    print(profile[WEATHER_COLUMNS].isna().sum().to_string())

    print(f"\nProfile rows: {len(profile)}")
    print(f"Unique calendar days: {profile['day_of_year'].nunique()}")
    print(f"Unique local hours: {profile['local_hour'].nunique()}")

    duplicate_count = profile.duplicated(
        subset=["day_of_year", "local_hour"]
    ).sum()
    print(f"Duplicate day/hour keys: {duplicate_count}")

    rows_per_day = profile.groupby("day_of_year").size()
    bad_days = rows_per_day[rows_per_day != 24]

    if len(profile) != 366 * 24:
        raise ValueError("Profile must contain exactly 8,784 rows.")

    if profile["day_of_year"].nunique() != 366:
        raise ValueError("Profile must contain all 366 calendar days.")

    if profile["local_hour"].nunique() != 24:
        raise ValueError("Profile must contain all 24 local hours.")

    if duplicate_count:
        raise ValueError("Duplicate day/hour keys found.")

    if not bad_days.empty:
        raise ValueError("Some calendar days do not contain 24 hourly rows.")

    if profile[WEATHER_COLUMNS].isna().any().any():
        raise ValueError("Generated profile still contains missing weather values.")


# ---------------------------------------------------------
# 4. WEATHER DISTRIBUTION COMPARISON
# ---------------------------------------------------------

def compare_distributions(original, profile):
    """Compare means, medians, standard deviations, and ranges."""

    print("\n" + "=" * 65)
    print("WEATHER DISTRIBUTION COMPARISON")
    print("=" * 65)

    records = []

    for column in WEATHER_COLUMNS:
        records.append(
            {
                "feature": column,
                "original_mean": original[column].mean(),
                "profile_mean": profile[column].mean(),
                "original_median": original[column].median(),
                "profile_median": profile[column].median(),
                "original_std": original[column].std(),
                "profile_std": profile[column].std(),
                "original_min": original[column].min(),
                "profile_min": profile[column].min(),
                "original_max": original[column].max(),
                "profile_max": profile[column].max(),
            }
        )

    comparison = pd.DataFrame(records)
    print(comparison.round(3).to_string(index=False))

    return comparison


# ---------------------------------------------------------
# 5. PRECIPITATION VALIDATION
# ---------------------------------------------------------

def validate_precipitation(original, profile):
    """Compare rain frequency and inspect estimated precipitation fields."""

    print("\n" + "=" * 65)
    print("PRECIPITATION VALIDATION")
    print("=" * 65)

    original_precip = original["PRECTOTCORR"].dropna()
    profile_precip = profile["PRECTOTCORR"].dropna()

    original_wet = original_precip[original_precip > 0]
    profile_probability = profile["PRECTOTCORR_rain_probability"]
    profile_wet_mean = profile["PRECTOTCORR_wet_mean"]

    print(f"Original non-zero observations: {(original_precip > 0).sum():,}")
    print(f"Original zero percentage: {original_precip.eq(0).mean() * 100:.2f}%")
    print(f"Original wet-hour mean: {original_wet.mean():.4f}")
    print(f"Original precipitation mean: {original_precip.mean():.4f}")
    print(f"Profile expected precipitation mean: {profile_precip.mean():.4f}")
    print(
        "Profile average rain probability: "
        f"{profile_probability.mean() * 100:.2f}%"
    )
    print(
        "Profile average wet-hour intensity: "
        f"{profile_wet_mean.mean():.4f}"
    )
    print(f"Original precipitation maximum: {original_precip.max():.4f}")
    print(f"Profile expected precipitation maximum: {profile_precip.max():.4f}")

    # These are expected amounts, not simulated hourly rainfall events.
    print(
        "\nNote: Profile PRECTOTCORR represents expected precipitation. "
        "It is not a sequence of actual future rain events."
    )


# ---------------------------------------------------------
# 6. MONTHLY SEASONAL COMPARISON
# ---------------------------------------------------------

def compare_monthly_patterns(original, profile):
    """Compare monthly original and profile averages."""

    original_monthly = (
        original.groupby("month")[WEATHER_COLUMNS]
        .mean()
        .add_prefix("original_")
    )

    profile_monthly = (
        profile.groupby("month")[WEATHER_COLUMNS]
        .mean()
        .add_prefix("profile_")
    )

    comparison = original_monthly.join(profile_monthly).reset_index()

    print("\n" + "=" * 65)
    print("MONTHLY TEMPERATURE COMPARISON")
    print("=" * 65)
    print(
        comparison[
            ["month", "original_T2M", "profile_T2M"]
        ].round(2).to_string(index=False)
    )

    print("\nMonthly precipitation comparison:")
    print(
        comparison[
            ["month", "original_PRECTOTCORR", "profile_PRECTOTCORR"]
        ].round(4).to_string(index=False)
    )

    return comparison


# ---------------------------------------------------------
# 7. SAVE VALIDATION REPORTS
# ---------------------------------------------------------

def save_reports(distribution, monthly):
    """Save validation tables as CSV files."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    distribution.to_csv(
        OUTPUT_DIR / "weather_distribution_comparison.csv",
        index=False,
    )

    monthly.to_csv(
        OUTPUT_DIR / "monthly_weather_comparison.csv",
        index=False,
    )

    print("\nValidation reports saved:")
    print(OUTPUT_DIR)


# ---------------------------------------------------------
# 8. MAIN EXECUTION
# ---------------------------------------------------------

def main():
    """Run all weather climatology validation checks."""

    original, profile = load_data()

    validate_data_quality(original, profile)

    distribution = compare_distributions(original, profile)

    validate_precipitation(original, profile)

    monthly = compare_monthly_patterns(original, profile)

    save_reports(distribution, monthly)

    print("\nWeather climatology validation completed.")


if __name__ == "__main__":
    main()
