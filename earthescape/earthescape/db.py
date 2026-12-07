from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

MONGO_URI = "mongodb://localhost:27017/"

try:
    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000
    )

    client.admin.command("ping")

    db = client["EarthScapeClimateDB"]

    climate_collection = db["climate_data"]
    users_collection = db["users"]
    alerts_collection = db["alerts"]
    feedback_collection = db["feedback"]

    print("MongoDB Connected Successfully!")

except ConnectionFailure as e:
    print("MongoDB Connection Failed:", e)