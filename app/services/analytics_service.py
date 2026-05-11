"""Analytics helpers for the BI dashboard and system status pages."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.config import (
    APP_ENV,
    APP_VERSION,
    DASHBOARD_DIR,
    FEATURE_NAMES_PATH,
    HIGH_CONSUMPTION_RATE,
    LOW_CONSUMPTION_RATE,
    MODEL_PATH,
    POWERBI_EMBED_URL,
    POWERBI_PAGES,
    STATIC_DIR,
    USABLE_BATTERY_KWH,
    VEHICLE_NAME,
)


@dataclass(frozen=True)
class AnalyticsPaths:
    kpis: Path = DASHBOARD_DIR / "powerbi_kpis.csv"
    trips: Path = DASHBOARD_DIR / "powerbi_trips.csv"
    timeseries: Path = DASHBOARD_DIR / "powerbi_timeseries.csv"


PATHS = AnalyticsPaths()
FALLBACK_CONSUMPTION_NOTE = "Fallback model rates shown because detailed BI consumption data is unavailable."
CONSUMPTION_COLUMNS = ("Energy_per_km", "Consumption_kWh_km")
SEASON_LABELS = {
    "winter": "Cold weather",
    "cold": "Cold weather",
    "summer": "Normal weather",
    "warm": "Normal weather",
    "normal": "Normal weather",
}


def _safe_read_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception:
        return None


def _fallback_summary() -> dict[str, Any]:
    return {
        "total_trips": 69,
        "vehicle": VEHICLE_NAME,
        "model_type": "RandomForestClassifier",
        "accuracy": 0.87,
        "roc_auc": 0.924,
        "usable_battery_kwh": USABLE_BATTERY_KWH,
        "avg_consumption_kwh_km": round((LOW_CONSUMPTION_RATE + HIGH_CONSUMPTION_RATE) / 2, 3),
        "high_consumption_rate": HIGH_CONSUMPTION_RATE,
        "low_consumption_rate": LOW_CONSUMPTION_RATE,
        "summer_trips": 32,
        "winter_trips": 37,
        "total_distance_km": 1335.9,
        "avg_range_summer_km": 175.7,
        "avg_range_winter_km": 131.5,
        "winter_vs_summer_pct": 33.6,
    }


def _build_fallback_consumption_by_condition() -> tuple[list[dict[str, Any]], str]:
    return (
        [
            {"label": "Cold weather", "value": HIGH_CONSUMPTION_RATE, "unit": "kWh/km"},
            {"label": "Normal weather", "value": LOW_CONSUMPTION_RATE, "unit": "kWh/km"},
        ],
        FALLBACK_CONSUMPTION_NOTE,
    )


def _normalize_season_label(value: Any) -> str:
    season = str(value).strip().lower()
    return SEASON_LABELS.get(season, str(value).strip() or "Unknown")


def _get_consumption_column(trips_df: pd.DataFrame | None) -> str | None:
    if trips_df is None or trips_df.empty:
        return None

    for column in CONSUMPTION_COLUMNS:
        if column in trips_df.columns:
            return column
    return None


def _has_detailed_dashboard_chart_data() -> bool:
    trips_df = _safe_read_csv(PATHS.trips)
    return trips_df is not None and _get_consumption_column(trips_df) is not None and "Season" in trips_df.columns


def _has_dashboard_summary_data() -> bool:
    df = _safe_read_csv(PATHS.kpis)
    return df is not None and not df.empty


def get_analytics_summary() -> dict[str, Any]:
    df = _safe_read_csv(PATHS.kpis)
    if df is None or df.empty:
        return _fallback_summary()

    row = df.iloc[0].to_dict()
    return {
        "total_trips": int(row.get("Total Trips", 69)),
        "vehicle": VEHICLE_NAME,
        "model_type": "RandomForestClassifier",
        "accuracy": round(float(row.get("Model Accuracy pct", 87)) / 100.0, 3),
        "roc_auc": round(float(row.get("Model ROC AUC", 0.924)), 3),
        "usable_battery_kwh": float(row.get("Usable Battery kWh", USABLE_BATTERY_KWH)),
        "avg_consumption_kwh_km": round(
            (float(row.get("Avg Consumption Summer kWh/km", LOW_CONSUMPTION_RATE))
             + float(row.get("Avg Consumption Winter kWh/km", HIGH_CONSUMPTION_RATE))) / 2,
            3,
        ),
        "high_consumption_rate": HIGH_CONSUMPTION_RATE,
        "low_consumption_rate": LOW_CONSUMPTION_RATE,
        "summer_trips": int(row.get("Summer Trips", 32)),
        "winter_trips": int(row.get("Winter Trips", 37)),
        "total_distance_km": float(row.get("Total Distance km", 1335.9)),
        "avg_range_summer_km": float(row.get("Avg Range Summer km", 175.7)),
        "avg_range_winter_km": float(row.get("Avg Range Winter km", 131.5)),
        "winter_vs_summer_pct": float(row.get("Winter vs Summer Increase pct", 33.6)),
    }


def _build_range_by_soc() -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    for soc in [20, 40, 60, 80, 100]:
        energy_available = USABLE_BATTERY_KWH * (soc / 100.0)
        rows.append(
            {
                "soc": soc,
                "low": round(energy_available / LOW_CONSUMPTION_RATE, 1),
                "high": round(energy_available / HIGH_CONSUMPTION_RATE, 1),
            }
        )
    return rows


def _build_consumption_by_condition(trips_df: pd.DataFrame | None) -> tuple[list[dict[str, Any]], str]:
    consumption_column = _get_consumption_column(trips_df)
    if trips_df is None or trips_df.empty or "Season" not in trips_df.columns or consumption_column is None:
        return _build_fallback_consumption_by_condition()

    grouped = (
        trips_df[["Season", consumption_column]]
        .dropna(subset=[consumption_column])
        .groupby("Season", dropna=True)[consumption_column]
        .mean()
    )
    if grouped.empty:
        return _build_fallback_consumption_by_condition()

    normalized_rows = {
        _normalize_season_label(season): round(float(value), 3)
        for season, value in grouped.items()
    }
    rows = [
        {"label": "Cold weather", "value": normalized_rows.get("Cold weather", HIGH_CONSUMPTION_RATE), "unit": "kWh/km"},
        {"label": "Normal weather", "value": normalized_rows.get("Normal weather", LOW_CONSUMPTION_RATE), "unit": "kWh/km"},
    ]
    return rows, ""


def _build_model_distribution(trips_df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if trips_df is None or trips_df.empty or "High_Consumption" not in trips_df.columns:
        return [
            {"label": "Low Consumption", "value": 50, "unit": "%"},
            {"label": "High Consumption", "value": 50, "unit": "%"},
        ]

    high_pct = float(trips_df["High_Consumption"].mean())
    high_count = round(high_pct * 100)
    low_count = 100 - high_count
    return [
        {"label": "Low Consumption", "value": low_count, "unit": "%"},
        {"label": "High Consumption", "value": high_count, "unit": "%"},
    ]


def _build_consumption_by_weather(trips_df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if trips_df is None or trips_df.empty:
        return []
    consumption_col = _get_consumption_column(trips_df)
    if consumption_col is None or "Weather" not in trips_df.columns:
        return []

    def _group_weather(w: Any) -> str:
        w_str = str(w).strip().lower()
        if "rain" in w_str:
            return "Rainy"
        if "dark" in w_str or "sunrise" in w_str or "sunset" in w_str:
            return "Low light"
        if "cloud" in w_str:
            return "Cloudy"
        if "sunny" in w_str:
            return "Sunny"
        return str(w).strip().capitalize()

    df = trips_df[["Weather", consumption_col]].dropna()
    df = df[df[consumption_col] > 0].copy()
    df["_wg"] = df["Weather"].apply(_group_weather)
    grouped = df.groupby("_wg")[consumption_col].mean().sort_values(ascending=False)
    return [{"label": str(k), "value": round(float(v), 3), "unit": "kWh/km"} for k, v in grouped.items()]


def _build_trip_distance_buckets(trips_df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if trips_df is None or trips_df.empty or "Distance" not in trips_df.columns:
        return []
    dist = trips_df["Distance"].dropna()
    buckets = [
        ("< 10 km", int((dist < 10).sum())),
        ("10–20 km", int(((dist >= 10) & (dist < 20)).sum())),
        ("20–35 km", int(((dist >= 20) & (dist < 35)).sum())),
        ("> 35 km", int((dist >= 35).sum())),
    ]
    return [{"label": label, "value": count, "unit": "trips"} for label, count in buckets if count > 0]


def _build_season_split(trips_df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if trips_df is None or trips_df.empty or "Season" not in trips_df.columns:
        return [
            {"label": "Winter", "value": 37, "unit": "trips"},
            {"label": "Summer", "value": 32, "unit": "trips"},
        ]
    grouped = trips_df["Season"].value_counts()
    return [{"label": str(k), "value": int(v), "unit": "trips"} for k, v in grouped.items()]


def get_analytics_charts() -> dict[str, Any]:
    trips_df = _safe_read_csv(PATHS.trips)
    consumption_by_condition, consumption_note = _build_consumption_by_condition(trips_df)
    return {
        "consumption_by_condition": consumption_by_condition,
        "range_by_soc": _build_range_by_soc(),
        "model_distribution": _build_model_distribution(trips_df),
        "consumption_by_weather": _build_consumption_by_weather(trips_df),
        "trip_distance_buckets": _build_trip_distance_buckets(trips_df),
        "season_split": _build_season_split(trips_df),
        "metadata": {
            "consumption_note": consumption_note,
            "detailed_consumption_available": not bool(consumption_note),
        },
    }


def get_system_warnings() -> list[str]:
    warnings: list[str] = []
    if not POWERBI_EMBED_URL:
        warnings.append("Power BI embed URL is not configured. Native analytics are shown instead.")
    if not _has_dashboard_summary_data():
        warnings.append("Fallback KPI summary is shown because dashboard summary CSV data is unavailable.")
    if not _has_detailed_dashboard_chart_data():
        warnings.append(FALLBACK_CONSUMPTION_NOTE)
    warnings.append("CORS is configured with a wildcard origin for local development.")
    warnings.append("The current model is a classifier, not a continuous regression model.")
    return warnings


def _build_system_checks() -> dict[str, Any]:
    model_ok = MODEL_PATH.exists()
    features_ok = FEATURE_NAMES_PATH.exists()
    static_ok = (STATIC_DIR / "index.html").exists()
    dashboard_kpis_ok = PATHS.kpis.exists()
    dashboard_trips_ok = PATHS.trips.exists()
    dashboard_timeseries_ok = PATHS.timeseries.exists()
    summary_dashboard_ok = _has_dashboard_summary_data()
    detailed_dashboard_ok = _has_detailed_dashboard_chart_data()

    return {
        "model_ok": model_ok,
        "features_ok": features_ok,
        "static_ok": static_ok,
        "dashboard_kpis_ok": dashboard_kpis_ok,
        "dashboard_trips_ok": dashboard_trips_ok,
        "dashboard_timeseries_ok": dashboard_timeseries_ok,
        "summary_dashboard_ok": summary_dashboard_ok,
        "detailed_dashboard_ok": detailed_dashboard_ok,
    }


def get_system_status() -> dict[str, Any]:
    checks = _build_system_checks()
    core_ok = checks["model_ok"] and checks["features_ok"] and checks["static_ok"]
    analytics_summary_status = "available" if checks["summary_dashboard_ok"] else "fallback"
    analytics_charts_status = "available" if checks["detailed_dashboard_ok"] else "fallback"
    if not core_ok:
        status = "unhealthy"
    elif "fallback" in {analytics_summary_status, analytics_charts_status}:
        status = "degraded"
    else:
        status = "healthy"

    return {
        "status": status,
        "app_version": APP_VERSION,
        "vehicle": VEHICLE_NAME,
        "environment": APP_ENV,
        "health": {"status": status},
        "endpoints": {
            "predict": "available" if checks["model_ok"] and checks["features_ok"] else "unavailable",
            "chat": "available" if checks["model_ok"] and checks["features_ok"] else "unavailable",
            "analytics_summary": analytics_summary_status,
            "analytics_charts": analytics_charts_status,
            "config": "available",
        },
        "model_artifacts": {
            "model_path": str(MODEL_PATH),
            "feature_names_path": str(FEATURE_NAMES_PATH),
            "model_exists": checks["model_ok"],
            "feature_names_exists": checks["features_ok"],
        },
        "frontend_assets": {
            "static_dir": str(STATIC_DIR),
            "index_path": str(STATIC_DIR / "index.html"),
            "index_exists": checks["static_ok"],
        },
        "analytics_assets": {
            "dashboard_dir": str(DASHBOARD_DIR),
            "kpis_path": str(PATHS.kpis),
            "trips_path": str(PATHS.trips),
            "timeseries_path": str(PATHS.timeseries),
            "kpis_exists": checks["dashboard_kpis_ok"],
            "trips_exists": checks["dashboard_trips_ok"],
            "timeseries_exists": checks["dashboard_timeseries_ok"],
            "summary_data_available": checks["summary_dashboard_ok"],
            "detailed_consumption_available": checks["detailed_dashboard_ok"],
        },
        "warnings": get_system_warnings(),
        "powerbi_embed_url": POWERBI_EMBED_URL,
    }


def get_feature_importance() -> list[dict[str, Any]]:
    try:
        model = joblib.load(MODEL_PATH)
        feature_names = joblib.load(FEATURE_NAMES_PATH)
        importances = model.feature_importances_
        pairs = sorted(zip(feature_names, importances), key=lambda x: x[1], reverse=True)
        return [{"feature": str(name), "importance": round(float(imp), 4)} for name, imp in pairs[:15]]
    except Exception:
        return []


def get_config_payload() -> dict[str, Any]:
    return {
        "powerbi_embed_url": POWERBI_EMBED_URL,
        "powerbi_pages": {
            "executive": POWERBI_PAGES.get("executive", ""),
            "consumption": POWERBI_PAGES.get("consumption", ""),
            "battery": POWERBI_PAGES.get("battery", ""),
            "trips": POWERBI_PAGES.get("trips", ""),
            "model": POWERBI_PAGES.get("model", ""),
        },
    }
