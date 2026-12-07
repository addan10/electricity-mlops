
"""
Load the fine-tuned Granite model for inference.

The model is loaded once when the inference application starts.
"""

import torch

from pathlib import Path
from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# Resolve the project root from this file's location.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Fine-tuned model checkpoint directory.
MODEL_PATH = PROJECT_ROOT / "models" / "granite-electricity-finetuned"


def load_model():
    """
    Load the fine-tuned Granite model and prepare it for inference.

    Returns:
        tuple: Loaded model and selected PyTorch device.
    """

    # Select GPU when available; otherwise use CPU.
    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    # Ensure that the trained checkpoint exists.
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Fine-tuned model not found: {MODEL_PATH}"
        )

    print(f"Loading Granite model from: {MODEL_PATH}")
    print(f"Using device: {device}")

    # Load the fine-tuned checkpoint.
    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        str(MODEL_PATH),
        local_files_only=True,
    )

    # Move model to the selected device.
    model.to(device)

    # Disable training-specific behavior.
    model.eval()

    print("Granite model loaded successfully.")

    return model, device
