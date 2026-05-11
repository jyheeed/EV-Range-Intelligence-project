import mimetypes

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ALLOWED_ORIGINS, APP_NAME, APP_VERSION, STATIC_DIR, VEHICLE_NAME
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ModelMetricsResponse,
    PredictionResponse,
    RawFeatureInput,
    RegressionPredictionResponse,
    ScenarioInput,
)
from app.services.feature_builder import build_features_from_scenario
from app.services.predictor import get_model_metrics, predict_from_payload, predict_regression_from_payload
from app.services.chatbot_service import handle_chat
from app.services.analytics_service import (
    get_analytics_charts,
    get_analytics_summary,
    get_config_payload,
    get_feature_importance,
    get_system_status,
)

app = FastAPI(title=APP_NAME, version=APP_VERSION)

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

INDEX_PATH = STATIC_DIR / "index.html"


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    return FileResponse(
        INDEX_PATH,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.get("/health")
def health() -> dict:
    status = get_system_status()
    return {
        "status": status["status"],
        "app": APP_NAME,
        "version": APP_VERSION,
        "vehicle": VEHICLE_NAME,
        "warnings": status["warnings"],
    }


@app.get("/api/v1/config")
def config() -> dict:
    return get_config_payload()


@app.get("/api/v1/analytics/summary")
def analytics_summary() -> dict:
    return get_analytics_summary()


@app.get("/api/v1/analytics/charts")
def analytics_charts() -> dict:
    return get_analytics_charts()


@app.get("/api/v1/system/status")
def system_status() -> dict:
    return get_system_status()


@app.get("/api/v1/model/metrics", response_model=ModelMetricsResponse)
def model_metrics() -> ModelMetricsResponse:
    return get_model_metrics()


@app.get("/api/v1/model/feature-importance")
def feature_importance() -> list:
    return get_feature_importance()


@app.post("/api/v1/predict", response_model=PredictionResponse)
def predict_from_scenario(scenario: ScenarioInput) -> PredictionResponse:
    try:
        context = build_features_from_scenario(scenario)
        return predict_from_payload(
            context.raw_payload,
            drive_style=context.drive_style,
            terrain=context.terrain,
            climate_load_kw=context.climate_power_kw,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/predict/raw", response_model=PredictionResponse)
def predict_from_raw(raw: RawFeatureInput) -> PredictionResponse:
    try:
        return predict_from_payload(
            raw.model_dump(),
            drive_style="raw_input",
            terrain="raw_input",
            climate_load_kw=raw.climate_power_mean,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/predict/regression", response_model=RegressionPredictionResponse)
def predict_regression_from_scenario(scenario: ScenarioInput) -> RegressionPredictionResponse:
    try:
        context = build_features_from_scenario(scenario)
        return predict_regression_from_payload(context.raw_payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/predict", response_model=PredictionResponse)
def legacy_predict(payload: dict = Body(...)) -> PredictionResponse:
    """Backward-compatible endpoint for existing clients."""
    try:
        if "velocity_mean" in payload:
            raw = RawFeatureInput(**payload)
            return predict_from_payload(
                raw.model_dump(),
                drive_style="raw_input",
                terrain="raw_input",
                climate_load_kw=raw.climate_power_mean,
            )

        scenario = ScenarioInput(**payload)

        context = build_features_from_scenario(scenario)
        return predict_from_payload(
            context.raw_payload,
            drive_style=context.drive_style,
            terrain=context.terrain,
            climate_load_kw=context.climate_power_kw,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc



@app.post("/api/v1/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """
    Intelligent chatbot endpoint that understands natural language trip descriptions.

    Extracts trip parameters from the user message, asks clarifying questions if needed,
    and returns a prediction when all mandatory fields are available.
    """
    return handle_chat(request)
