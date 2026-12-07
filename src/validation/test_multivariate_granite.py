
"""
Test multivariate Granite after adapting its quantile heads.

The decoder-conditioning branch is disabled because its channel
dimensions are incompatible with the single-target configuration.

The final quantile convolution is adjusted to accept the remaining
hidden channels while preserving compatible pretrained weights.

Forecast Channel Mixing (FCM) remains enabled.
"""

import torch
import torch.nn as nn

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# Local adapted checkpoint.
MODEL_PATH = "models/granite-ttm-r3-multivariate"

# Model input dimensions.
BATCH_SIZE = 2
CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 30
NUM_CHANNELS = 7


def adapt_quantile_head(child, name):
    """
    Disable decoder conditioning and adapt the final quantile layer.

    Preserve the pretrained hidden-feature weights and output bias.
    """

    quantile_head = child.multi_quantile_head_block
    old_layer = quantile_head.pw2

    # Disable the incompatible decoder-conditioning branch.
    quantile_head.mq_use_decoder_pool = False
    child.config.mq_use_decoder_pool = False

    # Number of hidden channels produced by pw1.
    hidden_channels = quantile_head.pw1.out_channels

    # Confirm that the original layer has hidden + conditioning channels.
    expected_old_channels = hidden_channels * 2

    if old_layer.in_channels != expected_old_channels:
        raise ValueError(
            f"{name}: Unexpected pw2 input channels. "
            f"Expected {expected_old_channels}, "
            f"found {old_layer.in_channels}."
        )

    # Create a replacement Conv1d layer without conditioning channels.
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

    # Copy compatible pretrained weights.
    with torch.no_grad():
        new_layer.weight.copy_(
            old_layer.weight[:, :hidden_channels, :]
        )

        # Preserve the original output bias.
        if old_layer.bias is not None:
            new_layer.bias.copy_(old_layer.bias)

    # Replace the original final quantile layer.
    quantile_head.pw2 = new_layer

    print(f"\n{name.upper()}")
    print(
        "Quantile decoder conditioning:",
        quantile_head.mq_use_decoder_pool,
    )
    print("Original pw2 input channels:", old_layer.in_channels)
    print("Adapted pw2 input channels:", new_layer.in_channels)
    print(
        "FCM enabled:",
        child.config.enable_forecast_channel_mixing,
    )


def main():
    """Load the adapted model and test its forward pass."""

    print("Loading adapted Granite model...")

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        MODEL_PATH,
        local_files_only=True,
    )

    # Adapt both decomposed forecasters.
    for name in ["trend_forecaster", "residual_forecaster"]:
        child = getattr(model, name)
        adapt_quantile_head(child, name)

    # Keep parent configuration consistent.
    model.config.mq_use_decoder_pool = False

    # Set inference mode.
    model.eval()

    # Historical context: Demand + six weather variables.
    past_values = torch.randn(
        BATCH_SIZE,
        CONTEXT_LENGTH,
        NUM_CHANNELS,
    )

    # Future input: target is unknown; weather is supplied.
    future_values = torch.randn(
        BATCH_SIZE,
        PREDICTION_LENGTH,
        NUM_CHANNELS,
    )

    # Set dummy future demand values.
    future_values[:, :, 0] = 0.0

    print("\nRunning forward pass...")

    with torch.inference_mode():
        output = model(
            past_values=past_values,
            future_values=future_values,
        )

    # Extract model predictions.
    if hasattr(output, "prediction_outputs"):
        predictions = output.prediction_outputs
    else:
        predictions = output[0]

    print("\nForward pass completed.")
    print("Prediction shape:", tuple(predictions.shape))

    # Verify one target channel and 30 forecast steps.
    expected_shape = (
        BATCH_SIZE,
        PREDICTION_LENGTH,
        1,
    )

    if tuple(predictions.shape) != expected_shape:
        raise RuntimeError(
            f"Expected prediction shape {expected_shape}, "
            f"but received {tuple(predictions.shape)}."
        )

    print("SUCCESS: Expected output shape verified.")


if __name__ == "__main__":
    main()
