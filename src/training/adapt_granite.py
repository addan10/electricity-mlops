
"""
Adapt pretrained Granite TTM R3 from one channel to seven channels.

Channel 0: Demand (MW)
Channels 1-6: Weather exogenous variables

Only shape-compatible pretrained weights are transferred.
New or shape-mismatched parameters retain their fresh initialization.
"""

import logging
from pathlib import Path

import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerConfig,
    TinyTimeMixerForDecomposedPrediction,
)


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_DIR = PROJECT_ROOT / "models" / "granite-ttm-r3"

OUTPUT_DIR = (
    PROJECT_ROOT
    / "models"
    / "granite-ttm-r3-multivariate"
)

DEVICE = torch.device("cpu")

NUM_INPUT_CHANNELS = 7

PREDICTION_CHANNEL_INDICES = [0]

EXOGENOUS_CHANNEL_INDICES = [1, 2, 3, 4, 5, 6]


# ---------------------------------------------------------
# 2. LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. LOAD ORIGINAL CHECKPOINT
# ---------------------------------------------------------

def load_original_checkpoint():
    """
    Load the original pretrained one-channel Granite checkpoint.
    """

    logger.info("Loading original Granite checkpoint...")

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        str(MODEL_DIR),
        local_files_only=True,
        use_safetensors=True,
    )

    model.to(DEVICE)
    model.eval()

    logger.info("Original checkpoint loaded successfully.")

    return model


# ---------------------------------------------------------
# 4. CREATE MULTIVARIATE CONFIGURATION
# ---------------------------------------------------------

def create_multivariate_config():
    """
    Load the original config and update channel configuration.
    """

    logger.info("Loading original model configuration...")

    config = TinyTimeMixerConfig.from_pretrained(
        str(MODEL_DIR),
        local_files_only=True,
    )

    # Configure seven input channels.
    config.num_input_channels = NUM_INPUT_CHANNELS

    # Only Demand is the prediction target.
    config.prediction_channel_indices = (
        PREDICTION_CHANNEL_INDICES
    )

    # Weather channels are known future exogenous variables.
    config.exogenous_channel_indices = (
        EXOGENOUS_CHANNEL_INDICES
    )

    # Enable future weather information through FCM.
    config.enable_forecast_channel_mixing = True

    # Verify the essential configuration.
    assert config.num_input_channels == 7
    assert config.prediction_channel_indices == [0]
    assert config.exogenous_channel_indices == [1, 2, 3, 4, 5, 6]
    assert config.enable_forecast_channel_mixing is True

    logger.info("Multivariate configuration created.")

    return config


# ---------------------------------------------------------
# 5. BUILD NEW MODEL AND TRANSFER WEIGHTS
# ---------------------------------------------------------

def adapt_model(original_model, config):
    """
    Construct the seven-channel architecture and transfer
    all pretrained parameters whose names and shapes match.
    """

    logger.info("Constructing multivariate Granite architecture...")

    adapted_model = TinyTimeMixerForDecomposedPrediction(
        config
    )

    original_state = original_model.state_dict()
    new_state = adapted_model.state_dict()

    compatible_weights = {}

    mismatched_keys = []
    new_keys = []

    # Compare checkpoint parameters with new architecture.
    for key, new_tensor in new_state.items():

        if key not in original_state:
            new_keys.append(key)
            continue

        old_tensor = original_state[key]

        if old_tensor.shape == new_tensor.shape:
            compatible_weights[key] = old_tensor
        else:
            mismatched_keys.append(
                {
                    "key": key,
                    "old_shape": list(old_tensor.shape),
                    "new_shape": list(new_tensor.shape),
                }
            )

    # Transfer compatible pretrained parameters.
    load_result = adapted_model.load_state_dict(
        compatible_weights,
        strict=False,
    )

    # Report transfer results.
    print("\n========== WEIGHT TRANSFER REPORT ==========")

    print("Original parameters:", len(original_state))
    print("New architecture parameters:", len(new_state))
    print("Transferred parameters:", len(compatible_weights))
    print("New parameters:", len(new_keys))
    print("Shape mismatches:", len(mismatched_keys))

    print("\nNew parameter examples:")
    for key in new_keys[:15]:
        print("  ", key)

    print("\nShape mismatch examples:")
    for item in mismatched_keys[:15]:
        print(
            f"  {item['key']}: "
            f"{item['old_shape']} -> {item['new_shape']}"
        )

    print("\nMissing after transfer:", len(load_result.missing_keys))
    print("Unexpected after transfer:", len(load_result.unexpected_keys))

    print("============================================\n")

    if load_result.unexpected_keys:
        raise RuntimeError(
            "Unexpected parameters found during weight transfer."
        )

    adapted_model.to(DEVICE)

    return adapted_model, {
        "transferred": len(compatible_weights),
        "new": len(new_keys),
        "mismatched": len(mismatched_keys),
        "mismatch_details": mismatched_keys,
    }


# ---------------------------------------------------------
# 6. SAVE ADAPTED MODEL
# ---------------------------------------------------------

def save_adapted_model(model):
    """
    Save the adapted architecture and its transferred weights.
    """

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    model.save_pretrained(
        str(OUTPUT_DIR),
        safe_serialization=True,
    )

    logger.info(
        "Adapted model saved at: %s",
        OUTPUT_DIR,
    )


# ---------------------------------------------------------
# 7. MAIN PIPELINE
# ---------------------------------------------------------

def main():
    """
    Execute the pretrained-to-multivariate adaptation pipeline.
    """

    logger.info("Starting Granite adaptation pipeline...")

    original_model = load_original_checkpoint()

    config = create_multivariate_config()

    adapted_model, report = adapt_model(
        original_model,
        config,
    )

    save_adapted_model(adapted_model)

    print("\nAdaptation completed.")
    print("Output:", OUTPUT_DIR)
    print("Transferred:", report["transferred"])
    print("New:", report["new"])
    print("Mismatched:", report["mismatched"])

    logger.info("Adaptation pipeline completed.")


if __name__ == "__main__":
    main()
