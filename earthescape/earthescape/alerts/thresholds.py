"""
EarthScape — Alert Threshold Helpers
======================================
Single document in MongoDB (alert_thresholds collection) holds
all configurable limits.  Falls back to safe defaults if the
document has never been saved yet.

Public API:
    get_thresholds()          → dict of current values
    save_thresholds(data)     → persist a dict (validates types)
    THRESHOLD_META            → ordered list of field metadata
                                used to render the settings form
"""

from EarthScape.db import thresholds_collection

# ── Document key used as the singleton identifier ──────────────────────
_DOC_KEY = "global"

# ── Factory defaults (what ships out of the box) ───────────────────────
DEFAULTS = {
    # Temperature
    "temp_critical_above":  40.0,   # °C  → Critical alert
    "temp_warning_above":   35.0,   # °C  → Warning alert
    "temp_warning_below":    0.0,   # °C  → Warning alert (cold)

    # Humidity
    "humidity_critical_above": 90.0,  # %  → Critical
    "humidity_warning_above":  85.0,  # %  → Warning
    "humidity_warning_below":  20.0,  # %  → Warning (dry)
    "humidity_critical_below": 10.0,  # %  → Critical (very dry)

    # CO₂
    "co2_critical_above":  2000.0,  # ppm → Critical
    "co2_warning_above":   1000.0,  # ppm → Warning
}

# ── Field metadata (drives the HTML form) ──────────────────────────────
# Each entry: (field_key, label, unit, description, min_val, max_val)
THRESHOLD_META = [
    # ── Temperature ────────────────────────────────────────────────────
    {
        "group":   "Temperature",
        "icon":    "🌡",
        "color":   "#c03030",
        "fields": [
            {
                "key":   "temp_critical_above",
                "label": "Critical: Above",
                "unit":  "°C",
                "desc":  "Triggers a Critical alert when temperature exceeds this value.",
                "min":   -10, "max": 60, "step": 0.5,
            },
            {
                "key":   "temp_warning_above",
                "label": "Warning: Above",
                "unit":  "°C",
                "desc":  "Triggers a Warning alert when temperature exceeds this value.",
                "min":   -10, "max": 60, "step": 0.5,
            },
            {
                "key":   "temp_warning_below",
                "label": "Warning: Below",
                "unit":  "°C",
                "desc":  "Triggers a Warning alert when temperature drops below this value.",
                "min":   -50, "max": 30, "step": 0.5,
            },
        ]
    },
    # ── Humidity ───────────────────────────────────────────────────────
    {
        "group":   "Humidity",
        "icon":    "💧",
        "color":   "#2d6aaa",
        "fields": [
            {
                "key":   "humidity_critical_above",
                "label": "Critical: Above",
                "unit":  "%",
                "desc":  "Triggers a Critical alert when humidity exceeds this value.",
                "min":   50, "max": 100, "step": 1,
            },
            {
                "key":   "humidity_warning_above",
                "label": "Warning: Above",
                "unit":  "%",
                "desc":  "Triggers a Warning alert when humidity exceeds this value.",
                "min":   50, "max": 100, "step": 1,
            },
            {
                "key":   "humidity_warning_below",
                "label": "Warning: Below",
                "unit":  "%",
                "desc":  "Triggers a Warning alert when humidity drops below this value.",
                "min":   0, "max": 40, "step": 1,
            },
            {
                "key":   "humidity_critical_below",
                "label": "Critical: Below",
                "unit":  "%",
                "desc":  "Triggers a Critical alert when humidity drops below this value.",
                "min":   0, "max": 40, "step": 1,
            },
        ]
    },
    # ── CO₂ ────────────────────────────────────────────────────────────
    {
        "group":   "CO₂",
        "icon":    "☁",
        "color":   "#b87a10",
        "fields": [
            {
                "key":   "co2_critical_above",
                "label": "Critical: Above",
                "unit":  "ppm",
                "desc":  "Triggers a Critical alert when CO₂ exceeds this value.",
                "min":   400, "max": 50000, "step": 50,
            },
            {
                "key":   "co2_warning_above",
                "label": "Warning: Above",
                "unit":  "ppm",
                "desc":  "Triggers a Warning alert when CO₂ exceeds this value.",
                "min":   400, "max": 50000, "step": 50,
            },
        ]
    },
]


def get_thresholds() -> dict:
    """
    Return the current thresholds as a flat dict.
    Missing keys are filled from DEFAULTS so callers always
    get a complete set even before the first save.
    """
    doc = thresholds_collection.find_one({"_id": _DOC_KEY}) or {}
    result = dict(DEFAULTS)          # start from defaults
    for key in DEFAULTS:
        if key in doc:
            try:
                result[key] = float(doc[key])
            except (ValueError, TypeError):
                pass                 # keep default on bad data
    return result


def save_thresholds(data: dict) -> dict:
    """
    Validate and persist a threshold dict.

    Parameters
    ----------
    data : dict
        Raw values from a POST request (strings are coerced to float).

    Returns
    -------
    dict
        The saved, validated threshold values.

    Raises
    ------
    ValueError
        If a value is missing, non-numeric, or out of bounds.
    """
    validated = {}

    for group in THRESHOLD_META:
        for field in group["fields"]:
            key  = field["key"]
            raw  = data.get(key, "").strip() if isinstance(data.get(key), str) else str(data.get(key, ""))

            if not raw:
                raise ValueError(f"'{field['label']}' ({group['group']}) is required.")

            try:
                val = float(raw)
            except ValueError:
                raise ValueError(
                    f"'{field['label']}' must be a number (got: {raw!r})."
                )

            lo, hi = field["min"], field["max"]
            if not (lo <= val <= hi):
                raise ValueError(
                    f"'{field['label']}' must be between {lo} and {hi} "
                    f"{field['unit']} (got: {val})."
                )

            validated[key] = val

    # Logical consistency checks
    if validated["temp_warning_above"] >= validated["temp_critical_above"]:
        raise ValueError(
            "Temperature 'Warning: Above' must be less than 'Critical: Above'."
        )
    if validated["humidity_warning_above"] >= validated["humidity_critical_above"]:
        raise ValueError(
            "Humidity 'Warning: Above' must be less than 'Critical: Above'."
        )
    if validated["humidity_critical_below"] >= validated["humidity_warning_below"]:
        raise ValueError(
            "Humidity 'Critical: Below' must be less than 'Warning: Below'."
        )
    if validated["co2_warning_above"] >= validated["co2_critical_above"]:
        raise ValueError(
            "CO₂ 'Warning: Above' must be less than 'Critical: Above'."
        )

    thresholds_collection.update_one(
        {"_id": _DOC_KEY},
        {"$set": validated},
        upsert=True
    )

    return validated
