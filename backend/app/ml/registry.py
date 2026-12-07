"""Model-version registry.

Computes a stable short version string from the active checkpoint's
config.json. Will later back onto Mongo; callers see the same return value.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache

from backend.app.core.settings import get_settings


@lru_cache(maxsize=1)
def get_active_model_version() -> str:
    """Return a short identifier for the active checkpoint."""
    settings = get_settings()
    config_path = settings.active_model_path / "config.json"

    if not config_path.exists():
        return f"{settings.ACTIVE_MODEL_NAME}@unknown"

    raw = config_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()[:8]
    return f"{settings.ACTIVE_MODEL_NAME}@{digest}"