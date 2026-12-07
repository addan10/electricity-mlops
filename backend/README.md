# Electricity Demand Forecasting - Backend

FastAPI service that wraps a fine-tuned IBM Granite TinyTimeMixer (TTM R3)
model and serves 30-hour hourly electricity demand forecasts for US EIA
cities. The current fine-tuned region is **Columbus**; other regions ship
when additional checkpoints are trained.

## Requirements

- Python **3.12** (3.11 also works; 3.14 is too new for torch wheels today).
- About 2 GB disk for the Python deps (torch dominates).
- Internet on first install to download wheels.

## Run locally

From the project root:

```powershell
# 1. Create a fresh venv (one-time)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 2. Install backend deps
pip install -r backend\requirements.txt

# 3. Copy the env template and edit values
copy backend\.env.example .env

# 4. Start the API
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

Open http://localhost:8000/docs for the Swagger UI.

## Folder layout

```
backend/
├── app/
│   ├── main.py              FastAPI entry point
│   ├── core/                settings, logging, errors, startup/shutdown
│   ├── api/v1/              HTTP endpoints (health, forecast, history, regions)
│   ├── schemas/             Pydantic request/response models
│   ├── services/            business logic layer
│   └── ml/                  model loading, preprocessing, prediction, registry
├── tests/                   pytest suite
├── scripts/                 one-off tools (admin seed, migrations)
├── requirements.txt         runtime deps
├── requirements-dev.txt     dev-only deps
├── .env.example             env var names (no values)
└── Dockerfile               container image
```

See `docs/PROJECT_LOG.md` for the patch-by-patch history.