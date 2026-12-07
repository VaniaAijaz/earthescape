
import sys
import joblib
import pandas as pd

from pathlib import Path
from sklearn.linear_model import LinearRegression

# Project root
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(BASE_DIR))

from EarthScape.db import climate_collection


# Minimum data required for each city
MIN_RECORDS = 10
MIN_UNIQUE_DATES = 7

# Fetch climate records
records = list(
    climate_collection.find({
        "temperature": {"$exists": True},
        "date": {"$exists": True},
        "location": {"$exists": True}
    })
)

if not records:
    print("No climate records found in MongoDB.")
    sys.exit()

df = pd.DataFrame(records)

# Clean data
df["temperature"] = pd.to_numeric(
    df["temperature"], errors="coerce"
)

df["date"] = pd.to_datetime(
    df["date"], errors="coerce"
)

df["location"] = df["location"].astype(str).str.strip()

df = df.dropna(
    subset=["temperature", "date", "location"]
)

df = df[df["location"] != ""]

# Store separate models for each city
city_models = {}

print("\n========== CLIMATE MODEL TRAINING ==========")

for city, city_df in df.groupby("location"):

    city_df = city_df.sort_values("date").copy()

    unique_dates = city_df["date"].nunique()

    print(f"\nCity: {city}")
    print("Records:", len(city_df))
    print("Unique dates:", unique_dates)

    # Check whether sufficient data exists
    if (
        len(city_df) < MIN_RECORDS
        or unique_dates < MIN_UNIQUE_DATES
    ):
        print("Skipped: Not enough historical data.")
        continue

    # Convert dates into numerical values
    start_date = city_df["date"].min()
    end_date = city_df["date"].max()

    city_df["day_number"] = (
        city_df["date"] - start_date
    ).dt.days

    X = city_df[["day_number"]]
    y = city_df["temperature"]

    # Train city-specific model
    model = LinearRegression()
    model.fit(X, y)

    city_models[city] = {
        "model": model,
        "start_date": start_date,
        "end_date": end_date,
        "total_records": len(city_df)
    }

    print("Model trained successfully.")

# Save all city models
model_folder = BASE_DIR / "ml_models"
model_folder.mkdir(exist_ok=True)

model_path = model_folder / "temperature_model.pkl"

joblib.dump({
    "city_models": city_models,
    "max_forecast_days": 7
}, model_path)

print("\n========== TRAINING SUMMARY ==========")
print("Total records:", len(df))
print("Cities found:", df["location"].nunique())
print("Models trained:", len(city_models))
print("Model saved at:", model_path)

if not city_models:
    print(
        "\nWARNING: No city has enough historical data. "
        "Upload more climate records before making predictions."
    )
