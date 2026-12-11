
import pandas as pd

from datetime import datetime
from bson import ObjectId
from bson.errors import InvalidId

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User
from django.utils import timezone

from accounts.decorators import (
    analyst_or_admin_required,
    admin_required,
    normal_user_required,
    any_authenticated_required,
)

from alerts.emails import send_climate_alert_email
from alerts.thresholds import get_thresholds, save_thresholds, THRESHOLD_META


from EarthScape.db import (
    climate_collection,
    users_collection,
    alerts_collection,
    feedback_collection,
    thresholds_collection,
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


@admin_required
def admin_dashboard(request):

    try:
        climate_collection.find_one({})
    except Exception:
        return render(request, "admin_dashboard.html", {
            "total_records": 0, "avg_temperature": 0,
            "avg_humidity": 0, "avg_co2": 0,
            "total_users": 0, "total_admins": 0,
            "total_analysts": 0, "total_alerts": 0,
            "total_feedback": 0,
            "chart_data": {"dates": [], "cities": {}, "humidity_distribution": {}, "co2_readings": []},
            "db_error": "MongoDB connection unavailable."
        })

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
# (persistence / climatology blend — no extrapolation)
# ==========================================

# --- Prediction configuration ---
MAX_FORECAST_DAYS = 7      # furthest date ahead of TODAY that is offered
RECENT_WINDOW = 7          # latest observations used for the persistence mean
MIN_UNIQUE_DATES = 3       # minimum distinct days of data for a city
STALE_WARNING_DAYS = 3     # data older than this triggers a freshness warning
STALE_SEVERE_DAYS = 14     # data older than this triggers a strong limitation notice


def _load_city_series():
    """
    Build a per-city chronological series of daily mean temperatures
    from the climate_data MongoDB collection.

    Returns:
        {city: [(datetime_date, mean_temp), ...]} sorted by date
    """

    records = climate_collection.find({
        "temperature": {"$exists": True},
        "date": {"$exists": True},
        "location": {"$exists": True}
    })

    city_daily = {}

    for record in records:
        try:
            date_value = pd.to_datetime(
                record.get("date"), errors="coerce"
            )

            if pd.isna(date_value):
                continue

            city = str(record["location"]).strip()

            if not city:
                continue

            # One date key per calendar day (multiple same-day
            # readings are averaged later)
            day = date_value.normalize()

            city_daily.setdefault(city, {}).setdefault(
                day, []
            ).append(float(record["temperature"]))

        except (ValueError, TypeError, KeyError):
            continue

    series = {}

    for city, days in city_daily.items():
        rows = [
            (day, sum(temps) / len(temps))
            for day, temps in days.items()
        ]
        rows.sort(key=lambda r: r[0])
        series[city] = rows

    return series


def _persistence_forecast(rows):
    """
    Persistence / climatology blend.

    The estimate is a weighted blend of:
      - the mean of the latest RECENT_WINDOW observations, and
      - the all-time city mean (climatology).

    With little data the estimate leans toward the overall mean;
    as more history accumulates it leans toward recent conditions.
    No trend is extrapolated, so the value can never drift the way
    the old Linear Regression day-count model did.
    """

    n = len(rows)
    recent_n = min(RECENT_WINDOW, n)

    recent_mean = sum(t for _, t in rows[-recent_n:]) / recent_n
    overall_mean = sum(t for _, t in rows) / n

    # Confidence in the recent window grows with history size
    weight_recent = n / (n + 5)

    return round(
        (weight_recent * recent_mean)
        + ((1 - weight_recent) * overall_mean),
        1
    )


def _backtest(rows):
    """
    Walk-forward (chronological) evaluation.

    The most recent observations are held out. For every held-out
    day, a forecast is produced using ONLY the data that came
    before it, then compared with the actual value. The reported
    MAE is therefore an out-of-sample error, never training error.

    Requires at least 6 daily points; otherwise returns None.
    """

    n = len(rows)

    if n < 6:
        return None

    holdout_start = max(3, n - 3)

    errors = []

    for i in range(holdout_start, n):
        history = rows[:i]
        predicted = _persistence_forecast(history)
        errors.append(abs(predicted - rows[i][1]))

    if not errors:
        return None

    mae = round(sum(errors) / len(errors), 2)

    return {
        "mae": mae,
        "points": len(errors)
    }


@analyst_or_admin_required
def temperature_prediction(request):

    prediction = None
    selected_date = None
    selected_city = None
    error = None

    last_observation_date = None
    records_used = 0
    data_age_days = None
    staleness_warning = None
    staleness_severe = False
    backtest = None

    # Load per-city chronological series
    city_series = _load_city_series()

    # Cities eligible for prediction (enough distinct days)
    city_list = sorted(
        city
        for city, rows in city_series.items()
        if len(rows) >= MIN_UNIQUE_DATES
    )

    if request.method == "POST":

        selected_date = request.POST.get("prediction_date")
        selected_city = request.POST.get("location")

        try:
            if not selected_city:
                raise ValueError("Please select a city.")

            if not selected_date:
                raise ValueError("Please select a prediction date.")

            future_date = datetime.strptime(
                selected_date, "%Y-%m-%d"
            ).date()

            # Timezone-aware "today" (Asia/Karachi per settings)
            today = timezone.localdate()

            days_ahead = (future_date - today).days

            if days_ahead < 0:
                raise ValueError(
                    "Please select today or a future date."
                )

            if not city_series:
                raise ValueError(
                    "No climate data available. Please upload "
                    "records first."
                )

            if selected_city not in city_list:
                raise ValueError(
                    f"Insufficient historical data for "
                    f"{selected_city}. At least "
                    f"{MIN_UNIQUE_DATES} different dates with "
                    f"readings are required."
                )

            rows = city_series[selected_city]
            records_used = len(rows)

            last_obs = rows[-1][0]
            last_observation_date = last_obs.strftime("%Y-%m-%d")
            data_age_days = (today - last_obs.date()).days

            # Forecast from the persistence/climatology blend
            prediction = _persistence_forecast(rows)

            # Freshness checks
            if data_age_days > STALE_SEVERE_DAYS:
                staleness_warning = (
                    f"Warning: the latest observation for "
                    f"{selected_city} is {data_age_days} days old "
                    f"({last_observation_date}). This estimate is "
                    f"NOT a reliable forecast for {selected_date} — "
                    f"it reflects historical conditions only. "
                    f"Upload recent records to improve accuracy."
                )
                staleness_severe = True

            elif data_age_days > STALE_WARNING_DAYS:
                staleness_warning = (
                    f"Note: the latest observation for "
                    f"{selected_city} is {data_age_days} days old "
                    f"({last_observation_date}). Treat this estimate "
                    f"with caution."
                )

            # Out-of-sample (walk-forward) evaluation
            backtest = _backtest(rows)

        except ValueError as e:
            error = str(e)

        except Exception as e:
            error = f"Prediction failed: {str(e)}"

    context = {
        "prediction": prediction,
        "selected_date": selected_date,
        "selected_city": selected_city,
        "city_list": city_list,
        "error": error,
        "last_observation_date": last_observation_date,
        "records_used": records_used,
        "data_age_days": data_age_days,
        "staleness_warning": staleness_warning,
        "staleness_severe": staleness_severe,
        "backtest_mae": backtest["mae"] if backtest else None,
        "backtest_points": backtest["points"] if backtest else 0
    }

    return render(request, "prediction.html", context)


# ==========================================
# 4. CLIMATE ALERTS
# ==========================================
# ==========================================
# AUTOMATIC CLIMATE ALERT GENERATOR
# ==========================================

def generate_climate_alerts():

    # Load current thresholds from DB (falls back to defaults if never saved)
    t = get_thresholds()

    records = climate_collection.find({
        "temperature": {"$exists": True},
        "humidity":    {"$exists": True},
        "co2":         {"$exists": True},
        "location":    {"$exists": True}
    })

    generated_count = 0
    new_alert_docs  = []

    for record in records:

        try:
            temperature = float(record["temperature"])
            humidity    = float(record["humidity"])
            co2         = float(record["co2"])
            location    = str(record["location"]).strip()

            alerts_to_generate = []

            # ── Temperature ───────────────────────────────────────────
            if temperature > t["temp_critical_above"]:
                alerts_to_generate.append({
                    "alert_code": "HIGH_TEMPERATURE_CRITICAL",
                    "severity":   "Critical",
                    "message": (
                        f"Critical Temperature! {location} is "
                        f"{temperature}°C (threshold: >{t['temp_critical_above']}°C)."
                    )
                })
            elif temperature > t["temp_warning_above"]:
                alerts_to_generate.append({
                    "alert_code": "HIGH_TEMPERATURE_WARNING",
                    "severity":   "Warning",
                    "message": (
                        f"High Temperature Warning. {location} is "
                        f"{temperature}°C (threshold: >{t['temp_warning_above']}°C)."
                    )
                })

            if temperature < t["temp_warning_below"]:
                alerts_to_generate.append({
                    "alert_code": "LOW_TEMPERATURE_WARNING",
                    "severity":   "Warning",
                    "message": (
                        f"Low Temperature Warning. {location} is "
                        f"{temperature}°C (threshold: <{t['temp_warning_below']}°C)."
                    )
                })

            # ── Humidity ──────────────────────────────────────────────
            if humidity > t["humidity_critical_above"]:
                alerts_to_generate.append({
                    "alert_code": "HIGH_HUMIDITY_CRITICAL",
                    "severity":   "Critical",
                    "message": (
                        f"Critical Humidity! {location} is "
                        f"{humidity}% (threshold: >{t['humidity_critical_above']}%)."
                    )
                })
            elif humidity > t["humidity_warning_above"]:
                alerts_to_generate.append({
                    "alert_code": "HIGH_HUMIDITY_WARNING",
                    "severity":   "Warning",
                    "message": (
                        f"High Humidity Warning. {location} is "
                        f"{humidity}% (threshold: >{t['humidity_warning_above']}%)."
                    )
                })

            if humidity < t["humidity_critical_below"]:
                alerts_to_generate.append({
                    "alert_code": "LOW_HUMIDITY_CRITICAL",
                    "severity":   "Critical",
                    "message": (
                        f"Critical Low Humidity! {location} is "
                        f"{humidity}% (threshold: <{t['humidity_critical_below']}%)."
                    )
                })
            elif humidity < t["humidity_warning_below"]:
                alerts_to_generate.append({
                    "alert_code": "LOW_HUMIDITY_WARNING",
                    "severity":   "Warning",
                    "message": (
                        f"Low Humidity Warning. {location} is "
                        f"{humidity}% (threshold: <{t['humidity_warning_below']}%)."
                    )
                })

            # ── CO₂ ───────────────────────────────────────────────────
            if co2 > t["co2_critical_above"]:
                alerts_to_generate.append({
                    "alert_code": "HIGH_CO2_CRITICAL",
                    "severity":   "Critical",
                    "message": (
                        f"Critical CO₂ Level! {location} is "
                        f"{co2} ppm (threshold: >{t['co2_critical_above']} ppm)."
                    )
                })
            elif co2 > t["co2_warning_above"]:
                alerts_to_generate.append({
                    "alert_code": "HIGH_CO2_WARNING",
                    "severity":   "Warning",
                    "message": (
                        f"High CO₂ Warning. {location} is "
                        f"{co2} ppm (threshold: >{t['co2_warning_above']} ppm)."
                    )
                })

            # ── Persist (upsert — no duplicates per record+code) ──────
            for alert in alerts_to_generate:

                doc = {
                    "alert_type":       "Climate Alert",
                    "source_record_id": record["_id"],
                    "location":         location,
                    "temperature":      temperature,
                    "humidity":         humidity,
                    "co2":              co2,
                    "severity":         alert["severity"],
                    "alert_code":       alert["alert_code"],
                    "message":          alert["message"],
                    "detected_at":      datetime.now()
                }

                result = alerts_collection.update_one(
                    {
                        "source_record_id": record["_id"],
                        "alert_code":       alert["alert_code"]
                    },
                    {"$setOnInsert": doc},
                    upsert=True
                )

                if result.upserted_id:
                    generated_count += 1
                    new_alert_docs.append(doc)

        except (ValueError, TypeError, KeyError):
            continue

    return generated_count, new_alert_docs


# ==========================================
# 4. CLIMATE ALERTS
# ==========================================

@analyst_or_admin_required
def climate_alerts(request):

    # Automatically check climate records; get newly inserted alerts
    generated_count, new_alert_docs = generate_climate_alerts()

    # Send email digest for any brand-new alerts (non-blocking on failure)
    if new_alert_docs:
        send_climate_alert_email(new_alert_docs)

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



# ==========================================
# 7. ADMIN ALERTS MANAGEMENT
# ==========================================

@admin_required
def manage_alerts(request):

    selected_severity = request.GET.get("severity", "")

    query = {
        "alert_type": {
            "$in": ["Climate Anomaly", "Climate Alert"]
        }
    }

    if selected_severity:
        query["severity"] = selected_severity

    alerts = list(
        alerts_collection.find(query).sort("detected_at", -1)
    )

    alert_data = []

    for alert in alerts:

        detected_at = alert.get("detected_at")

        if hasattr(detected_at, "strftime"):
            detected_at = detected_at.strftime("%Y-%m-%d %H:%M")

        alert_data.append({
            "id": str(alert["_id"]),
            "location": alert.get("location", "Unknown"),
            "alert_type": alert.get("alert_type", ""),
            "severity": alert.get("severity", "Info"),
            "temperature": alert.get("temperature", 0),
            "humidity": alert.get("humidity", 0),
            "co2": alert.get("co2", 0),
            "message": alert.get("message", ""),
            "detected_at": detected_at
        })

    context = {
        "alerts": alert_data,
        "total_alerts": len(alert_data),
        "critical_count": sum(1 for a in alert_data if a["severity"] == "Critical"),
        "warning_count": sum(1 for a in alert_data if a["severity"] == "Warning"),
        "selected_severity": selected_severity
    }

    return render(request, "manage_alerts.html", context)


@admin_required
def delete_alert(request, alert_id):

    if request.method != "POST":
        return redirect("manage_alerts")

    try:
        result = alerts_collection.delete_one({
            "_id": ObjectId(alert_id)
        })

        if result.deleted_count > 0:
            messages.success(request, "Alert deleted successfully!")
        else:
            messages.error(request, "Alert not found.")

    except (InvalidId, TypeError):
        messages.error(request, "Invalid alert ID.")

    return redirect("manage_alerts")


# ==========================================
# ALERT THRESHOLDS — CONFIGURABLE SETTINGS
# ==========================================

@admin_required
def alert_thresholds(request):
    """
    GET  — render the threshold settings form pre-filled with current values.
    POST — validate, save, and redirect back with a success/error message.
    """
    if request.method == "POST":
        try:
            save_thresholds(request.POST)
            messages.success(request, "Alert thresholds updated successfully!")
        except ValueError as e:
            messages.error(request, str(e))
        return redirect("alert_thresholds")

    thresholds = get_thresholds()

    context = {
        "thresholds":     thresholds,
        "threshold_meta": THRESHOLD_META,
    }
    return render(request, "alert_thresholds.html", context)


# ==========================================
# ANOMALY DETECTION (IN-APP)
# ==========================================

@analyst_or_admin_required
def run_anomaly_detection(request):

    if request.method != "POST":
        return redirect("climate_alerts")

    from sklearn.ensemble import IsolationForest

    records = list(
        climate_collection.find({
            "temperature": {"$exists": True},
            "humidity": {"$exists": True},
            "co2": {"$exists": True}
        })
    )

    anomaly_count = 0

    if len(records) >= 5:

        df = pd.DataFrame(records)

        for column in ["temperature", "humidity", "co2"]:
            df[column] = pd.to_numeric(df[column], errors="coerce")

        df = df.dropna(subset=["temperature", "humidity", "co2"])

        if len(df) >= 5:

            X = df[["temperature", "humidity", "co2"]]

            model = IsolationForest(
                contamination=0.1,
                random_state=42
            )

            df["anomaly"] = model.fit_predict(X)

            for record in df.to_dict(orient="records"):

                if record["anomaly"] == -1:

                    anomaly_count += 1

                    alerts_collection.update_one(
                        {
                            "source_record_id": record["_id"],
                            "alert_type": "Climate Anomaly"
                        },
                        {
                            "$setOnInsert": {
                                "source_record_id": record["_id"],
                                "alert_type": "Climate Anomaly",
                                "location": record.get("location", "Unknown"),
                                "temperature": float(record["temperature"]),
                                "humidity": float(record["humidity"]),
                                "co2": float(record["co2"]),
                                "severity": "Critical",
                                "message": "Unusual climate reading detected.",
                                "detected_at": datetime.now()
                            }
                        },
                        upsert=True
                    )

    if anomaly_count > 0:
        messages.success(
            request,
            f"Anomaly detection completed! {anomaly_count} anomalies detected."
        )
    else:
        messages.info(
            request,
            "Anomaly detection completed. No new anomalies found."
        )

    return redirect("climate_alerts")


# ==========================================
# NORMAL USER DASHBOARD (read-only + feedback)
# ==========================================

@normal_user_required
def user_dashboard(request):

    success = None
    error = None

    # Feedback submission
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

    # Read-only climate summary
    records = list(climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True},
        "location": {"$exists": True}
    }))

    valid_records = []

    for record in records:
        try:
            valid_records.append({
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

    # City-wise averages
    city_data = {}

    for r in valid_records:
        city = r["location"]
        if city not in city_data:
            city_data[city] = {
                "temperature": [], "humidity": [], "co2": []
            }
        city_data[city]["temperature"].append(r["temperature"])
        city_data[city]["humidity"].append(r["humidity"])
        city_data[city]["co2"].append(r["co2"])

    cities_summary = []

    for city, values in sorted(city_data.items()):
        cities_summary.append({
            "location": city,
            "avg_temperature": round(sum(values["temperature"]) / len(values["temperature"]), 2),
            "avg_humidity": round(sum(values["humidity"]) / len(values["humidity"]), 2),
            "avg_co2": round(sum(values["co2"]) / len(values["co2"]), 2),
            "total": len(values["temperature"])
        })

    # ---- CO2 & Humidity distribution stats ----
    # CO2 bands (ppm)
    co2_normal  = sum(1 for r in valid_records if r["co2"] <= 450)
    co2_elevated = sum(1 for r in valid_records if 450 < r["co2"] <= 1000)
    co2_high    = sum(1 for r in valid_records if r["co2"] > 1000)
    co2_min     = round(min((r["co2"] for r in valid_records), default=0), 1)
    co2_max     = round(max((r["co2"] for r in valid_records), default=0), 1)

    # Humidity bands (%)
    hum_low      = sum(1 for r in valid_records if r["humidity"] < 20)
    hum_normal   = sum(1 for r in valid_records if 20 <= r["humidity"] <= 60)
    hum_high     = sum(1 for r in valid_records if 60 < r["humidity"] <= 85)
    hum_very_high = sum(1 for r in valid_records if r["humidity"] > 85)
    hum_min      = round(min((r["humidity"] for r in valid_records), default=0), 1)
    hum_max      = round(max((r["humidity"] for r in valid_records), default=0), 1)

    # Recent critical alerts (read-only)
    recent_alerts = list(
        alerts_collection.find({
            "alert_type": {
                "$in": ["Climate Anomaly", "Climate Alert"]
            },
            "severity": "Critical"
        }).sort("detected_at", -1).limit(5)
    )

    alerts_display = []

    for alert in recent_alerts:

        detected_at = alert.get("detected_at")

        if hasattr(detected_at, "strftime"):
            detected_at = detected_at.strftime("%Y-%m-%d %H:%M")

        alerts_display.append({
            "location": alert.get("location", "Unknown"),
            "message": alert.get("message", ""),
            "detected_at": detected_at
        })

    context = {
        "total_records": total_records,
        "avg_temperature": avg_temperature,
        "avg_humidity": avg_humidity,
        "avg_co2": avg_co2,
        "cities_summary": cities_summary,
        "recent_alerts": alerts_display,
        "success": success,
        "error": error,
        # CO2 stats
        "co2_normal": co2_normal,
        "co2_elevated": co2_elevated,
        "co2_high": co2_high,
        "co2_min": co2_min,
        "co2_max": co2_max,
        # Humidity stats
        "hum_low": hum_low,
        "hum_normal": hum_normal,
        "hum_high": hum_high,
        "hum_very_high": hum_very_high,
        "hum_min": hum_min,
        "hum_max": hum_max,
    }

    return render(request, "user_dashboard.html", context)


# ==========================================
# NORMAL USER — TEMPERATURE PREDICTION
# Same engine as analyst view; renders inside
# user_dashboard layout (no analyst sidebar).
# ==========================================

@normal_user_required
def user_prediction(request):

    prediction            = None
    selected_date         = None
    selected_city         = None
    pred_error            = None
    last_observation_date = None
    records_used          = 0
    data_age_days         = None
    staleness_warning     = None
    staleness_severe      = False
    backtest              = None

    city_series = _load_city_series()
    city_list   = sorted(
        city for city, rows in city_series.items()
        if len(rows) >= MIN_UNIQUE_DATES
    )

    if request.method == "POST":
        selected_date = request.POST.get("prediction_date", "").strip()
        selected_city = request.POST.get("location", "").strip()

        try:
            if not selected_city:
                raise ValueError("Please select a city.")
            if not selected_date:
                raise ValueError("Please select a prediction date.")

            future_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
            today       = timezone.localdate()
            days_ahead  = (future_date - today).days

            if days_ahead < 0:
                raise ValueError("Please select today or a future date.")
            if not city_series:
                raise ValueError("No climate data available. Please contact an admin.")
            if selected_city not in city_list:
                raise ValueError(
                    f"Insufficient data for {selected_city}. "
                    f"At least {MIN_UNIQUE_DATES} different dates required."
                )

            rows         = city_series[selected_city]
            records_used = len(rows)
            last_obs     = rows[-1][0]
            last_observation_date = last_obs.strftime("%Y-%m-%d")
            data_age_days = (today - last_obs.date()).days

            prediction = _persistence_forecast(rows)

            if data_age_days > STALE_SEVERE_DAYS:
                staleness_warning = (
                    f"Warning: latest observation for {selected_city} is "
                    f"{data_age_days} days old ({last_observation_date}). "
                    f"This estimate reflects historical conditions only."
                )
                staleness_severe = True
            elif data_age_days > STALE_WARNING_DAYS:
                staleness_warning = (
                    f"Note: latest observation for {selected_city} is "
                    f"{data_age_days} days old. Treat this estimate with caution."
                )

            backtest = _backtest(rows)

        except ValueError as e:
            pred_error = str(e)
        except Exception as e:
            pred_error = f"Prediction failed: {str(e)}"

    # ---- also rebuild the full user_dashboard context ----
    records = list(climate_collection.find({
        "temperature": {"$exists": True},
        "humidity":    {"$exists": True},
        "co2":         {"$exists": True},
        "location":    {"$exists": True}
    }))

    valid_records = []
    for record in records:
        try:
            valid_records.append({
                "location":    str(record["location"]).strip(),
                "temperature": float(record["temperature"]),
                "humidity":    float(record["humidity"]),
                "co2":         float(record["co2"])
            })
        except (ValueError, TypeError, KeyError):
            continue

    total_records = len(valid_records)
    if total_records:
        avg_temperature = round(sum(r["temperature"] for r in valid_records) / total_records, 2)
        avg_humidity    = round(sum(r["humidity"]    for r in valid_records) / total_records, 2)
        avg_co2         = round(sum(r["co2"]         for r in valid_records) / total_records, 2)
    else:
        avg_temperature = avg_humidity = avg_co2 = 0

    city_data = {}
    for r in valid_records:
        city = r["location"]
        if city not in city_data:
            city_data[city] = {"temperature": [], "humidity": [], "co2": []}
        city_data[city]["temperature"].append(r["temperature"])
        city_data[city]["humidity"].append(r["humidity"])
        city_data[city]["co2"].append(r["co2"])

    cities_summary = [
        {
            "location":        city,
            "avg_temperature": round(sum(v["temperature"]) / len(v["temperature"]), 2),
            "avg_humidity":    round(sum(v["humidity"])    / len(v["humidity"]),    2),
            "avg_co2":         round(sum(v["co2"])         / len(v["co2"]),         2),
            "total":           len(v["temperature"]),
        }
        for city, v in sorted(city_data.items())
    ]

    co2_normal   = sum(1 for r in valid_records if r["co2"] <= 450)
    co2_elevated = sum(1 for r in valid_records if 450 < r["co2"] <= 1000)
    co2_high     = sum(1 for r in valid_records if r["co2"] > 1000)
    co2_min      = round(min((r["co2"] for r in valid_records), default=0), 1)
    co2_max      = round(max((r["co2"] for r in valid_records), default=0), 1)

    hum_low       = sum(1 for r in valid_records if r["humidity"] < 20)
    hum_normal    = sum(1 for r in valid_records if 20 <= r["humidity"] <= 60)
    hum_high      = sum(1 for r in valid_records if 60 < r["humidity"] <= 85)
    hum_very_high = sum(1 for r in valid_records if r["humidity"] > 85)
    hum_min       = round(min((r["humidity"] for r in valid_records), default=0), 1)
    hum_max       = round(max((r["humidity"] for r in valid_records), default=0), 1)

    recent_alerts = list(
        alerts_collection.find({
            "alert_type": {"$in": ["Climate Anomaly", "Climate Alert"]},
            "severity":   "Critical"
        }).sort("detected_at", -1).limit(5)
    )
    alerts_display = []
    for alert in recent_alerts:
        detected_at = alert.get("detected_at")
        if hasattr(detected_at, "strftime"):
            detected_at = detected_at.strftime("%Y-%m-%d %H:%M")
        alerts_display.append({
            "location":    alert.get("location", "Unknown"),
            "message":     alert.get("message", ""),
            "detected_at": detected_at,
        })

    context = {
        # dashboard stats
        "total_records":   total_records,
        "avg_temperature": avg_temperature,
        "avg_humidity":    avg_humidity,
        "avg_co2":         avg_co2,
        "cities_summary":  cities_summary,
        "recent_alerts":   alerts_display,
        "success": None,
        "error":   None,
        "co2_normal": co2_normal, "co2_elevated": co2_elevated,
        "co2_high": co2_high, "co2_min": co2_min, "co2_max": co2_max,
        "hum_low": hum_low, "hum_normal": hum_normal,
        "hum_high": hum_high, "hum_very_high": hum_very_high,
        "hum_min": hum_min, "hum_max": hum_max,
        # prediction results
        "pred_active":          True,          # tells template to show prediction section
        "prediction":           prediction,
        "selected_date":        selected_date,
        "selected_city":        selected_city,
        "city_list":            city_list,
        "pred_error":           pred_error,
        "last_observation_date": last_observation_date,
        "records_used":         records_used,
        "data_age_days":        data_age_days,
        "staleness_warning":    staleness_warning,
        "staleness_severe":     staleness_severe,
        "backtest_mae":         backtest["mae"]    if backtest else None,
        "backtest_points":      backtest["points"] if backtest else 0,
    }

    return render(request, "user_dashboard.html", context)
