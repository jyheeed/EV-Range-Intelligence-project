from __future__ import annotations

from functools import lru_cache
import json

import joblib

from app.config import (
    FEATURE_NAMES_PATH,
    HIGH_CONSUMPTION_RATE,
    LOW_CONSUMPTION_RATE,
    MODEL_EVALUATION_SUMMARY_PATH,
    MODEL_PATH,
    REGRESSION_FEATURE_NAMES_PATH,
    REGRESSION_METRICS_PATH,
    REGRESSION_MODEL_PATH,
    USABLE_BATTERY_KWH,
    VEHICLE_NAME,
)
from app.schemas import ModelMetricsResponse, PredictionResponse, RegressionPredictionResponse
from app.services.analytics_service import get_analytics_summary
from app.services.feature_builder import ScenarioContext, payload_to_model_dataframe


@lru_cache(maxsize=1)
def load_artifacts() -> tuple[object, list[str]]:
    model = joblib.load(MODEL_PATH)
    feature_names = joblib.load(FEATURE_NAMES_PATH)
    return model, feature_names


@lru_cache(maxsize=1)
def load_regression_artifacts() -> tuple[object, list[str]] | None:
    if not REGRESSION_MODEL_PATH.exists() or not REGRESSION_FEATURE_NAMES_PATH.exists():
        return None
    model = joblib.load(REGRESSION_MODEL_PATH)
    feature_names = joblib.load(REGRESSION_FEATURE_NAMES_PATH)
    return model, feature_names


@lru_cache(maxsize=1)
def load_regression_metrics() -> dict | None:
    if REGRESSION_METRICS_PATH.exists():
        with REGRESSION_METRICS_PATH.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    if MODEL_EVALUATION_SUMMARY_PATH.exists():
        with MODEL_EVALUATION_SUMMARY_PATH.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    return None


def estimate_range_km(soc_start: float, predicted_label: int) -> tuple[float, float, float]:
    energy_available = (soc_start / 100.0) * USABLE_BATTERY_KWH
    consumption_rate = HIGH_CONSUMPTION_RATE if predicted_label == 1 else LOW_CONSUMPTION_RATE
    estimated_range = energy_available / consumption_rate
    return estimated_range, consumption_rate, energy_available


def build_notes(context: ScenarioContext, prediction_label: int, estimated_range: float) -> list[str]:
    notes: list[str] = []
    if context.climate_power_kw >= 3:
        notes.append("Climate load is significant. Pre-heating or pre-cooling while plugged in would help.")
    elif context.climate_power_kw <= 0.3:
        notes.append("Climate impact is low in this scenario.")

    if context.terrain == "mountain":
        notes.append("Mountain terrain increases energy demand because of elevation gain.")
    if context.drive_style == "highway":
        notes.append("Highway driving usually reduces efficiency because of sustained speed.")
    if prediction_label == 1:
        notes.append("The model expects a higher-than-median consumption profile for this trip.")
    else:
        notes.append("The model expects a relatively efficient trip profile for this trip.")
    notes.append(f"Estimated range is based on the {VEHICLE_NAME} usable battery of {USABLE_BATTERY_KWH} kWh.")
    return notes


def predict_from_payload(payload: dict[str, float], drive_style: str, terrain: str, climate_load_kw: float) -> PredictionResponse:
    model, feature_names = load_artifacts()
    df = payload_to_model_dataframe(payload, feature_names)
    prediction = int(model.predict(df.values)[0])
    probability = model.predict_proba(df.values)[0]
    estimated_range, consumption, energy_available = estimate_range_km(payload["soc_start"], prediction)
    high_probability = round(float(probability[1]), 4)
    low_probability = round(float(probability[0]), 4)
    confidence = round(max(high_probability, low_probability), 4)

    context = ScenarioContext(
        drive_style=drive_style,
        terrain=terrain,
        climate_power_kw=climate_load_kw,
        temperature_gap=payload["temp_diff_mean"],
        energy_used_kwh=(payload["soc_drop"] / 100) * USABLE_BATTERY_KWH,
        soc_end=payload["soc_end"],
        raw_payload=payload,
    )
    notes = build_notes(context, prediction, estimated_range)

    scenario_summary = (
        f"{payload['distance']:.0f} km trip, {payload['ambient_temp']:.0f} deg C ambient, "
        f"{payload['soc_start']:.0f}% starting SoC, {drive_style} driving on {terrain} terrain"
    )
    return PredictionResponse(
        prediction="HIGH CONSUMPTION" if prediction == 1 else "LOW CONSUMPTION",
        confidence=confidence,
        high_probability=high_probability,
        low_probability=low_probability,
        estimated_range_km=round(float(estimated_range), 1),
        estimated_consumption_kwh_km=round(float(consumption), 3),
        energy_available_kwh=round(float(energy_available), 1),
        scenario_summary=scenario_summary,
        driving_style=drive_style,
        terrain=terrain,
        climate_load_kw=round(float(climate_load_kw), 2),
        notes=notes,
    )


def get_model_metrics() -> ModelMetricsResponse:
    summary = get_analytics_summary()
    regression_metrics = load_regression_metrics() or {}
    regression_available = bool(
        regression_metrics.get("available")
        and REGRESSION_MODEL_PATH.exists()
        and REGRESSION_FEATURE_NAMES_PATH.exists()
    )

    recommended_model = "classifier"
    if regression_available and regression_metrics.get("r2") is not None and float(regression_metrics["r2"]) >= 0:
        recommended_model = "regression"

    return ModelMetricsResponse(
        current_model={
            "mode": "binary_consumption_classifier",
            "accuracy": float(summary["accuracy"]),
            "roc_auc": float(summary["roc_auc"]),
            "limitation": "Classifier-based range estimate using fixed consumption rates.",
        },
        regression_model={
            "available": regression_available,
            "model_type": regression_metrics.get("model_type"),
            "mae": regression_metrics.get("mae"),
            "rmse": regression_metrics.get("rmse"),
            "r2": regression_metrics.get("r2"),
            "target": regression_metrics.get("target"),
            "notes": regression_metrics.get("notes"),
        },
        recommended_model_for_demo=recommended_model,
    )


def predict_regression_from_payload(payload: dict[str, float]) -> RegressionPredictionResponse:
    regression_artifacts = load_regression_artifacts()
    regression_metrics = load_regression_metrics()
    if regression_artifacts is None or not regression_metrics:
        raise ValueError("Regression model artifacts are not available.")

    model, feature_names = regression_artifacts
    df = payload_to_model_dataframe(payload, feature_names)
    predicted_energy_per_km = float(model.predict(df)[0])
    safe_consumption = max(predicted_energy_per_km, 0.05)
    available_energy_kwh = (payload["soc_start"] / 100.0) * USABLE_BATTERY_KWH
    estimated_range = available_energy_kwh / safe_consumption

    warning = None
    out_of_range_features: list[str] = []
    feature_ranges = regression_metrics.get("feature_ranges", {})
    for feature_name in feature_names:
        bounds = feature_ranges.get(feature_name)
        if not bounds:
            continue
        value = float(df.iloc[0][feature_name])
        if value < float(bounds["min"]) or value > float(bounds["max"]):
            out_of_range_features.append(feature_name)

    if out_of_range_features:
        warning = (
            "Extrapolation risk: scenario values exceed the packaged training range for "
            + ", ".join(out_of_range_features[:5])
            + ("." if len(out_of_range_features) <= 5 else ", and more.")
        )

    return RegressionPredictionResponse(
        predicted_energy_per_km=round(predicted_energy_per_km, 4),
        estimated_range_km=round(float(estimated_range), 1),
        model_type=str(regression_metrics.get("model_type", "RegressionPrototype")),
        confidence_note="Academic prototype trained on the packaged trip dataset. Use as a demo estimate, not a production route guarantee.",
        warning=warning,
    )
