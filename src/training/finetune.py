
"""
Fine-tune Granite TTM R3 for multivariate electricity demand forecasting.

Input channels:
    0: Demand (MW)
    1: T2M
    2: T2MDEW
    3: T2MWET
    4: QV2M
    5: RH2M
    6: PRECTOTCORR

Context length: 512 hours
Prediction length: 30 hours

Training uses normalized future values for FCM and computes
the demand loss separately in the original MW scale.
"""

import os
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

MODEL_PATH = "models/granite-ttm-r3-multivariate"
OUTPUT_DIR = Path("models/granite-electricity-finetuned")

TRAIN_PATH = "data/processed/windows/train_windows.npz"
VALIDATION_PATH = "data/processed/windows/validation_windows.npz"

CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 30
NUM_CHANNELS = 7

BATCH_SIZE = 4
EPOCHS = 10
LEARNING_RATE = 1e-5
WEIGHT_DECAY = 1e-4

NUM_WORKERS = 0
RANDOM_SEED = 42

DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


# ---------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------

def set_seed(seed):
    """Set random seeds for reproducible training."""

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# ---------------------------------------------------------
# Dataset
# ---------------------------------------------------------

class ElectricityWindowDataset(Dataset):
    """Load prepared multivariate electricity forecasting windows."""

    def __init__(self, file_path):
        """Load arrays from a prepared NPZ dataset."""

        with np.load(file_path) as data:
            self.past_values = data["past_values"].copy()
            self.future_values = data["future_values"].copy()
            self.future_targets = data["future_targets"].copy()

        self.past_values = torch.from_numpy(
            self.past_values
        ).float()

        self.future_values = torch.from_numpy(
            self.future_values
        ).float()

        self.future_targets = torch.from_numpy(
            self.future_targets
        ).float()

        # Validate expected shapes.
        assert self.past_values.shape[1:] == (
            CONTEXT_LENGTH,
            NUM_CHANNELS,
        )

        assert self.future_values.shape[1:] == (
            PREDICTION_LENGTH,
            NUM_CHANNELS,
        )

        assert self.future_targets.shape[1:] == (
            PREDICTION_LENGTH,
        )

    def __len__(self):
        """Return the number of windows."""

        return len(self.past_values)

    def __getitem__(self, index):
        """Return one historical window and its future targets."""

        return (
            self.past_values[index],
            self.future_values[index],
            self.future_targets[index],
        )


# ---------------------------------------------------------
# Model adaptation
# ---------------------------------------------------------

def adapt_quantile_heads(model):
    """
    Apply the same quantile-head compatibility adaptation
    verified in the forward-pass test.
    """

    for name in ["trend_forecaster", "residual_forecaster"]:
        child = getattr(model, name)

        quantile_head = child.multi_quantile_head_block

        # Disable incompatible decoder conditioning.
        quantile_head.mq_use_decoder_pool = False
        child.config.mq_use_decoder_pool = False

        old_layer = quantile_head.pw2
        hidden_channels = quantile_head.pw1.out_channels

        if old_layer.in_channels != hidden_channels * 2:
            raise ValueError(
                f"{name}: Unexpected quantile-head dimensions."
            )

        new_layer = nn.Conv1d(
            in_channels=hidden_channels,
            out_channels=old_layer.out_channels,
            kernel_size=old_layer.kernel_size,
            stride=old_layer.stride,
            padding=old_layer.padding,
            dilation=old_layer.dilation,
            groups=old_layer.groups,
            bias=old_layer.bias is not None,
            padding_mode=old_layer.padding_mode,
        )

        with torch.no_grad():
            new_layer.weight.copy_(
                old_layer.weight[:, :hidden_channels, :]
            )

            if old_layer.bias is not None:
                new_layer.bias.copy_(old_layer.bias)

        quantile_head.pw2 = new_layer

        print(
            f"{name}: quantile head adapted "
            f"({old_layer.in_channels} -> {new_layer.in_channels})"
        )

    model.config.mq_use_decoder_pool = False

    return model


# ---------------------------------------------------------
# Future weather normalization
# ---------------------------------------------------------

def normalize_future_values(model, past_values, future_values):
    """
    Normalize future values using statistics from historical context.

    This ensures future FCM inputs use the same channel-wise
    location and scale as the historical context.
    """

    past_mask = torch.ones_like(past_values)

    _, loc, scale = model.scaler(
        past_values,
        past_mask,
    )

    normalized_future = model.scaler.transform(
        future_values,
        loc,
        scale,
    )

    # The future target channel is unknown at inference time.
    # Keep its dummy values at zero in normalized space.
    normalized_future[:, :, 0] = 0.0

    return normalized_future


# ---------------------------------------------------------
# Training and validation
# ---------------------------------------------------------

def run_epoch(
    model,
    dataloader,
    optimizer=None,
    training=True,
):
    """
    Run one training or validation epoch.

    Loss is calculated in the original Demand (MW) scale.
    """

    if training:
        model.train()
    else:
        model.eval()

    total_loss = 0.0
    total_samples = 0

    loss_function = nn.L1Loss(reduction="mean")

    for past_values, future_values, future_targets in dataloader:

        past_values = past_values.to(DEVICE)
        future_values = future_values.to(DEVICE)
        future_targets = future_targets.to(DEVICE)

        # Normalize future channels using historical context statistics.
        normalized_future = normalize_future_values(
            model,
            past_values,
            future_values,
        )

        if training:
            optimizer.zero_grad(set_to_none=True)

        with torch.set_grad_enabled(training):

            # Built-in loss is disabled because future_values
            # are normalized for FCM.
            output = model(
                past_values=past_values,
                future_values=normalized_future,
                return_loss=False,
            )

            predictions = output.prediction_outputs

            # Model returns predictions in original MW scale.
            predictions = predictions.squeeze(-1)

            loss = loss_function(
                predictions,
                future_targets,
            )

            if training:
                loss.backward()

                # Prevent unusually large gradient updates.
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(),
                    max_norm=1.0,
                )

                optimizer.step()

        batch_size = past_values.size(0)

        total_loss += loss.item() * batch_size
        total_samples += batch_size

    return total_loss / max(total_samples, 1)


# ---------------------------------------------------------
# Checkpoint saving
# ---------------------------------------------------------

def save_checkpoint(model, optimizer, epoch, validation_loss):
    """Save the best fine-tuned model and optimizer state."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    model.save_pretrained(OUTPUT_DIR)

    torch.save(
        {
            "epoch": epoch,
            "validation_mae": validation_loss,
            "optimizer_state_dict": optimizer.state_dict(),
        },
        OUTPUT_DIR / "training_state.pt",
    )


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

def main():
    """Load data, fine-tune Granite, and save the best checkpoint."""

    set_seed(RANDOM_SEED)

    print("Device:", DEVICE)
    print("Loading training windows...")

    train_dataset = ElectricityWindowDataset(TRAIN_PATH)
    validation_dataset = ElectricityWindowDataset(VALIDATION_PATH)

    train_loader = DataLoader(
        train_dataset,
        batch_size=BATCH_SIZE,
        shuffle=True,
        num_workers=NUM_WORKERS,
        pin_memory=torch.cuda.is_available(),
    )

    validation_loader = DataLoader(
        validation_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False,
        num_workers=NUM_WORKERS,
        pin_memory=torch.cuda.is_available(),
    )

    print("Training samples:", len(train_dataset))
    print("Validation samples:", len(validation_dataset))

    print("\nLoading pretrained adapted Granite...")

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        MODEL_PATH,
        local_files_only=True,
    )

    model = adapt_quantile_heads(model)
    model.to(DEVICE)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY,
    )

    best_validation_loss = float("inf")

    print("\nStarting fine-tuning...")
    print("=" * 60)

    for epoch in range(1, EPOCHS + 1):

        train_loss = run_epoch(
            model=model,
            dataloader=train_loader,
            optimizer=optimizer,
            training=True,
        )

        validation_loss = run_epoch(
            model=model,
            dataloader=validation_loader,
            optimizer=None,
            training=False,
        )

        print(
            f"Epoch {epoch:02d}/{EPOCHS} | "
            f"Train MAE: {train_loss:.4f} MW | "
            f"Validation MAE: {validation_loss:.4f} MW"
        )

        if validation_loss < best_validation_loss:

            best_validation_loss = validation_loss

            save_checkpoint(
                model=model,
                optimizer=optimizer,
                epoch=epoch,
                validation_loss=validation_loss,
            )

            print(
                "Best checkpoint saved. "
                f"Validation MAE: {best_validation_loss:.4f} MW"
            )

        print("-" * 60)

    print("\nFine-tuning completed.")
    print("Best validation MAE:", best_validation_loss)
    print("Checkpoint directory:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
