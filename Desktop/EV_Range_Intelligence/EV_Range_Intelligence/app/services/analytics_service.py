"""Analytics helpers for the BI dashboard and system status pages."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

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
    USABLE_BATTERY_KWH,
    VEHICLE_NAME,
)


@dataclass(frozen=True)
class AnalyticsPaths:
    kpis: Path = DASHBOARD_DIR / "powerbi_kpis.csv"
    trips: Path = DASHBOARD_DIR / "powerbi_trips.csv"
    timeseries: Path = DASHBOARD_DIR / "powerbi_timeseries.csv"


PATHS = AnalyticsPaths()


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
    }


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


def _build_consumption_by_condition(trips_df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if trips_df is None or trips_df.empty or "Season" not in trips_df.columns or "High_Consumption" not in trips_df.columns:
        return [
            {"label": "Cold weather", "value": HIGH_CONSUMPTION_RATE},
            {"label": "Normal weather", "value": LOW_CONSUMPTION_RATE},
        ]

    season_group = trips_df.groupby("Season", dropna=True)["High_Consumption"].mean().to_dict()
    winter = float(season_group.get("Winter", HIGH_CONSUMPTION_RATE))
    summer = float(season_group.get("Summer", LOW_CONSUMPTION_RATE))
    return [
        {"label": "Cold weather", "value": round(winter, 3)},
        {"label": "Normal weather", "value": round(summer, 3)},
    ]


def _build_model_distribution(trips_df: pd.DataFrame | None) -> list[dict[str, Any]]:
    if trips_df is None or trips_df.empty or "High_Consumption" not in trips_df.columns:
        return [
            {"label": "Low Consumption", "value": 50},
            {"label": "High Consumption", "value": 50},
        ]

    high_pct = float(trips_df["High_Consumption"].mean())
    high_count = round(high_pct * 100)
    low_count = 100 - high_count
    return [
        {"label": "Low Consumption", "value": low_count},
        {"label": "High Consumption", "value": high_count},
    ]


def get_analytics_charts() -> dict[str, Any]:
    trips_df = _safe_read_csv(PATHS.trips)
    return {
        "consumption_by_condition": _build_consumption_by_condition(trips_df),
        "range_by_soc": _build_range_by_soc(),
        "model_distribution": _build_model_distribution(trips_df),
    }


def get_system_warnings() -> list[str]:
    warnings: list[str] = []
    if not POWERBI_EMBED_URL:
        warnings.append("Power BI embed URL is not configured. Native analytics are shown instead.")
    warnings.append("CORS is configured with a wildcard origin for local development.")
    warnings.append("The current model is a classifier, not a continuous regression model.")
    return warnings


def get_system_status() -> dict[str, Any]:
    model_ok = MODEL_PATH.exists()
    features_ok = FEATURE_NAMES_PATH.exists()
    return {
        "status": "healthy" if model_ok and features_ok else "degraded",
        "app_version": APP_VERSION,
        "vehicle": VEHICLE_NAME,
        "environment": APP_ENV,
        "health": {"status": "healthy"},
        "endpoints": {
            "predict": "available",
            "chat": "available",
            "analytics_summary": "available",
            "analytics_charts": "available",
            "config": "available",
        },
        "model_artifacts": {
            "model_path": str(MODEL_PATH),
            "feature_names_path": str(FEATURE_NAMES_PATH),
            "model_exists": model_ok,
            "feature_names_exists": features_ok,
        },
        "warnings": get_system_warnings(),
        "powerbi_embed_url": POWERBI_EMBED_URL,
    }


def get_config_payload() -> dict[str, Any]:
    return {"powerbi_embed_url": POWERBI_EMBED_URL}
