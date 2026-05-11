"""Tests for the chatbot API endpoint."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import ChatRequest

client = TestClient(app)


class TestHealthEndpoint:
    """Verify health endpoint still works."""
    
    def test_health_endpoint(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in {"healthy", "degraded"}
        assert "version" in data
        assert "vehicle" in data


class TestPredictEndpoint:
    """Verify existing /api/v1/predict endpoint still works."""
    
    def test_predict_basic(self):
        payload = {
            "distance": 45.0,
            "duration": 40.0,
            "soc_start": 60.0,
            "ambient_temp": -5.0,
            "cabin_temp": 22.0,
            "drive_style": "highway",
            "terrain": "hilly",
        }
        response = client.post("/api/v1/predict", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "prediction" in data
        assert "estimated_range_km" in data
        assert "confidence" in data


class TestChatEndpointBasic:
    """Test basic chat endpoint functionality."""
    
    def test_chat_complete_english_input(self):
        """Test chat with complete trip information in English."""
        chat_request = {
            "message": "I need to drive 45 km at -5C with 60% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "prediction_ready"
        assert data["reply"] is not None
        assert len(data["extracted_params"]) > 0
        assert data["prediction"] is not None
        assert data["missing_fields"] == []
        assert data["clarifying_question"] is None
        
        # Verify extracted parameters
        assert data["extracted_params"]["distance"] == 45.0
        assert data["extracted_params"]["soc_start"] == 60.0
        assert data["extracted_params"]["ambient_temp"] == -5.0
        assert data["extracted_params"]["drive_style"] == "highway"


class TestChatEndpointFrench:
    """Test chat with French input."""
    
    def test_chat_complete_french_input(self):
        """Test chat with complete trip information in French."""
        chat_request = {
            "message": "Je dois faire 30 km, il fait moins 3 degrés, j'ai 55% de batterie, autoroute"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "prediction_ready"
        assert data["reply"] is not None
        assert data["prediction"] is not None
        
        # Verify extracted parameters
        assert data["extracted_params"]["distance"] == 30.0
        assert data["extracted_params"]["soc_start"] == 55.0
        assert data["extracted_params"]["ambient_temp"] == -3.0
        assert data["extracted_params"]["drive_style"] == "autoroute" or data["extracted_params"]["drive_style"] == "highway"


class TestChatEndpointClarification:
    """Test chat clarification questions."""
    
    def test_chat_missing_soc(self):
        """Test that missing SoC triggers clarification."""
        chat_request = {
            "message": "I need to drive 40 km tomorrow at -5C"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "needs_clarification"
        assert "soc_start" in data["missing_fields"]
        assert data["clarifying_question"] is not None
        assert data["prediction"] is None
    
    def test_chat_missing_temperature(self):
        """Test that missing temperature triggers clarification."""
        chat_request = {
            "message": "I need to drive 40 km with 60% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "needs_clarification"
        assert "ambient_temp" in data["missing_fields"]
        assert data["clarifying_question"] is not None
    
    def test_chat_missing_distance(self):
        """Test that missing distance triggers clarification."""
        chat_request = {
            "message": "I have 70% battery and it's 5 degrees outside"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "needs_clarification"
        assert "distance" in data["missing_fields"]


class TestChatEndpointVariations:
    """Test different input variations."""
    
    def test_chat_with_kilometers(self):
        """Test distance extraction with 'kilometers'."""
        chat_request = {
            "message": "45 kilometers at 0C with 65% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["distance"] == 45.0
    
    def test_chat_with_percentage_sign(self):
        """Test SoC extraction with % sign."""
        chat_request = {
            "message": "drive 50 km with 75% battery at 10C on mixed roads"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["soc_start"] == 75.0
    
    def test_chat_with_celsius(self):
        """Test temperature extraction with °C."""
        chat_request = {
            "message": "45 km trip at 15°C with 60% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["ambient_temp"] == 15.0
    
    def test_chat_negative_temperature(self):
        """Test negative temperature extraction."""
        chat_request = {
            "message": "50 km at -15C with 80% battery on city roads"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["ambient_temp"] == -15.0

    def test_stop_and_go_does_not_flip_temperature(self):
        """Hyphenated phrases like stop-and-go must not make temperature negative."""
        chat_request = {
            "message": "stop-and-go at 10C with 60% battery for 20 km"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "prediction_ready"
        assert data["extracted_params"]["ambient_temp"] == 10.0


class TestChatEndpointDefaults:
    """Test default values for optional fields."""
    
    def test_chat_applies_duration_estimate(self):
        """Test that duration is estimated when not provided."""
        chat_request = {
            "message": "45 km highway trip at 5C with 60% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "prediction_ready"
        # Duration should be estimated (45 km / 85 km/h * 60 min ≈ 32 minutes for highway)
        assert "duration" in data["extracted_params"]
        assert data["extracted_params"]["duration"] > 0
    
    def test_chat_applies_terrain_default(self):
        """Test that terrain defaults to hilly."""
        chat_request = {
            "message": "40 km trip at 10C with 70% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "prediction_ready"
        assert data["extracted_params"]["terrain"] == "hilly"
    
    def test_chat_applies_cabin_temp_default(self):
        """Test that cabin temp defaults to 22C."""
        chat_request = {
            "message": "35 km at 5C with 65% battery mixed driving"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "prediction_ready"
        assert data["extracted_params"]["cabin_temp"] == 22

    def test_assumptions_only_when_defaults_applied(self):
        """No assumption text should appear when all values are explicitly provided."""
        chat_request = {
            "message": "45 km at 5C with 60% battery",
            "context": {
                "duration": 40,
                "cabin_temp": 22,
                "drive_style": "highway",
                "terrain": "flat",
            },
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "prediction_ready"
        assert "I assumed" not in data["reply"]

    def test_assumptions_mention_only_applied_defaults(self):
        """When defaults are used, the reply should mention only those assumptions."""
        chat_request = {
            "message": "45 km at 5C with 60% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "prediction_ready"
        assert "terrain default hilly" in data["reply"]
        assert "cabin_temp default 22°C" in data["reply"]
        assert "estimated duration" in data["reply"]


class TestChatEndpointDriveStyles:
    """Test drive style detection."""
    
    def test_city_driving(self):
        """Test city drive style detection."""
        chat_request = {
            "message": "25 km city driving at 8C with 75% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["drive_style"] == "city"
    
    def test_highway_driving(self):
        """Test highway drive style detection."""
        chat_request = {
            "message": "120 km on autoroute at 10C with 80% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["drive_style"] == "highway"
    
    def test_mixed_driving(self):
        """Test mixed drive style detection."""
        chat_request = {
            "message": "60 km mixed roads at 5C with 70% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["drive_style"] == "mixed"


class TestChatEndpointTerrain:
    """Test terrain detection."""
    
    def test_flat_terrain(self):
        """Test flat terrain detection."""
        chat_request = {
            "message": "40 km on flat roads at 10C with 70% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["terrain"] == "flat"
    
    def test_hilly_terrain(self):
        """Test hilly terrain detection."""
        chat_request = {
            "message": "50 km on vallonné roads at 8C with 65% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["terrain"] == "hilly"
    
    def test_mountain_terrain(self):
        """Test mountain terrain detection."""
        chat_request = {
            "message": "30 km in mountain roads at 0C with 80% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        assert data["extracted_params"]["terrain"] == "mountain"


class TestChatEndpointContext:
    """Test passing conversation context."""
    
    def test_chat_with_previous_context(self):
        """Test that previous context is merged with new extraction."""
        chat_request = {
            "message": "60% battery and 10 degrees",
            "conversation_id": "session-123",
            "context": {
                "distance": 45,
                "drive_style": "highway",
            }
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        # Should be ready because previous context provided distance
        assert data["status"] == "prediction_ready"
        assert data["extracted_params"]["soc_start"] == 60.0
        assert data["extracted_params"]["ambient_temp"] == 10.0
        assert data["extracted_params"]["distance"] == 45
        assert data["extracted_params"]["drive_style"] == "highway"


class TestChatEndpointErrorHandling:
    """Test error handling."""
    
    def test_chat_invalid_distance(self):
        """Test handling of invalid distance values."""
        chat_request = {
            "message": "I need to drive 600 km at 5C with 60% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        # Should fail validation (distance > 500 km max)
        assert data["status"] != "prediction_ready"
    
    def test_chat_unrealistic_speed_error(self):
        """Test handling of unrealistic speed scenarios."""
        chat_request = {
            "message": "250 km in 60 minutes at 5C with 70% battery"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        # Should error out due to unrealistic speed (250 km/h average)
        assert data["status"] == "error"


class TestChatResponseQuality:
    """Test quality of generated responses."""
    
    def test_chat_reply_includes_key_info(self):
        """Test that reply includes key trip information."""
        chat_request = {
            "message": "45 km at 5C with 60% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        reply = data["reply"]
        assert "45" in reply or "45.0" in reply  # distance
        assert "5" in reply or "5.0" in reply  # temperature
        assert "60" in reply or "60.0" in reply  # battery
        assert "km" in reply.lower()  # units
    
    def test_chat_reply_mentions_assumptions(self):
        """Test that reply mentions assumptions for default values."""
        chat_request = {
            "message": "50 km at 10C with 75% battery on highway"
        }
        response = client.post("/api/v1/chat", json=chat_request)
        assert response.status_code == 200
        data = response.json()
        
        reply = data["reply"]
        # Should mention assumptions about terrain/cabin temp since not specified
        assert "assume" in reply.lower() or "assumed" in reply.lower()
