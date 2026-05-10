from fastapi.testclient import TestClient

from app.main import app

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
