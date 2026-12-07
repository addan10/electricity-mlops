# Backend container image for Render / Fly / any Docker host.
# Build from the project root (NOT backend/):
#   docker build -t electricity-backend -f backend/Dockerfile .
#
# Render Blueprint (render.yaml at repo root) sets `dockerfilePath:
# backend/Dockerfile` and builds from the repo context automatically.
#
# IMPORTANT: Model weights (`*.safetensors`, `*.pt`, `*.bin`, `*.pth`) and
# everything under `data/processed/` are gitignored, so they are NOT in
# the build context when building from a fresh git clone. The service
# still boots thanks to the SKIP_MODEL_LOAD env var (set it to `true`
# in production until weights are pushed via git-lfs or an object store).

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

# Backend code + migrations.
COPY backend/ /app/backend/

# Model config files (weights land here later via git-lfs or a startup
# hook; absent weights plus SKIP_MODEL_LOAD=true keeps the service up).
COPY models/ /app/models/

# Run as non-root.
RUN useradd --create-home --uid 1000 appuser \
 && chown -R appuser:appuser /app
USER appuser

# Render injects $PORT; default to 8000 for local Docker.
EXPOSE 8000

# Single Uvicorn worker is enough while we hold the model in memory;
# scale with a reverse proxy + multiple containers instead of workers.
# `sh -c` lets $PORT expand at runtime (Render sets it per instance).
CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
