"""Load Granite TinyTimeMixer models into memory.

Two entry points:
  - load_model()             -> single-model legacy path (ACTIVE_MODEL_NAME).
  - load_models_by_name(ns)  -> dict {name: model} for the multi-region path.

torch and tsfm_public are imported LAZILY inside the functions so that
importing this module does not require them. Tests monkey-patch the
caller (backend.app.core.lifespan.load_model /
backend.app.core.lifespan.load_models_by_name), so they never hit the
real import and can run without the ML stack installed.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from backend.app.core.settings import get_settings


if TYPE_CHECKING:
    # Import only for type checkers; never at runtime.
    import torch
    from tsfm_public.models.tinytimemixer import (
        TinyTimeMixerForDecomposedPrediction,
    )


logger = logging.getLogger(__name__)


def _pick_device() -> "torch.device":
    import torch
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


_CONFIG_OVERRIDES: dict[str, dict[str, Any]] = {}


def _load_one(model_name: str, device: "torch.device") -> Any:
    """Load one model folder from MODELS_DIR by name."""
    from tsfm_public.models.tinytimemixer import (
        TinyTimeMixerForDecomposedPrediction,
    )

    settings = get_settings()
    model_path = settings.MODELS_DIR / model_name

    if not model_path.exists():
        raise FileNotFoundError(f"Model folder not found: {model_path}")

    overrides = _CONFIG_OVERRIDES.get(model_name, {})
    logger.info(
        "loading model %s from %s on %s (overrides=%s)",
        model_name,
        model_path,
        device,
        overrides,
    )
    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        str(model_path),
        local_files_only=True,
        **overrides,
    )
    model.to(device)
    model.eval()
    return model


def load_model() -> tuple[Any, "torch.device"]:
    """Load the ACTIVE_MODEL_NAME checkpoint (legacy single-model path)."""
    # Lazy imports: only happen when the function is called.
    import torch  # noqa: F401  (drives device pick)

    settings = get_settings()
    device = _pick_device()
    model = _load_one(settings.ACTIVE_MODEL_NAME, device)
    logger.info("model ready (%s)", settings.ACTIVE_MODEL_NAME)
    return model, device


def load_models_by_name(
    model_names: list[str],
) -> tuple[dict[str, Any], "torch.device"]:
    """Load every named model once; return {name: model} + the shared device.

    Failures are per-model: if one checkpoint fails to load, it is skipped
    with an error log and the function still returns the others. Callers
    (lifespan, forecast_service) treat a missing key as "this region cannot
    be forecasted" and surface a 503 to the client, not a crash.
    """
    import torch  # noqa: F401

    device = _pick_device()
    out: dict[str, Any] = {}
    for name in model_names:
        try:
            out[name] = _load_one(name, device)
            logger.info("model loaded: %s", name)
        except Exception as exc:  # noqa: BLE001 - per-model fault isolation
            logger.error("model load failed for %s: %s", name, exc)
    return out, device
