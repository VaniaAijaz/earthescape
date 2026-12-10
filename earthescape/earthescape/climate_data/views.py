from accounts.decorators import analyst_or_admin_required
import pandas as pd
from django.shortcuts import render
from django.contrib import messages
from django.conf import settings
from pathlib import Path
from datetime import datetime, timedelta
from EarthScape.db import climate_collection

import csv
from django.http import HttpResponse


def _insert_new_records(records):
    """
    Insert climate records while preventing duplicates.

    A record counts as a duplicate if a record with the same
    (date, location) pair already exists in the database —
    either from a previous import of the same CSV or from an
    earlier upload. Existing records are always preserved;
    only genuinely new readings are inserted.

    Returns:
        (inserted_count, skipped_duplicate_count)
    """

    if not records:
        return 0, 0

    # Existing (day, location) pairs currently in the database
    existing_pairs = set()

    for doc in climate_collection.find(
        {},
        {"date": 1, "location": 1}
    ):
        doc_date = doc.get("date")
        doc_location = doc.get("location")

        if doc_date is None or doc_location is None:
            continue

        if hasattr(doc_date, "date"):
            doc_day = doc_date.date()
        else:
            try:
                doc_day = pd.to_datetime(
                    doc_date, errors="coerce"
                ).date()
            except Exception:
                continue

        existing_pairs.add((doc_day, str(doc_location).strip()))

    # Keep only records not already stored
    new_records = []
    skipped = 0

    seen_in_batch = set()

    for record in records:
        day = record["date"].date()
        key = (day, str(record["location"]).strip())

        if key in existing_pairs or key in seen_in_batch:
            skipped += 1
            continue

        seen_in_batch.add(key)
        new_records.append(record)

    if new_records:
        climate_collection.insert_many(new_records)

    return len(new_records), skipped


@analyst_or_admin_required
def import_sample_dataset(request):

    if request.method != "GET":
        return render(request, "upload.html")

    csv_path = (
        Path(__file__).resolve().parents[1]
        / "datasets"
        / "climate_dataset.csv"
    )

    try:
        df = pd.read_csv(csv_path)

        required_columns = [
            "date", "location", "temperature", "humidity", "co2"
        ]

        df.columns = df.columns.str.strip().str.lower()

        if not all(col in df.columns for col in required_columns):
            messages.error(request, "CSV columns are incorrect.")
            return render(request, "upload.html")

        df = df[required_columns].dropna()

        df["date"] = pd.to_datetime(
            df["date"], errors="coerce"
        )

        for col in ["temperature", "humidity", "co2"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df = df.dropna()

        records = df.to_dict(orient="records")

        for record in records:
            record["date"] = record["date"].to_pydatetime()

        if not records:
            messages.error(request, "No valid records found.")
            return render(request, "upload.html")

        inserted, skipped = _insert_new_records(records)

        if inserted and skipped:
            messages.success(
                request,
                f"{inserted} new sample climate records imported "
                f"successfully! {skipped} duplicate record(s) with "
                f"the same date and location were skipped."
            )
        elif inserted:
            messages.success(
                request,
                f"{inserted} sample climate records imported successfully!"
            )
        else:
            messages.info(
                request,
                "No new records imported — all sample records "
                "already exist in the database (same date and city)."
            )

    except Exception as e:
        messages.error(request, f"Import failed: {str(e)}")

    return render(request, "upload.html")

from django.shortcuts import render
from EarthScape.db import climate_collection


@analyst_or_admin_required
def climate_records(request):

    filters = {
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True}
    }

    # City filter
    location = request.GET.get("location", "").strip()

    if location:
        filters["location"] = location

    # Date range filter
    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")

    date_filter = {}

    try:
        if date_from:
            date_filter["$gte"] = datetime.strptime(
                date_from, "%Y-%m-%d"
            )

        if date_to:
            date_filter["$lt"] = (
                datetime.strptime(date_to, "%Y-%m-%d")
                + timedelta(days=1)
            )

        if date_filter:
            filters["date"] = date_filter

    except ValueError:
        messages.error(request, "Invalid date format.")

    # Numeric filters
    numeric_filters = {
        "temperature": ("min_temperature", "max_temperature"),
        "humidity": ("min_humidity", "max_humidity"),
        "co2": ("min_co2", "max_co2")
    }

    for field, (min_param, max_param) in numeric_filters.items():

        minimum = request.GET.get(min_param, "").strip()
        maximum = request.GET.get(max_param, "").strip()

        if minimum:
            try:
                filters[field]["$gte"] = float(minimum)
            except ValueError:
                messages.error(request, f"Invalid minimum {field} value.")

        if maximum:
            try:
                filters[field]["$lte"] = float(maximum)
            except ValueError:
                messages.error(request, f"Invalid maximum {field} value.")

    # Fetch filtered records
    records = list(
        climate_collection.find(filters).sort("date", -1)
    )

    climate_data = []

    for record in records:
        try:
            date_value = record.get("date")

            if hasattr(date_value, "strftime"):
                date_value = date_value.strftime("%Y-%m-%d")

            climate_data.append({
                "date": date_value,
                "location": record.get("location", "Unknown"),
                "temperature": float(record["temperature"]),
                "humidity": float(record["humidity"]),
                "co2": float(record["co2"])
            })

        except (ValueError, TypeError, KeyError):
            continue

    # Available cities for dropdown
    cities = sorted(
        city for city in climate_collection.distinct("location")
        if isinstance(city, str) and city.strip()
    )

    context = {
        "climate_data": climate_data,
        "total_records": len(climate_data),
        "cities": cities,

        "selected_location": location,
        "date_from": date_from,
        "date_to": date_to,

        "min_temperature": request.GET.get("min_temperature", ""),
        "max_temperature": request.GET.get("max_temperature", ""),
        "min_humidity": request.GET.get("min_humidity", ""),
        "max_humidity": request.GET.get("max_humidity", ""),
        "min_co2": request.GET.get("min_co2", ""),
        "max_co2": request.GET.get("max_co2", "")
    }

    return render(request, "climate_records.html", context)
# ==========================================
# EXPORT CLIMATE DATA
# ==========================================

@analyst_or_admin_required
def export_climate_data(request):

    records = climate_collection.find({
        "temperature": {"$exists": True},
        "humidity": {"$exists": True},
        "co2": {"$exists": True}
    }).sort("date", -1)

    response = HttpResponse(
        content_type="text/csv"
    )

    response["Content-Disposition"] = (
        'attachment; filename="EarthScape_Climate_Data.csv"'
    )

    writer = csv.writer(response)

    # CSV headings
    writer.writerow([
        "Date",
        "Location",
        "Temperature",
        "Humidity",
        "CO2"
    ])

    # Export records
    for record in records:

        date_value = record.get("date", "")

        if hasattr(date_value, "strftime"):
            date_value = date_value.strftime("%Y-%m-%d")

        writer.writerow([
            date_value,
            record.get("location", ""),
            record.get("temperature", ""),
            record.get("humidity", ""),
            record.get("co2", "")
        ])

    return response
@analyst_or_admin_required
def upload_climate_data(request):

    if request.method == "POST":

        uploaded_file = request.FILES.get("climate_file")

        if not uploaded_file:
            messages.error(request, "Please select a CSV file.")
            return render(request, "upload.html")

        if not uploaded_file.name.lower().endswith(".csv"):
            messages.error(request, "Only CSV files are allowed.")
            return render(request, "upload.html")

        try:
            df = pd.read_csv(uploaded_file)
            df.columns = df.columns.str.strip().str.lower()

            required_columns = [
                "date", "location", "temperature", "humidity", "co2"
            ]

            missing_columns = [
                col for col in required_columns if col not in df.columns
            ]

            if missing_columns:
                messages.error(
                    request,
                    f"Missing columns: {', '.join(missing_columns)}"
                )
                return render(request, "upload.html")

            df = df[required_columns].copy()
            total_records = len(df)

            if total_records == 0:
                messages.error(request, "CSV file is empty.")
                return render(request, "upload.html")

            missing_values = int(df.isna().sum().sum())

            df["location"] = (
                df["location"].fillna("").astype(str).str.strip()
            )

            location_valid = df["location"].str.contains(
                r"[A-Za-z]", regex=True, na=False
            )

            df["date"] = pd.to_datetime(
                df["date"], errors="coerce"
            )

            for col in ["temperature", "humidity", "co2"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")

            valid_mask = (
                df["date"].notna()
                & location_valid
                & (df["location"] != "")
                & df["temperature"].between(-90, 60)
                & df["humidity"].between(0, 100)
                & df["co2"].between(0, 100000)
            )

            valid_df = df[valid_mask].copy()

            duplicate_count = int(
                valid_df.duplicated(subset=required_columns).sum()
            )

            valid_df = valid_df.drop_duplicates(
                subset=required_columns,
                keep="first"
            )

            records = valid_df.to_dict(orient="records")

            for record in records:
                record["date"] = record["date"].to_pydatetime()

            if records:
                inserted, db_duplicates = _insert_new_records(records)
            else:
                inserted, db_duplicates = 0, 0

            valid_count = inserted
            rejected_count = total_records - inserted
            invalid_count = (
                rejected_count - duplicate_count - db_duplicates
            )

            validation_report = {
                "total_records": total_records,
                "valid_records": valid_count,
                "invalid_records": invalid_count if invalid_count > 0 else 0,
                "duplicate_records": duplicate_count + db_duplicates,
                "missing_values": missing_values,
                "rejected_records": rejected_count
            }

            return render(
                request,
                "upload.html",
                {"validation_report": validation_report}
            )

        except Exception as e:
            messages.error(request, f"Upload failed: {str(e)}")

    return render(request, "upload.html")
