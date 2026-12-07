import sys
from pathlib import Path

import pandas as pd
from datetime import datetime
from sklearn.ensemble import IsolationForest

# Add project root to Python path
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

from EarthScape.db import climate_collection, alerts_collection


# Fetch climate records from MongoDB
records = list(
    climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True}
    })
)

if len(records) < 5:
    print("Not enough climate records for anomaly detection.")
    exit()


# Convert records into DataFrame
df = pd.DataFrame(records)

# Convert climate values into numeric format
for column in ["temperature", "humidity", "co2"]:
    df[column] = pd.to_numeric(df[column], errors="coerce")

df = df.dropna(
    subset=["temperature", "humidity", "co2"]
)

if len(df) < 5:
    print("Not enough valid climate records.")
    exit()


# Select climate features
X = df[["temperature", "humidity", "co2"]]


# Create Isolation Forest model
model = IsolationForest(
    contamination=0.1,
    random_state=42
)

# Train model and detect anomalies
df["anomaly"] = model.fit_predict(X)


# Save detected anomalies in MongoDB
anomaly_count = 0

for record in df.to_dict(orient="records"):

    if record["anomaly"] == -1:

        anomaly_count += 1

        alert_data = {
            "alert_type": "Climate Anomaly",
            "location": record.get("location", "Unknown"),
            "temperature": float(record["temperature"]),
            "humidity": float(record["humidity"]),
            "co2": float(record["co2"]),
            "message": "Unusual climate reading detected.",
            "detected_at": datetime.now()
        }

        alerts_collection.update_one(
            {
                "record_id": record["_id"],
                "alert_type": "Climate Anomaly"
            },
            {
                "$set": alert_data
            },
            upsert=True
        )


print("================================")
print("ANOMALY DETECTION COMPLETED")
print("================================")
print("Total Valid Records:", len(df))
print("Anomalies Detected:", anomaly_count)
print("Normal Records:", len(df) - anomaly_count)
print("Anomaly Results Saved in MongoDB!")