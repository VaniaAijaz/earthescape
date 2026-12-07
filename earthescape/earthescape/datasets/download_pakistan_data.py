"""
Pakistan historical climate data downloader (Open-Meteo, free, no API key).

Run:  python download_pakistan_data.py
Output: pakistan_climate_data.csv  (columns: date, location, temperature, humidity, co2)

Is CSV ko apne "Upload Climate Data" page se upload karein.
"""
import time
from datetime import date, timedelta

import pandas as pd
import requests

# Cities: jitni chahiye yahan add kar sakti hain
CITIES = {
    "Karachi":   (24.8607, 67.0011),
    "Lahore":    (31.5204, 74.3587),
    "Islamabad": (33.6844, 73.0479),
    "Peshawar":  (34.0151, 71.5249),
    "Quetta":    (30.1798, 66.9750),
}

START_DATE = "2022-01-01"
# Archive data me ~5 din ka delay hota hai
END_DATE = (date.today() - timedelta(days=6)).isoformat()

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


def get_json(url, params, retries=3):
    for attempt in range(retries):
        r = requests.get(url, params=params, timeout=90)
        if r.status_code == 200:
            return r.json()
        time.sleep(3 * (attempt + 1))
    r.raise_for_status()


def hourly_to_daily(payload, columns):
    h = pd.DataFrame(payload["hourly"])
    h["time"] = pd.to_datetime(h["time"])
    h["date"] = h["time"].dt.date
    return h.groupby("date")[columns].mean().reset_index()


frames = []

for city, (lat, lon) in CITIES.items():
    print(f"Downloading {city} ...")

    # 1) Temperature + humidity
    weather = get_json(ARCHIVE_URL, {
        "latitude": lat, "longitude": lon,
        "start_date": START_DATE, "end_date": END_DATE,
        "hourly": "temperature_2m,relative_humidity_2m",
        "timezone": "Asia/Karachi",
    })
    daily = hourly_to_daily(weather, ["temperature_2m", "relative_humidity_2m"])
    daily = daily.rename(columns={
        "temperature_2m": "temperature",
        "relative_humidity_2m": "humidity",
    })

    # 2) CO2 (CAMS model data). Agar available na ho to fallback use hoga.
    try:
        air = get_json(AIR_URL, {
            "latitude": lat, "longitude": lon,
            "start_date": START_DATE, "end_date": END_DATE,
            "hourly": "carbon_dioxide",
            "timezone": "Asia/Karachi",
        })
        co2 = hourly_to_daily(air, ["carbon_dioxide"]).rename(
            columns={"carbon_dioxide": "co2"})
        daily = daily.merge(co2, on="date", how="left")
        print("   CO2: API se mila")
    except Exception as e:
        print(f"   CO2 API available nahi ({e}).")
        daily["co2"] = None

    daily["location"] = city
    frames.append(daily)
    time.sleep(1)

df = pd.concat(frames, ignore_index=True)
df["date"] = pd.to_datetime(df["date"])

# Jahan CO2 missing ho wahan approximate global-trend estimate (ESTIMATE hai, measurement nahi)
if df["co2"].isna().any():
    years = (df["date"] - pd.Timestamp("2022-01-01")).dt.days / 365.25
    estimate = 418 + 2.5 * years
    df["co2"] = df["co2"].fillna(estimate)
    print("WARNING: Kuch CO2 values approximate estimate hain, asli measurement nahi.")

df["temperature"] = df["temperature"].round(2)
df["humidity"] = df["humidity"].round(2)
df["co2"] = df["co2"].round(2)
df["date"] = df["date"].dt.strftime("%Y-%m-%d")

df = df[["date", "location", "temperature", "humidity", "co2"]]
df = df.dropna(subset=["temperature", "humidity"])
df.to_csv("pakistan_climate_data.csv", index=False)

print(f"\nDone. {len(df)} rows saved to pakistan_climate_data.csv")
print(df.groupby("location").size())
