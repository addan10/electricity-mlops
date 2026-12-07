# Backend container image.
# Build from the project root:
#   docker build -t electricity-backend -f backend/Dockerfile .

FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Minimal OS deps for pandas/pyarrow/torch wheels.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps first for better layer caching.
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend code.
COPY backend/ /app/backend/

# Copy only the runtime assets the service needs (not the whole data/ tree).
COPY models/granite-electricity-finetuned/ /app/models/granite-electricity-finetuned/
COPY data/processed/columbus_cleaned.csv /app/data/processed/columbus_cleaned.csv
COPY data/processed/weather_climatology/historical_weather_profile.csv \
     /app/data/processed/weather_climatology/historical_weather_profile.csv

# Run as non-root.
RUN useradd --create-home --uid 1000 appuser \
 && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Single Uvicorn worker is enough while we hold the model in memory;
# scale with a reverse proxy + multiple containers instead of workers.
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]