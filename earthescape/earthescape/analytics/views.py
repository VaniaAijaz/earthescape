
import pandas as pd
import joblib

from pathlib import Path
from datetime import datetime
from bson import ObjectId
from bson.errors import InvalidId

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User

from accounts.decorators import (
    analyst_or_admin_required,
    admin_required
)


from EarthScape.db import (
    climate_collection,
    users_collection,
    alerts_collection,
    feedback_collection
)


# ==========================================
# 1. DASHBOARD
# ==========================================
@analyst_or_admin_required
def dashboard(request):

    records = list(climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True},
        "location": {"$exists": True},
        "date": {"$exists": True}
    }))

    valid_records = []

    for record in records:
        try:
            date_value = pd.to_datetime(
                record.get("date"), errors="coerce"
            )

            if pd.isna(date_value):
                continue

            valid_records.append({
                "date": date_value.strftime("%Y-%m-%d"),
                "location": str(record["location"]).strip(),
                "temperature": float(record["temperature"]),
                "humidity": float(record["humidity"]),
                "co2": float(record["co2"])
            })

        except (ValueError, TypeError, KeyError):
            continue

    # Summary calculations
    total_records = len(valid_records)

    if total_records > 0:
        avg_temperature = round(
            sum(r["temperature"] for r in valid_records) / total_records, 2
        )

        avg_humidity = round(
            sum(r["humidity"] for r in valid_records) / total_records, 2
        )

        avg_co2 = round(
            sum(r["co2"] for r in valid_records) / total_records, 2
        )
    else:
        avg_temperature = 0
        avg_humidity = 0
        avg_co2 = 0

    # Group records city-wise and date-wise
    grouped_data = {}

    for record in valid_records:
        city = record["location"]
        date = record["date"]

        if city not in grouped_data:
            grouped_data[city] = {}

        if date not in grouped_data[city]:
            grouped_data[city][date] = {
                "temperatures": [],
                "humidities": [],
                "co2_values": []
            }

        grouped_data[city][date]["temperatures"].append(
            record["temperature"]
        )
        grouped_data[city][date]["humidities"].append(
            record["humidity"]
        )
        grouped_data[city][date]["co2_values"].append(
            record["co2"]
        )

    # All unique dates in sorted order
    all_dates = sorted({
        date
        for city_data in grouped_data.values()
        for date in city_data.keys()
    })

    # Prepare separate chart data for each city
    cities_data = {}

    for city, date_records in grouped_data.items():

        cities_data[city] = {
            "temperatures": [],
            "humidities": [],
            "co2_values": []
        }

        for date in all_dates:

            if date in date_records:
                data = date_records[date]

                cities_data[city]["temperatures"].append(
                    round(sum(data["temperatures"]) / len(data["temperatures"]), 2)
                )

                cities_data[city]["humidities"].append(
                    round(sum(data["humidities"]) / len(data["humidities"]), 2)
                )

                cities_data[city]["co2_values"].append(
                    round(sum(data["co2_values"]) / len(data["co2_values"]), 2)
                )

            else:
                cities_data[city]["temperatures"].append(None)
                cities_data[city]["humidities"].append(None)
                cities_data[city]["co2_values"].append(None)

    # Prepare Temperature Bar Chart data (city-wise averages)
    city_names = sorted(set(r["location"] for r in valid_records))

    temperature_values = []

    for city in city_names:
        city_temperatures = [
            r["temperature"]
            for r in valid_records
            if r["location"] == city
        ]

        temperature_values.append(
            round(sum(city_temperatures) / len(city_temperatures), 2)
        )

    # Prepare Humidity Pie Chart data
    low_humidity = sum(
        1 for r in valid_records if r["humidity"] <= 30
    )

    moderate_humidity = sum(
        1 for r in valid_records
        if 30 < r["humidity"] <= 60
    )

    high_humidity = sum(
        1 for r in valid_records if r["humidity"] > 60
    )

    # Prepare CO2 Histogram data (all actual readings)
    co2_raw_values = [
        r["co2"] for r in valid_records
    ]
    # Humidity distribution for Pie Chart
    humidity_distribution = {
        "Low (0-30%)": 0,
        "Moderate (30-60%)": 0,
        "High (60-80%)": 0,
        "Very High (80-100%)": 0
    }

    # Raw CO2 values for Histogram
    co2_readings = []

    for record in valid_records:

        humidity = record["humidity"]
        co2_readings.append(record["co2"])

        if 0 <= humidity < 30:
            humidity_distribution["Low (0-30%)"] += 1

        elif 30 <= humidity < 60:
            humidity_distribution["Moderate (30-60%)"] += 1

        elif 60 <= humidity < 80:
            humidity_distribution["High (60-80%)"] += 1

        elif 80 <= humidity <= 100:
            humidity_distribution["Very High (80-100%)"] += 1
    # Final chart data
    chart_data = {
        "dates": all_dates,
        "cities": cities_data,
        "humidity_distribution": humidity_distribution,
        "co2_readings": co2_readings
    }

    context = {
        "total_records": total_records,
        "avg_temperature": avg_temperature,
        "avg_humidity": avg_humidity,
        "avg_co2": avg_co2,
        "chart_data": chart_data
    }

    return render(request, "dashboard.html", context)
from accounts.decorators import admin_required

@admin_required
def admin_dashboard(request):

    # Climate Records
    records = list(climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True},
        "location": {"$exists": True},
        "date": {"$exists": True}
    }))

    valid_records = []

    for record in records:
        try:
            date_value = pd.to_datetime(
                record.get("date"), errors="coerce"
            )

            if pd.isna(date_value):
                continue

            valid_records.append({
                "date": date_value.strftime("%Y-%m-%d"),
                "location": str(record["location"]).strip(),
                "temperature": float(record["temperature"]),
                "humidity": float(record["humidity"]),
                "co2": float(record["co2"])
            })

        except (ValueError, TypeError, KeyError):
            continue

    total_records = len(valid_records)

    if total_records:
        avg_temperature = round(
            sum(r["temperature"] for r in valid_records) / total_records, 2
        )
        avg_humidity = round(
            sum(r["humidity"] for r in valid_records) / total_records, 2
        )
        avg_co2 = round(
            sum(r["co2"] for r in valid_records) / total_records, 2
        )
    else:
        avg_temperature = 0
        avg_humidity = 0
        avg_co2 = 0

    # User Statistics (Django Database)

    total_users = User.objects.count()

    total_admins = User.objects.filter(
        is_superuser=True
    ).count()

    total_analysts = User.objects.filter(
        groups__name="Analyst"
    ).distinct().count()
    # Alerts and Feedback
    total_alerts = alerts_collection.count_documents({})
    total_feedback = feedback_collection.count_documents({})

    # Chart Data
    all_dates = sorted(set(r["date"] for r in valid_records))
    city_names = sorted(set(r["location"] for r in valid_records))

    cities_data = {}

    for city in city_names:
        cities_data[city] = {
            "temperatures": [],
            "humidities": [],
            "co2_values": []
        }

        for date in all_dates:
            daily_records = [
                r for r in valid_records
                if r["location"] == city and r["date"] == date
            ]

            if daily_records:
                cities_data[city]["temperatures"].append(
                    round(sum(r["temperature"] for r in daily_records) / len(daily_records), 2)
                )
                cities_data[city]["humidities"].append(
                    round(sum(r["humidity"] for r in daily_records) / len(daily_records), 2)
                )
                cities_data[city]["co2_values"].append(
                    round(sum(r["co2"] for r in daily_records) / len(daily_records), 2)
                )
            else:
                cities_data[city]["temperatures"].append(None)
                cities_data[city]["humidities"].append(None)
                cities_data[city]["co2_values"].append(None)

    humidity_distribution = {
        "Low (0-30%)": 0,
        "Moderate (30-60%)": 0,
        "High (60-80%)": 0,
        "Very High (80-100%)": 0
    }

    co2_readings = []

    for record in valid_records:
        humidity = record["humidity"]
        co2_readings.append(record["co2"])

        if 0 <= humidity < 30:
            humidity_distribution["Low (0-30%)"] += 1
        elif 30 <= humidity < 60:
            humidity_distribution["Moderate (30-60%)"] += 1
        elif 60 <= humidity < 80:
            humidity_distribution["High (60-80%)"] += 1
        elif 80 <= humidity <= 100:
            humidity_distribution["Very High (80-100%)"] += 1

    chart_data = {
        "dates": all_dates,
        "cities": cities_data,
        "humidity_distribution": humidity_distribution,
        "co2_readings": co2_readings
    }

    context = {
        "total_records": total_records,
        "avg_temperature": avg_temperature,
        "avg_humidity": avg_humidity,
        "avg_co2": avg_co2,
        "total_users": total_users,
        "total_admins": total_admins,
        "total_analysts": total_analysts,
        "total_alerts": total_alerts,
        "total_feedback": total_feedback,
        "chart_data": chart_data
    }

    return render(request, "admin_dashboard.html", context)


# ==========================================
# 2. DATA ANALYTICS
# ==========================================


@analyst_or_admin_required
def data_analytics(request):

    records = list(climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True}
    }))

    location_data = {}
    daily_data = {}
    monthly_data = {}

    all_temperatures = []
    all_humidities = []
    all_co2 = []

    for record in records:
        try:
            location = str(record.get("location", "Unknown")).strip()

            if not location:
                location = "Unknown"

            temperature = float(record["temperature"])
            humidity = float(record["humidity"])
            co2 = float(record["co2"])

            if location not in location_data:
                location_data[location] = {
                    "temperature": [],
                    "humidity": [],
                    "co2": [],
                    "total": 0
                }

            location_data[location]["temperature"].append(temperature)
            location_data[location]["humidity"].append(humidity)
            location_data[location]["co2"].append(co2)
            location_data[location]["total"] += 1

            all_temperatures.append(temperature)
            all_humidities.append(humidity)
            all_co2.append(co2)

            # Extract date
            date_value = record.get("date")

            if hasattr(date_value, "strftime"):
                date_label = date_value.strftime("%Y-%m-%d")

            elif isinstance(date_value, str):
                date_label = date_value[:10]
                datetime.strptime(date_label, "%Y-%m-%d")

            else:
                continue

            # Daily climate data
            if date_label not in daily_data:
                daily_data[date_label] = {
                    "temperature": [],
                    "humidity": [],
                    "co2": []
                }

            daily_data[date_label]["temperature"].append(temperature)
            daily_data[date_label]["humidity"].append(humidity)
            daily_data[date_label]["co2"].append(co2)

            # Monthly climate data
            month_label = date_label[:7]

            if month_label not in monthly_data:
                monthly_data[month_label] = {
                    "temperature": [],
                    "humidity": [],
                    "co2": []
                }

            monthly_data[month_label]["temperature"].append(temperature)
            monthly_data[month_label]["humidity"].append(humidity)
            monthly_data[month_label]["co2"].append(co2)

        except (ValueError, TypeError, KeyError):
            continue

    # Location-wise analytics
    analytics_data = []

    for location, values in location_data.items():

        total = values["total"]

        analytics_data.append({
            "location": location,
            "total": total,
            "avg_temperature": round(
                sum(values["temperature"]) / total, 2
            ),
            "avg_humidity": round(
                sum(values["humidity"]) / total, 2
            ),
            "avg_co2": round(
                sum(values["co2"]) / total, 2
            )
        })

    # Daily climate trends
    sorted_dates = sorted(daily_data.keys())

    daily_temperatures = []
    daily_humidities = []
    daily_co2 = []

    for date in sorted_dates:
        values = daily_data[date]
        total = len(values["temperature"])

        daily_temperatures.append(
            round(sum(values["temperature"]) / total, 2)
        )

        daily_humidities.append(
            round(sum(values["humidity"]) / total, 2)
        )

        daily_co2.append(
            round(sum(values["co2"]) / total, 2)
        )

    # Monthly climate trends
    sorted_months = sorted(monthly_data.keys())

    monthly_temperatures = []
    monthly_humidities = []
    monthly_co2 = []

    for month in sorted_months:
        values = monthly_data[month]
        total = len(values["temperature"])

        monthly_temperatures.append(
            round(sum(values["temperature"]) / total, 2)
        )

        monthly_humidities.append(
            round(sum(values["humidity"]) / total, 2)
        )

        monthly_co2.append(
            round(sum(values["co2"]) / total, 2)
        )

    # Overall KPI calculations
    total_records = len(all_temperatures)

    avg_temperature = (
        round(sum(all_temperatures) / total_records, 2)
        if total_records else 0
    )

    avg_humidity = (
        round(sum(all_humidities) / total_records, 2)
        if total_records else 0
    )

    avg_co2 = (
        round(sum(all_co2) / total_records, 2)
        if total_records else 0
    )

    # Correlation Analysis
    def calculate_correlation(x, y):

        if len(x) < 2 or len(y) < 2:
            return 0

        mean_x = sum(x) / len(x)
        mean_y = sum(y) / len(y)

        numerator = sum(
            (a - mean_x) * (b - mean_y)
            for a, b in zip(x, y)
        )

        denominator_x = sum(
            (a - mean_x) ** 2 for a in x
        )

        denominator_y = sum(
            (b - mean_y) ** 2 for b in y
        )

        denominator = (denominator_x * denominator_y) ** 0.5

        if denominator == 0:
            return 0

        return round(numerator / denominator, 3)

    correlation_data = {
        "temperature_humidity": calculate_correlation(
            all_temperatures, all_humidities
        ),
        "temperature_co2": calculate_correlation(
            all_temperatures, all_co2
        ),
        "humidity_co2": calculate_correlation(
            all_humidities, all_co2
        )
    }

    # Final context
    context = {
        "analytics_data": analytics_data,
        "total_locations": len(analytics_data),

        "total_records": total_records,
        "avg_temperature": avg_temperature,
        "avg_humidity": avg_humidity,
        "avg_co2": avg_co2,

        "chart_data": {
            "locations": [
                item["location"] for item in analytics_data
            ],
            "temperatures": [
                item["avg_temperature"] for item in analytics_data
            ],
            "humidities": [
                item["avg_humidity"] for item in analytics_data
            ],
            "co2_values": [
                item["avg_co2"] for item in analytics_data
            ],

            "dates": sorted_dates,
            "daily_temperatures": daily_temperatures,
            "daily_humidities": daily_humidities,
            "daily_co2": daily_co2,

            "months": sorted_months,
            "monthly_temperatures": monthly_temperatures,
            "monthly_humidities": monthly_humidities,
            "monthly_co2": monthly_co2,

            "correlations": correlation_data
        }
    }

    return render(request, "data_analytics.html", context)


# ==========================================
# 3. TEMPERATURE PREDICTION
# ==========================================

@analyst_or_admin_required
def temperature_prediction(request):

    prediction = None
    selected_date = None
    selected_city = None
    error = None

    model_path = (
        Path(__file__).resolve().parents[1]
        / "ml_models"
        / "temperature_model.pkl"
    )

    city_list = [
        "Karachi",
        "Lahore",
        "Islamabad"
    ]

    if request.method == "POST":

        selected_date = request.POST.get("prediction_date")
        selected_city = request.POST.get("location")

        try:
            if selected_city not in city_list:
                raise ValueError("Please select a valid city.")

            if not selected_date:
                raise ValueError("Please select a prediction date.")

            future_date = datetime.strptime(
                selected_date, "%Y-%m-%d"
            )

            if not model_path.exists():
                error = "Please train the ML model first."

            else:
                saved_data = joblib.load(model_path)

                city_models = saved_data.get("city_models", {})
                max_forecast_days = saved_data.get(
                    "max_forecast_days", 7
                )

                if selected_city not in city_models:
                    error = (
                        f"Insufficient historical data for "
                        f"{selected_city}. Please upload more records."
                    )

                else:
                    city_data = city_models[selected_city]

                    start_date = pd.to_datetime(
                        city_data["start_date"]
                    )

                    end_date = pd.to_datetime(
                        city_data["end_date"]
                    )

                    forecast_days = (
                        future_date - end_date.to_pydatetime()
                    ).days

                    if future_date.date() <= end_date.date():
                        error = (
                            "Please select a date after the latest "
                            "available date in the dataset."
                        )

                    elif forecast_days > max_forecast_days:
                        error = (
                            "Prediction is limited to 7 days after "
                            "the latest available data."
                        )

                    else:
                        day_number = (
                            future_date - start_date.to_pydatetime()
                        ).days

                        model = city_data["model"]

                        prediction = round(
                            float(
                                model.predict([[day_number]])[0]
                            ), 2
                        )

        except ValueError as e:
            error = str(e)

        except Exception as e:
            error = f"Prediction failed: {str(e)}"

    context = {
        "prediction": prediction,
        "selected_date": selected_date,
        "selected_city": selected_city,
        "city_list": city_list,
        "error": error
    }

    return render(request, "prediction.html", context)


# ==========================================
# 4. CLIMATE ALERTS
# ==========================================
# ==========================================
# AUTOMATIC CLIMATE ALERT GENERATOR
# ==========================================

def generate_climate_alerts():

    records = climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True},
        "location": {"$exists": True}
    })

    generated_count = 0

    for record in records:

        try:
            temperature = float(record["temperature"])
            humidity = float(record["humidity"])
            co2 = float(record["co2"])

            location = str(record["location"]).strip()

            alerts_to_generate = []

            # Temperature Alert
            if temperature > 40:
                alerts_to_generate.append({
                    "alert_code": "HIGH_TEMPERATURE",
                    "severity": "Critical",
                    "message": (
                        f"High Temperature Alert! "
                        f"{location} temperature is {temperature}°C."
                    )
                })

            # High Humidity Alert
            if humidity > 85:
                alerts_to_generate.append({
                    "alert_code": "HIGH_HUMIDITY",
                    "severity": "Warning",
                    "message": (
                        f"High Humidity Alert! "
                        f"{location} humidity is {humidity}%."
                    )
                })

            # Low Humidity Alert
            if humidity < 20:
                alerts_to_generate.append({
                    "alert_code": "LOW_HUMIDITY",
                    "severity": "Warning",
                    "message": (
                        f"Low Humidity Alert! "
                        f"{location} humidity is {humidity}%."
                    )
                })

            # CO2 Alert
            if co2 > 1000:
                alerts_to_generate.append({
                    "alert_code": "HIGH_CO2",
                    "severity": "Critical",
                    "message": (
                        f"High CO2 Alert! "
                        f"{location} CO2 level is {co2} ppm."
                    )
                })

            # Save alerts without duplicates
            for alert in alerts_to_generate:

                result = alerts_collection.update_one(
                    {
                        "source_record_id": record["_id"],
                        "alert_code": alert["alert_code"]
                    },
                    {
                        "$setOnInsert": {
                            "alert_type": "Climate Alert",
                            "source_record_id": record["_id"],
                            "location": location,
                            "temperature": temperature,
                            "humidity": humidity,
                            "co2": co2,
                            "severity": alert["severity"],
                            "alert_code": alert["alert_code"],
                            "message": alert["message"],
                            "detected_at": datetime.now()
                        }
                    },
                    upsert=True
                )

                if result.upserted_id:
                    generated_count += 1

        except (ValueError, TypeError, KeyError):
            continue

    return generated_count
# ==========================================
# 4. CLIMATE ALERTS
# ==========================================

@analyst_or_admin_required
def climate_alerts(request):

    # Automatically check climate records
    generated_count = generate_climate_alerts()

    alerts = list(
        alerts_collection.find({
            "alert_type": {
                "$in": ["Climate Anomaly", "Climate Alert"]
            }
        }).sort("detected_at", -1)
    )

    alert_data = []

    for alert in alerts:

        alert_data.append({
            "location": alert.get("location", "Unknown"),
            "temperature": alert.get("temperature", 0),
            "humidity": alert.get("humidity", 0),
            "co2": alert.get("co2", 0),
            "message": alert.get("message", ""),
            "severity": alert.get("severity", "Info"),
            "detected_at": alert.get("detected_at")
        })
    critical_count = sum(
        1 for alert in alert_data
        if alert["severity"] == "Critical"
    )

    warning_count = sum(
        1 for alert in alert_data
        if alert["severity"] == "Warning"
    )
    context = {
        "alerts": alert_data,
        "total_alerts": len(alert_data),
        "generated_count": generated_count,
        "critical_count": critical_count,
        "warning_count": warning_count
    }

    return render(request, "alerts.html", context)


# ==========================================
# 5. FEEDBACK AND SUPPORT
# ==========================================

@analyst_or_admin_required
def feedback_support(request):

    success = None
    error = None

    if request.method == "POST":

        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        category = request.POST.get("category", "").strip()
        message = request.POST.get("message", "").strip()

        if not name or not email or not category or not message:
            error = "Please fill in all fields."

        else:
            try:
                feedback_collection.insert_one({
                    "name": name,
                    "email": email,
                    "category": category,
                    "message": message,
                    "created_at": datetime.now()
                })

                success = "Your feedback has been submitted successfully!"

            except Exception as e:
                error = f"Submission failed: {str(e)}"

    context = {
        "success": success,
        "error": error
    }

    return render(request, "feedback.html", context)

# ==========================================
# 6. ADMIN FEEDBACK MANAGEMENT
# ==========================================




@admin_required
def manage_feedback(request):

    selected_category = request.GET.get("category", "")

    # Selected category ke mutabiq feedback filter
    query = {}

    if selected_category:
        query["category"] = selected_category

    feedback_list = list(
        feedback_collection.find(query).sort("created_at", -1)
    )

    # MongoDB ObjectId ko string ID mein convert karna
    for feedback in feedback_list:
        feedback["id"] = str(feedback["_id"])

    categories = feedback_collection.distinct("category")

    context = {
        "feedback_list": feedback_list,
        "total_feedback": len(feedback_list),
        "categories": categories,
        "selected_category": selected_category
    }

    return render(request, "manage_feedback.html", context)


@admin_required
def delete_feedback(request, feedback_id):

    if request.method != "POST":
        return redirect("manage_feedback")

    try:
        result = feedback_collection.delete_one({
            "_id": ObjectId(feedback_id)
        })

        if result.deleted_count > 0:
            messages.success(request, "Feedback deleted successfully!")
        else:
            messages.error(request, "Feedback not found.")

    except (InvalidId, TypeError):
        messages.error(request, "Invalid feedback ID.")

    return redirect("manage_feedback")

