"""Region registry.

A declarative list of regions the backend serves. To add a region, add
one entry here. /regions and /regions/{id}/history pick it up with no
other code change.

Each region can declare:
  - cleaned_csv_name: path to the cleaned 7-channel dataset.
  - model_name: the model folder under MODELS_DIR used for inference.
  - model_mode: "fine_tuned" when the model was trained on that region,
                "zero_shot"  when a base Granite model is used as-is.

Honest reporting: /forecast returns model_mode so the UI can tell the
operator whether this region ran on its own fine-tune or on the base
Granite TTM checkpoint in zero-shot mode. A region with no cleaned
dataset yet keeps model_name=None and simply cannot be forecasted.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from backend.app.core.settings import get_settings


ModelMode = Literal["fine_tuned", "zero_shot"]


@dataclass(frozen=True)
class RegionConfig:
    id: str                       # lowercase, URL-safe
    name: str                     # display name
    timezone: str                 # IANA tz, used for climatology lookups
    cleaned_csv_name: str | None  # None = no cleaned dataset yet
    model_name: str | None        # None = no model assigned yet
    model_mode: ModelMode | None  # None when model_name is None


# Columbus has its own fine-tune (best accuracy for Columbus). Every
# other region runs the SAME fine-tuned checkpoint in zero-shot mode -
# the model has never seen their data, so by ML convention this is a
# zero-shot cross-domain transfer. It is not as accurate as a per-region
# fine-tune, but it is architecturally stable and produces usable
# forecasts today. The upstream granite-ttm-r3-multivariate base is
# incompatible with the installed tsfm_public version (quantile head
# weight shape mismatch), so we standardise on the Columbus checkpoint.
# Omaha stays no_model because its raw demand data is almost entirely
# empty - longest continuous block is only 23 hours, below the 512-hour
# context the model needs.
_REGIONS: list[RegionConfig] = [
    RegionConfig(
        id="columbus",
        name="Columbus",
        timezone="America/New_York",
        cleaned_csv_name="columbus_cleaned.csv",
        model_name="granite-electricity-finetuned",
        model_mode="fine_tuned",
    ),
    RegionConfig(
        id="lincoln",
        name="Lincoln",
        timezone="America/Chicago",
        cleaned_csv_name="LINCOLN_cleaned.csv",
        model_name="granite-electricity-finetuned",
        model_mode="zero_shot",
    ),
    RegionConfig(
        id="los_alamos",
        name="Los Alamos",
        timezone="America/Denver",
        cleaned_csv_name="LOS ALAMOS_cleaned.csv",
        model_name="granite-electricity-finetuned",
        model_mode="zero_shot",
    ),
    RegionConfig(
        id="el_paso",
        name="El Paso",
        timezone="America/Denver",
        cleaned_csv_name="EL PASO_cleaned.csv",
        model_name="granite-electricity-finetuned",
        model_mode="zero_shot",
    ),
    RegionConfig(
        id="omaha",
        name="Omaha",
        timezone="America/Chicago",
        cleaned_csv_name="OMAHA_cleaned.csv",
        model_name="granite-electricity-finetuned",
        model_mode="zero_shot",
    ),
    RegionConfig(
        id="fort_defiance",
        name="Fort Defiance",
        timezone="America/Denver",
        cleaned_csv_name="FORT DEFIANCE_cleaned.csv",
        model_name="granite-electricity-finetuned",
        model_mode="zero_shot",
    ),
]


@lru_cache(maxsize=1)
def _by_id() -> dict[str, RegionConfig]:
    return {r.id: r for r in _REGIONS}


def all_regions() -> list[RegionConfig]:
    """Every region known to the backend, in registry order."""
    return list(_REGIONS)


def get_region(region_id: str) -> RegionConfig | None:
    """Lookup by id (case-insensitive)."""
    if not region_id:
        return None
    return _by_id().get(region_id.lower())


def cleaned_csv_path(region: RegionConfig) -> Path | None:
    """Full path to the cleaned CSV for a region, or None."""
    if region.cleaned_csv_name is None:
        return None
    return get_settings().DATA_DIR / "processed" / region.cleaned_csv_name


def model_path(region: RegionConfig) -> Path | None:
    """Full path to the model folder for a region, or None."""
    if region.model_name is None:
        return None
    return get_settings().MODELS_DIR / region.model_name


def has_cleaned_data(region: RegionConfig) -> bool:
    p = cleaned_csv_path(region)
    return p is not None and p.exists()


def has_model(region: RegionConfig) -> bool:
    p = model_path(region)
    return p is not None and p.exists()


def unique_model_names() -> list[str]:
    """De-duplicated list of model folder names used across all regions.

    Lifespan iterates this to warm every unique model once, even when two
    regions share the same checkpoint (e.g. Lincoln + Los Alamos both use
    granite-ttm-r3-multivariate).
    """
    seen: set[str] = set()
    out: list[str] = []
    for r in _REGIONS:
        if r.model_name and r.model_name not in seen:
            seen.add(r.model_name)
            out.append(r.model_name)
    return out
