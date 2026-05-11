from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
APP_NAME = "EV Range Intelligence API"
APP_VERSION = "2.0.0"
VEHICLE_NAME = "BMW i3 (60 Ah)"
USABLE_BATTERY_KWH = 18.8
HIGH_CONSUMPTION_RATE = 0.143
LOW_CONSUMPTION_RATE = 0.107
APP_ENV = os.getenv("APP_ENV", "development")
POWERBI_EMBED_URL = os.getenv("POWERBI_EMBED_URL", "")
POWERBI_PAGE_EXECUTIVE = os.getenv("POWERBI_PAGE_EXECUTIVE", "").strip()
POWERBI_PAGE_CONSUMPTION = os.getenv("POWERBI_PAGE_CONSUMPTION", "").strip()
POWERBI_PAGE_BATTERY = os.getenv("POWERBI_PAGE_BATTERY", "").strip()
POWERBI_PAGE_TRIPS = os.getenv("POWERBI_PAGE_TRIPS", "").strip()
POWERBI_PAGE_MODEL = os.getenv("POWERBI_PAGE_MODEL", "").strip()

MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
DASHBOARD_DIR = BASE_DIR / "dashboard"
STATIC_DIR = BASE_DIR / "app" / "static"
MODEL_PATH = Path(os.getenv("MODEL_PATH", MODELS_DIR / "best_model_rf.pkl"))
FEATURE_NAMES_PATH = Path(os.getenv("FEATURE_NAMES_PATH", MODELS_DIR / "feature_names.pkl"))
REGRESSION_MODEL_PATH = Path(os.getenv("REGRESSION_MODEL_PATH", MODELS_DIR / "best_model_regression.pkl"))
REGRESSION_FEATURE_NAMES_PATH = Path(
    os.getenv("REGRESSION_FEATURE_NAMES_PATH", MODELS_DIR / "regression_feature_names.pkl")
)
REGRESSION_METRICS_PATH = Path(os.getenv("REGRESSION_METRICS_PATH", MODELS_DIR / "regression_metrics.json"))
MODEL_EVALUATION_SUMMARY_PATH = Path(
    os.getenv("MODEL_EVALUATION_SUMMARY_PATH", MODELS_DIR / "model_evaluation_summary.json")
)

API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
ALLOWED_ORIGINS = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",") if origin.strip()]
POWERBI_PAGES = {
    "executive": POWERBI_PAGE_EXECUTIVE,
    "consumption": POWERBI_PAGE_CONSUMPTION,
    "battery": POWERBI_PAGE_BATTERY,
    "trips": POWERBI_PAGE_TRIPS,
    "model": POWERBI_PAGE_MODEL,
}
