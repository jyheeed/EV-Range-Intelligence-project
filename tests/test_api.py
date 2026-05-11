from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] in {"healthy", "degraded"}


def test_predict_endpoint_returns_prediction():
    payload = {
        "distance": 40,
        "duration": 50,
        "soc_start": 70,
        "ambient_temp": -2,
        "cabin_temp": 22,
        "drive_style": "mixed",
        "terrain": "hilly",
    }
    response = client.post("/api/v1/predict", json=payload)
    data = response.json()

    assert response.status_code == 200
    assert data["prediction"] in {"HIGH CONSUMPTION", "LOW CONSUMPTION"}
    assert data["estimated_range_km"] > 0
    assert data["confidence"] > 0


def test_predict_endpoint_rejects_unrealistic_average_speed():
    payload = {
        "distance": 300,
        "duration": 30,
        "soc_start": 80,
        "ambient_temp": 10,
        "cabin_temp": 22,
        "drive_style": "mixed",
        "terrain": "flat",
    }
    response = client.post("/api/v1/predict", json=payload)
    assert response.status_code == 422


def test_model_metrics_endpoint_returns_demo_payload():
    response = client.get("/api/v1/model/metrics")
    assert response.status_code == 200
    data = response.json()

    assert data["current_model"]["mode"] == "binary_consumption_classifier"
    assert "accuracy" in data["current_model"]
    assert "roc_auc" in data["current_model"]
    assert "regression_model" in data
    assert data["recommended_model_for_demo"] in {"classifier", "regression"}


def test_regression_prediction_endpoint_is_honest_about_availability():
    metrics = client.get("/api/v1/model/metrics").json()
    payload = {
        "distance": 36,
        "duration": 43,
        "soc_start": 72,
        "ambient_temp": 10,
        "cabin_temp": 22,
        "drive_style": "mixed",
        "terrain": "hilly",
    }

    response = client.post("/api/v1/predict/regression", json=payload)

    if metrics["regression_model"]["available"]:
        assert response.status_code == 200
        data = response.json()
        assert data["predicted_energy_per_km"] > 0
        assert data["estimated_range_km"] > 0
        assert data["model_type"]
    else:
        assert response.status_code == 400
