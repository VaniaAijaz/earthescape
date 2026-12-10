
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

MONGO_URI = "mongodb://localhost:27017/"

client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=5000
)

db = client["EarthScapeClimateDB"]

# Collections
climate_collection = db["climate_data"]
users_collection = db["users"]
alerts_collection = db["alerts"]
feedback_collection = db["feedback"]

try:
    client.admin.command("ping")
    print("MongoDB Connected Successfully!")

except (ConnectionFailure, ServerSelectionTimeoutError) as e:
    print("MongoDB Connection Failed:", e)
