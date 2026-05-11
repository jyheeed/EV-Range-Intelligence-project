# EV Range Intelligence Pro

EV Range Intelligence Pro is a BMW i3 academic demo application that combines machine learning range prediction, BI analytics, and a conversational assistant in one FastAPI-backed web interface.

## What is included

- FastAPI backend with prediction, chatbot, analytics, config, and system-status endpoints.
- A unified static web app served from `/` with Overview, ML Predictor, BI Dashboard, Chat Assistant, and System Status sections.
- Optional Power BI embed support through configuration.
- The existing Streamlit chatbot remains available for quick conversational testing.
- Tests for the API, frontend assets, analytics endpoints, and chatbot flow.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open the unified web app at `http://localhost:8000`.

## Run the Streamlit chatbot

```bash
streamlit run chatbot/chatbot.py
```

## Run tests

```bash
pytest
```

## API endpoints

- `GET /`
  - serves the unified frontend
- `GET /health`
- `GET /api/v1/config`
  - returns optional Power BI embed configuration
- `GET /api/v1/analytics/summary`
- `GET /api/v1/analytics/charts`
- `GET /api/v1/system/status`
- `GET /api/v1/model/metrics`
  - returns classifier metrics and regression availability for the academic demo
- `POST /api/v1/predict`
  - accepts high-level trip inputs: distance, duration, SoC, temperature, drive style, terrain
- `POST /api/v1/predict/regression`
  - returns a continuous `Energy_per_km` estimate when packaged regression artifacts are available
- `POST /api/v1/chat`
  - parses the user message, asks clarifying questions, and returns a prediction when possible
- `POST /predict`
  - backward-compatible endpoint that accepts either the compact scenario input or the old raw feature payload
- `POST /api/v1/predict/raw`
  - accepts the full 31-feature payload for debugging or notebook interoperability

## Power BI configuration

Set `POWERBI_EMBED_URL` in `.env` or your deployment environment to enable the optional embedded Power BI panel. If the variable is empty, the BI dashboard shows native analytics only.

## Docker

```bash
docker build -t ev-range-intelligence .
docker run -p 8000:8000 --env-file .env ev-range-intelligence
```

## Notes

- The ML model is still a binary consumption classifier, not a continuous range regressor.
- Range is estimated from the prediction class using fixed consumption rates.
- The trained model is based on one vehicle family and 69 usable trips.
- The trained model artifact was created with scikit-learn 1.7.2. Keep that version pinned when installing dependencies.
- A prototype regression model for `Energy_per_km` can be trained from the packaged trip dataset for academic evaluation.

## Academic Demo Guide

### 1. Start the API

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

### 2. Optional: regenerate the regression prototype

```bash
python ..\scripts\train_regression_model.py
```

This trains a packaged academic prototype and saves:

- `models/best_model_regression.pkl`
- `models/regression_feature_names.pkl`
- `models/regression_metrics.json`

### 3. Show the ML Predictor

- Open **ML Predictor**
- Use the built-in demo scenarios:
  - `Cold Highway Trip`
  - `City Efficient Trip`
  - `Mountain Risk Trip`
  - `Normal Mixed Trip`
- Explain that the production endpoint still uses the classifier
- Then point to the regression comparison card as the next technical upgrade toward continuous `Energy_per_km`

### 4. Show the BI Dashboard

- Open **BI Dashboard**
- Walk through the five tabs:
  - `Executive Overview`
  - `Consumption Analysis`
  - `Battery & Range`
  - `Trip Patterns`
  - `Model Performance`
- Use the architecture card to explain the end-to-end pipeline
- If Power BI is not configured, say that the native analytics remain fully available by design

### 5. Show the Chat Assistant

- Open **Chat Assistant**
- Try prompts such as:
  - `Can I drive 45 km at -5C with 60% battery on highway?`
  - `Je dois faire 30 km avec 55% batterie, il fait moins 3 degrés.`
  - `I have 70% battery and need to drive 80 km on mountain roads.`
  - `Explain why consumption is high.`

### 6. How to talk about the model limitation

Use direct wording:

> The current production model is a binary high-consumption vs low-consumption classifier. The project already demonstrates the full ML product pipeline, and the next upgrade is a stronger continuous `Energy_per_km` regression model.
