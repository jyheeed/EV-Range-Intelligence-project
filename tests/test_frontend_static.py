from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_serves_frontend_html():
    response = client.get("/")
    assert response.status_code == 200
    assert '/static/js/app.js' in response.text
    assert 'id="view-overview"' in response.text


def test_static_stylesheet_is_served():
    response = client.get("/static/css/styles.css")
    assert response.status_code == 200
    assert "app-shell" in response.text


def test_static_app_bundle_is_served():
    response = client.get("/static/js/app.js")
    assert response.status_code == 200
    assert "bootstrap" in response.text


def test_static_dashboard_bundle_is_served():
    response = client.get("/static/js/dashboard.js")
    assert response.status_code == 200
    assert "BI_TABS" in response.text


def test_static_predictor_bundle_is_served():
    response = client.get("/static/js/predictor.js")
    assert response.status_code == 200
    assert "DEMO_SCENARIOS" in response.text


def test_predict_route_still_works():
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
    assert response.status_code == 200
    assert response.json()["estimated_range_km"] > 0


def test_chat_route_still_works():
    response = client.post(
        "/api/v1/chat",
        json={"message": "I need to drive 45 km at -5C with 60% battery on highway"},
    )
    assert response.status_code == 200
    assert response.json()["status"] in {"prediction_ready", "needs_clarification"}
