from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.services import analytics_service

client = TestClient(app)


def test_analytics_summary_endpoint():
    response = client.get("/api/v1/analytics/summary")
    assert response.status_code == 200
    data = response.json()
    keys = [
        "total_trips",
        "vehicle",
        "model_type",
        "accuracy",
        "roc_auc",
        "usable_battery_kwh",
        "avg_consumption_kwh_km",
        "high_consumption_rate",
        "low_consumption_rate",
    ]
    for k in keys:
        assert k in data
    # Basic type checks
    assert isinstance(data["total_trips"], int)
    assert isinstance(data["vehicle"], str)
    assert isinstance(data["accuracy"], float)
    assert isinstance(data["usable_battery_kwh"], (int, float))


def test_analytics_charts_endpoint():
    response = client.get("/api/v1/analytics/charts")
    assert response.status_code == 200
    data = response.json()
    assert "range_by_soc" in data
    assert "consumption_by_condition" in data
    assert "model_distribution" in data
    assert "metadata" in data


def test_analytics_consumption_uses_real_kwh_per_km_values():
    response = client.get("/api/v1/analytics/charts")
    assert response.status_code == 200
    data = response.json()

    rows = data["consumption_by_condition"]
    values = [row["value"] for row in rows]

    assert all(row["unit"] == "kWh/km" for row in rows)
    assert all(0.05 <= value <= 0.25 for value in values)
    assert max(values) < 0.3


def test_analytics_fallback_still_works_if_dashboard_csvs_are_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(
        analytics_service,
        "PATHS",
        analytics_service.AnalyticsPaths(
            kpis=tmp_path / "missing_kpis.csv",
            trips=tmp_path / "missing_trips.csv",
            timeseries=tmp_path / "missing_timeseries.csv",
        ),
    )

    charts = analytics_service.get_analytics_charts()
    summary = analytics_service.get_analytics_summary()
    status = analytics_service.get_system_status()

    assert charts["consumption_by_condition"][0]["value"] == analytics_service.HIGH_CONSUMPTION_RATE
    assert charts["consumption_by_condition"][1]["value"] == analytics_service.LOW_CONSUMPTION_RATE
    assert charts["metadata"]["detailed_consumption_available"] is False
    assert "Fallback model rates shown" in charts["metadata"]["consumption_note"]
    assert summary["avg_consumption_kwh_km"] > 0
    assert status["status"] == "degraded"
    assert status["endpoints"]["analytics_summary"] == "fallback"
    assert status["endpoints"]["analytics_charts"] == "fallback"
    assert status["analytics_assets"]["summary_data_available"] is False
    assert status["analytics_assets"]["detailed_consumption_available"] is False


def test_consumption_builder_does_not_use_high_consumption_label_as_kwh():
    trips_df = pd.DataFrame(
        {
            "Season": ["Winter", "Summer"],
            "High_Consumption": [1, 0],
            "Energy_per_km": [0.143, 0.107],
        }
    )

    rows, note = analytics_service._build_consumption_by_condition(trips_df)

    assert note == ""
    assert rows[0]["value"] == 0.143
    assert rows[1]["value"] == 0.107
    assert rows[0]["value"] != 1
    assert rows[1]["value"] != 0


def test_system_status_endpoint():
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    data = response.json()
    assert data["vehicle"]
    assert "warnings" in data
    assert "model_artifacts" in data
    assert "frontend_assets" in data
    assert "analytics_assets" in data
    assert data["model_artifacts"]["model_exists"] is True
    assert data["model_artifacts"]["feature_names_exists"] is True
    assert data["frontend_assets"]["index_exists"] is True
    assert data["endpoints"]["analytics_summary"] in {"available", "fallback"}


def test_config_endpoint():
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    data = response.json()
    assert "powerbi_embed_url" in data
    assert "powerbi_pages" in data
    assert set(data["powerbi_pages"].keys()) == {"executive", "consumption", "battery", "trips", "model"}


def test_empty_powerbi_config_does_not_fail(monkeypatch):
    monkeypatch.setattr(analytics_service, "POWERBI_EMBED_URL", "")
    monkeypatch.setattr(
        analytics_service,
        "POWERBI_PAGES",
        {"executive": "", "consumption": "", "battery": "", "trips": "", "model": ""},
    )

    payload = analytics_service.get_config_payload()

    assert payload["powerbi_embed_url"] == ""
    assert payload["powerbi_pages"]["executive"] == ""
    assert payload["powerbi_pages"]["model"] == ""


def test_configured_powerbi_page_names_appear_in_payload(monkeypatch):
    monkeypatch.setattr(analytics_service, "POWERBI_EMBED_URL", "https://app.powerbi.com/reportEmbed")
    monkeypatch.setattr(
        analytics_service,
        "POWERBI_PAGES",
        {
            "executive": "ReportSectionExecutive",
            "consumption": "ReportSectionConsumption",
            "battery": "ReportSectionBattery",
            "trips": "ReportSectionTrips",
            "model": "ReportSectionModel",
        },
    )

    payload = analytics_service.get_config_payload()

    assert payload["powerbi_embed_url"] == "https://app.powerbi.com/reportEmbed"
    assert payload["powerbi_pages"]["executive"] == "ReportSectionExecutive"
    assert payload["powerbi_pages"]["consumption"] == "ReportSectionConsumption"
    assert payload["powerbi_pages"]["battery"] == "ReportSectionBattery"
    assert payload["powerbi_pages"]["trips"] == "ReportSectionTrips"
    assert payload["powerbi_pages"]["model"] == "ReportSectionModel"


def test_dockerfile_includes_dashboard_assets():
    dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
    contents = dockerfile.read_text(encoding="utf-8")
    assert "COPY dashboard ./dashboard" in contents
