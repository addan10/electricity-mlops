"""
Inspect the weather climatology profile before inference implementation.
"""

import pandas as pd

path = "data/processed/weather_climatology/historical_weather_profile.csv"

df = pd.read_csv(path)

print("\n========== COLUMNS ==========")
print(df.columns.tolist())

print("\n========== FIRST 5 ROWS ==========")
print(df.head().to_string(index=False))

print("\n========== DATA TYPES ==========")
print(df.dtypes.to_string())

print("\n========== ROW COUNT ==========")
print(len(df))

print("\n========== MISSING VALUES ==========")
print(df.isna().sum().to_string())
