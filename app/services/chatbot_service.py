"""Intelligent chatbot service for natural language trip parsing and prediction."""

from __future__ import annotations

import re
from typing import Any

from app.config import HIGH_CONSUMPTION_RATE, LOW_CONSUMPTION_RATE
from app.schemas import ChatRequest, ChatResponse, ScenarioInput
from app.services.feature_builder import build_features_from_scenario
from app.services.predictor import predict_from_payload


# Regex patterns for English and French keywords
PATTERNS = {
    "distance": [
        r"(\d+[\.,]?\d*)\s*(?:km|kilometer|kilometre|kilometers|kilometres|kilom[eè]tre)",
        r"(?:distance|trajet|trip|drive|route)\s*(?:de|of|:)?\s*(\d+[\.,]?\d*)",
        r"(?:drive|going to|need to)\s+(\d+[\.,]?\d*)\s*km",
        r"(?:faire|make)\s+(\d+[\.,]?\d*)\s*km",
    ],
    "ambient_temp": [
        r"(-?\d+[\.,]?\d*)\s*(?:°c|c|celsius|°|degré|degree)",
        r"(?:temp|temperature|weather|m[eé]t[eé]o|ambient|il fait|it is)\s*(?:de|:)?\s*(-?\d+[\.,]?\d*)",
        r"(?:minus|moins)\s*(\d+[\.,]?\d*)",
    ],
    "soc_start": [
        r"(\d+[\.,]?\d*)\s*(?:%|percent|per cent|pour\s*cent|pourcent)",
        r"(?:battery|batterie|charge|soc|fuel)\s*(?:de|of|at|a|:)?\s*(\d+[\.,]?\d*)",
        r"(?:j[''']ai|have|have got)\s+(\d+[\.,]?\d*)(?:%|\s*percent)?",
    ],
    "duration": [
        r"(\d+[\.,]?\d*)\s*(?:min|mins|minute|minutes|mn)",
        r"(?:duration|dur[eé]e|takes?|duree)\s*(?:de|of|:)?\s*(\d+[\.,]?\d*)",
    ],
}

# Drive style keywords (English, French)
CITY_KEYWORDS = ["city", "ville", "urbain", "urban", "stop and go", "stop-and-go", "trajet urbain", "agglomération"]
HIGHWAY_KEYWORDS = ["highway", "autoroute", "motorway", "fast", "rapide", "express", "route rapide"]
MIXED_KEYWORDS = ["mixed", "mixte", "normal", "route"]

# Terrain keywords (English, French)
FLAT_KEYWORDS = ["flat", "plat", "plain", "coast", "côte"]
HILLY_KEYWORDS = ["hilly", "vallonné", "collines", "hills", "ondulé"]
MOUNTAIN_KEYWORDS = ["mountain", "montagne", "steep", "alpine", "montagneux"]

# Average speeds by drive style (km/h)
SPEED_BY_STYLE = {
    "city": 28,
    "mixed": 45,
    "highway": 85,
}


def extract_number(text: str, patterns: list[str], default: float | None = None) -> float | None:
    """Extract a number from text using regex patterns."""
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                val = match.group(1).replace(",", ".")
                return float(val)
            except (ValueError, IndexError):
                continue
    return default


def parse_distance(text: str) -> float | None:
    """Parse distance from text."""
    value = extract_number(text, PATTERNS["distance"])
    if value is not None and 0 < value <= 500:
        return round(value, 1)
    return None


def parse_temperature(text: str) -> float | None:
    """Parse ambient temperature from text."""
    match = re.search(r"(?:minus|moins|negative|n[ée]gatif)\s*(\d+[\.,]?\d*)", text, re.IGNORECASE)
    if match:
        value = -abs(float(match.group(1).replace(",", ".")))
        if -30 <= value <= 55:
            return round(value, 1)

    match = re.search(r"(-?\d+[\.,]?\d*)\s*(?:°c|celsius|°|degré|degree|c)", text, re.IGNORECASE)
    if match:
        value = float(match.group(1).replace(",", "."))
        if -30 <= value <= 55:
            return round(value, 1)

    match = re.search(r"(?:temp|temperature|weather|m[eé]t[eé]o|ambient|il fait|it is)\s*(?:de|:)?\s*(-?\d+[\.,]?\d*)", text, re.IGNORECASE)
    if match:
        value = float(match.group(1).replace(",", "."))
        if -30 <= value <= 55:
            return round(value, 1)

    return None


def parse_soc(text: str) -> float | None:
    """Parse state of charge (battery %) from text."""
    value = extract_number(text, PATTERNS["soc_start"])
    if value is not None and 5 <= value <= 100:
        return round(value, 1)
    return None


def parse_duration(text: str) -> float | None:
    """Parse duration from text."""
    value = extract_number(text, PATTERNS["duration"])
    if value is not None and 0 < value <= 720:
        return round(value, 1)
    return None


def parse_drive_style(text: str) -> str | None:
    """Parse drive style from text."""
    text_lower = text.lower()
    
    if any(w in text_lower for w in CITY_KEYWORDS):
        return "city"
    if any(w in text_lower for w in HIGHWAY_KEYWORDS):
        return "highway"
    if any(w in text_lower for w in MIXED_KEYWORDS):
        return "mixed"
    
    return None


def parse_terrain(text: str) -> str | None:
    """Parse terrain from text."""
    text_lower = text.lower()
    
    if any(w in text_lower for w in FLAT_KEYWORDS):
        return "flat"
    if any(w in text_lower for w in MOUNTAIN_KEYWORDS):
        return "mountain"
    if any(w in text_lower for w in HILLY_KEYWORDS):
        return "hilly"
    
    return None


def estimate_duration(distance: float, drive_style: str) -> float:
    """Estimate duration based on distance and drive style."""
    avg_speed = SPEED_BY_STYLE.get(drive_style, 45)
    return round((distance / avg_speed) * 60, 1)  # Convert to minutes


def parse_chat_message(message: str) -> dict[str, Any]:
    """Parse a chat message and extract trip parameters."""
    extracted = {
        "distance": parse_distance(message),
        "ambient_temp": parse_temperature(message),
        "soc_start": parse_soc(message),
        "duration": parse_duration(message),
        "drive_style": parse_drive_style(message),
        "terrain": parse_terrain(message),
        "cabin_temp": None,  # Not always extracted, defaults to 22
    }
    
    # Clean up None values from dict
    return {k: v for k, v in extracted.items() if v is not None}


def merge_context(previous_context: dict[str, Any], extracted_params: dict[str, Any]) -> dict[str, Any]:
    """Merge previous context with newly extracted parameters."""
    merged = previous_context.copy()
    merged.update(extracted_params)
    return merged


def validate_chat_params(params: dict[str, Any]) -> tuple[bool, list[str]]:
    """
    Validate extracted parameters.
    Returns: (is_valid, list of missing mandatory fields)
    """
    mandatory_fields = ["distance", "soc_start", "ambient_temp"]
    missing = [field for field in mandatory_fields if field not in params or params[field] is None]
    
    is_valid = len(missing) == 0
    return is_valid, missing


def apply_defaults(params: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Apply sensible defaults for missing optional fields and record assumptions."""
    assumptions: list[str] = []

    if "cabin_temp" not in params or params["cabin_temp"] is None:
        params["cabin_temp"] = 22
        assumptions.append("cabin_temp default 22°C")
    
    if "terrain" not in params or params["terrain"] is None:
        params["terrain"] = "hilly"
        assumptions.append("terrain default hilly")
    
    # Estimate duration if missing
    if ("duration" not in params or params["duration"] is None) and "distance" in params:
        drive_style = params.get("drive_style", "mixed")
        params["duration"] = estimate_duration(params["distance"], drive_style)
        assumptions.append("estimated duration")
    
    # Default drive style
    if "drive_style" not in params or params["drive_style"] is None:
        params["drive_style"] = "mixed"
        assumptions.append("drive_style default mixed")
    
    return params, assumptions


def build_clarifying_question(missing_fields: list[str]) -> str:
    """Generate a natural clarifying question based on missing fields."""
    if not missing_fields:
        return ""
    
    field_to_question = {
        "distance": "How many kilometers do you plan to drive?",
        "soc_start": "What is your current battery percentage?",
        "ambient_temp": "What is the ambient temperature for your trip?",
        "duration": "How long do you expect the trip to take?",
        "drive_style": "What type of driving: city, highway, or mixed?",
        "terrain": "Is the terrain flat, hilly, or mountainous?",
    }
    
    # If only one missing field, use specific question
    if len(missing_fields) == 1:
        return field_to_question.get(missing_fields[0], f"Please provide: {missing_fields[0]}")
    
    # Multiple missing fields - ask about the most critical ones
    critical_fields = [f for f in missing_fields if f in ["soc_start", "ambient_temp", "distance"]]
    if critical_fields:
        field = critical_fields[0]
        return field_to_question.get(field, f"Please provide: {field}")
    
    return f"I need more information about your trip. Please provide: {', '.join(missing_fields)}"


def generate_chat_reply(params: dict[str, Any], prediction: Any, assumptions: list[str]) -> str:
    """Generate a human-readable response after prediction."""
    distance = params.get("distance", 0)
    soc = params.get("soc_start", 0)
    temp = params.get("ambient_temp", 0)
    style = params.get("drive_style", "mixed")
    terrain = params.get("terrain", "hilly")
    
    range_km = prediction.estimated_range_km
    remaining = range_km - distance
    will_arrive = remaining >= 0
    consumption = prediction.estimated_consumption_kwh_km
    
    # Build main response
    lines = []
    lines.append(
        f"For a {distance:.0f} km {style} trip at {temp:.0f}°C with {soc:.0f}% battery, "
        f"your estimated range is **{range_km:.1f} km**."
    )
    
    if will_arrive:
        lines.append(f"✓ You should complete the trip with about **{remaining:.0f} km** of margin.")
    else:
        lines.append(f"⚠ The trip is risky. You're short by about **{abs(remaining):.0f} km**.")
    
    lines.append(f"Estimated consumption: {consumption:.3f} kWh/km")
    
    if assumptions:
        assumption_text = ", ".join(assumptions)
        lines.append(f"(I assumed {assumption_text} since you didn't specify them)")
    
    # Add practical notes
    if prediction.notes:
        lines.append("")
        lines.append("**Tips:**")
        for note in prediction.notes[:2]:
            lines.append(f"- {note}")
    
    return "\n".join(lines)


def handle_chat(request: ChatRequest) -> ChatResponse:
    """Handle a chat request and return a response."""
    try:
        # Extract parameters from message
        extracted = parse_chat_message(request.message)
        
        # Merge with previous context if provided
        context_dict = {}
        if request.context:
            context_dict = request.context.model_dump(exclude_none=True)
        
        merged_params = merge_context(context_dict, extracted)
        
        # Validate mandatory fields
        is_valid, missing = validate_chat_params(merged_params)
        
        if not is_valid:
            return ChatResponse(
                status="needs_clarification",
                reply=build_clarifying_question(missing),
                extracted_params=extracted,
                prediction=None,
                missing_fields=missing,
                clarifying_question=build_clarifying_question(missing),
            )
        
        # Apply defaults for optional fields
        merged_params, assumptions = apply_defaults(merged_params)
        
        # Build scenario and predict
        try:
            scenario = ScenarioInput(
                distance=merged_params["distance"],
                duration=merged_params["duration"],
                soc_start=merged_params["soc_start"],
                ambient_temp=merged_params["ambient_temp"],
                cabin_temp=merged_params.get("cabin_temp", 22),
                drive_style=merged_params.get("drive_style", "mixed"),
                terrain=merged_params.get("terrain", "hilly"),
            )
        except ValueError as e:
            return ChatResponse(
                status="error",
                reply=f"I couldn't understand your trip parameters. Please check: {str(e)}",
                extracted_params=extracted,
                prediction=None,
                missing_fields=missing,
            )
        
        # Generate features and predict
        try:
            context = build_features_from_scenario(scenario)
            prediction = predict_from_payload(
                context.raw_payload,
                drive_style=context.drive_style,
                terrain=context.terrain,
                climate_load_kw=context.climate_power_kw,
            )
        except Exception as e:
            return ChatResponse(
                status="error",
                reply=f"Prediction failed: {str(e)}",
                extracted_params=extracted,
                prediction=None,
                missing_fields=[],
            )
        
        # Generate reply
        reply_text = generate_chat_reply(merged_params, prediction, assumptions)
        
        return ChatResponse(
            status="prediction_ready",
            reply=reply_text,
            extracted_params=merged_params,
            prediction=prediction,
            missing_fields=[],
            clarifying_question=None,
        )
    
    except Exception as e:
        return ChatResponse(
            status="error",
            reply=f"An unexpected error occurred: {str(e)}",
            extracted_params={},
            prediction=None,
            missing_fields=[],
        )
