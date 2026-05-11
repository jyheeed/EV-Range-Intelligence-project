from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_serves_frontend():
    response = client.get("/")
    assert response.status_code == 200
    assert "EV Range Intelligence" in response.text
    assert "/static/js/app.js" in response.text


def test_static_css_is_accessible():
    response = client.get("/static/css/styles.css")
    assert response.status_code == 200
    assert "app-shell" in response.text


def test_static_js_is_accessible():
    response = client.get("/static/js/app.js")
    assert response.status_code == 200
    assert "bootstrap" in response.text


def test_analytics_summary_endpoint():
    response = client.get("/api/v1/analytics/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["total_trips"] == 69
    assert data["vehicle"]
    assert data["model_type"] == "RandomForestClassifier"
    assert data["high_consumption_rate"] > data["low_consumption_rate"]


def test_analytics_charts_endpoint():
    response = client.get("/api/v1/analytics/charts")
    assert response.status_code == 200
    data = response.json()
    assert len(data["range_by_soc"]) == 5
    assert len(data["consumption_by_condition"]) == 2
    assert len(data["model_distribution"]) == 2


def test_system_status_endpoint():
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    data = response.json()
    assert data["vehicle"]
    assert "warnings" in data
    assert "model_artifacts" in data


def test_config_endpoint():
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    data = response.json()
    assert "powerbi_embed_url" in data
