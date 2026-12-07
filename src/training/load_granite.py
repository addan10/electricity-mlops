
"""
Granite TTM R3 Model Loader

Loads the decomposed Granite TTM R3 architecture.

Important:
- This checkpoint uses separate trend and residual forecasters.
- Therefore, TinyTimeMixerForDecomposedPrediction is required.
- The script checks missing and unexpected checkpoint weights.
- It refuses to continue if pretrained weights do not load correctly.
"""

import logging
from pathlib import Path

import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

# Find the root directory of the project.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Local directory containing the downloaded checkpoint.
MODEL_DIR = (
    PROJECT_ROOT
    / "models"
    / "granite-ttm-r3"
)

# We are using CPU because the laptop does not have an NVIDIA GPU.
DEVICE = torch.device("cpu")


# ---------------------------------------------------------
# 2. LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. LOAD THE CORRECT MODEL ARCHITECTURE
# ---------------------------------------------------------

def load_granite_model():
    """
    Load the Granite TTM R3 decomposed architecture.

    output_loading_info=True returns details about checkpoint
    weights that were missing or unexpected.

    We reject the model if pretrained weights do not match.
    """

    logger.info("Checking local model directory...")

    # Verify that the model directory exists.
    if not MODEL_DIR.exists():
        raise FileNotFoundError(
            f"Model directory not found: {MODEL_DIR}"
        )

    # Verify the required checkpoint files.
    required_files = [
        MODEL_DIR / "config.json",
        MODEL_DIR / "model.safetensors",
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Required model file missing: {file_path}"
            )

    logger.info(
        "Loading Granite TTM R3 decomposed architecture..."
    )

    # Load the R3 checkpoint using its correct architecture.
    model, loading_info = (
        TinyTimeMixerForDecomposedPrediction.from_pretrained(
            str(MODEL_DIR),
            local_files_only=True,
            use_safetensors=True,
            output_loading_info=True,
        )
    )

    # Inspect checkpoint loading results.
    missing_keys = loading_info.get("missing_keys", [])
    unexpected_keys = loading_info.get("unexpected_keys", [])
    mismatched_keys = loading_info.get("mismatched_keys", [])

    # Print loading statistics.
    print("\n========== CHECKPOINT LOADING REPORT ==========")
    print("Missing keys:", len(missing_keys))
    print("Unexpected keys:", len(unexpected_keys))
    print("Mismatched keys:", len(mismatched_keys))
    print("================================================\n")

    # Do not accept a partially initialized pretrained model.
    if missing_keys or unexpected_keys or mismatched_keys:

        logger.error(
            "Checkpoint weights do not match the selected architecture."
        )

        # Print a few examples to help investigate the issue.
        if missing_keys:
            logger.error(
                "Example missing keys: %s",
                missing_keys[:5],
            )

        if unexpected_keys:
            logger.error(
                "Example unexpected keys: %s",
                unexpected_keys[:5],
            )

        if mismatched_keys:
            logger.error(
                "Example mismatched keys: %s",
                mismatched_keys[:5],
            )

        raise RuntimeError(
            "Pretrained checkpoint was not loaded cleanly. "
            "Forecasting is blocked until this is resolved."
        )

    # Move the successfully loaded model to CPU.
    model = model.to(DEVICE)

    # Set evaluation mode.
    model.eval()

    logger.info(
        "All pretrained checkpoint weights matched successfully."
    )

    return model


# ---------------------------------------------------------
# 4. INSPECT MODEL CONFIGURATION
# ---------------------------------------------------------

def inspect_model(model):
    """
    Display model configuration and parameter information.
    """

    config = model.config

    # Calculate total model parameters.
    total_parameters = sum(
        parameter.numel()
        for parameter in model.parameters()
    )

    # Calculate trainable model parameters.
    trainable_parameters = sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )

    print("\n========== GRANITE TTM R3 MODEL ==========")

    print("Architecture:", type(model).__name__)

    print("Model type:", config.model_type)

    print("Context length:", config.context_length)

    print("Prediction length:", config.prediction_length)

    print("Input channels:", config.num_input_channels)

    print("Device:", DEVICE)

    print("Total parameters:", total_parameters)

    print("Trainable parameters:", trainable_parameters)

    print("Training mode:", model.training)

    print("==========================================\n")


# ---------------------------------------------------------
# 5. MAIN PIPELINE
# ---------------------------------------------------------

def main():
    """
    Load and verify the Granite TTM R3 checkpoint.
    """

    logger.info("Starting Granite TTM R3 loading pipeline...")

    # Load the correct pretrained architecture.
    model = load_granite_model()

    # Display model details.
    inspect_model(model)

    logger.info(
        "Granite TTM R3 verification completed successfully."
    )

    return model


# ---------------------------------------------------------
# 6. SCRIPT ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":
    main()
