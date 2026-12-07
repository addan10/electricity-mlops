
"""
Inspect Granite TTM R3 internal architecture.

This script checks how the model handles:
- Multiple input channels
- Exogenous channels
- Future values
- Decomposed forecasting

It does not modify or train the checkpoint.
"""

import inspect
from pathlib import Path

import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_DIR = PROJECT_ROOT / "models" / "granite-ttm-r3"


# ---------------------------------------------------------
# 2. LOAD MODEL
# ---------------------------------------------------------

def load_model():
    """Load the existing pretrained checkpoint."""

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        str(MODEL_DIR),
        local_files_only=True,
        use_safetensors=True,
    )

    model.to(torch.device("cpu"))
    model.eval()

    return model


# ---------------------------------------------------------
# 3. INSPECT INTERNAL METHODS
# ---------------------------------------------------------

def inspect_method(model, method_name):
    """Print source code for an available model method."""

    method = getattr(model, method_name, None)

    print("\n" + "=" * 75)
    print(f"METHOD: {method_name}")
    print("=" * 75)

    if method is None:
        print("Method not found.")
        return

    try:
        print("Signature:")
        print(inspect.signature(method))

        print("\nSource code:")
        print(inspect.getsource(method)[:18000])

    except (OSError, TypeError) as error:
        print("Could not inspect method:", error)


# ---------------------------------------------------------
# 4. INSPECT MODEL COMPONENTS
# ---------------------------------------------------------

def inspect_components(model):
    """List important internal model components."""

    print("\n" + "=" * 75)
    print("MODEL COMPONENTS")
    print("=" * 75)

    for name, module in model.named_children():
        print(f"{name}: {type(module).__name__}")

    print("\nConfiguration class:")
    print(type(model.config).__name__)
    
    
"""
Inspect Granite internal exogenous-channel implementation.

This script only reads model source code.
It does not modify model weights or configuration.
"""

import inspect


def inspect_exogenous_implementation(model):
    """Inspect the components responsible for future exogenous inputs."""

    components = [
        ("trend_forecaster", model.trend_forecaster),
        ("residual_forecaster", model.residual_forecaster),
    ]

    for component_name, component in components:
        print("\n" + "=" * 75)
        print(f"COMPONENT: {component_name}")
        print("=" * 75)

        print("Configuration:")
        print("Input channels:", component.config.num_input_channels)
        print("Prediction channels:", component.config.prediction_channel_indices)
        print("Exogenous channels:", component.config.exogenous_channel_indices)
        print(
            "Forecast channel mixing:",
            component.config.enable_forecast_channel_mixing,
        )

        # Inspect the underlying forecast model's forward implementation.
        try:
            print("\nForward signature:")
            print(inspect.signature(component.forward))

            print("\nForward source:")
            print(inspect.getsource(component.forward)[:15000])

        except (OSError, TypeError) as error:
            print("Could not inspect forward:", error)

        # Inspect the forecast channel mixing module if available.
        print("\nInternal modules:")

        for name, module in component.named_children():
            print(f"{name}: {type(module).__name__}")
            
            
"""
Inspect Granite TTM forecast head and exogenous mixing.

This script only inspects model components.
It does not change model configuration or weights.
"""

import inspect


def inspect_forecast_head(model):
    """Inspect the forecast head inside both forecasters."""

    forecasters = [
        ("trend_forecaster", model.trend_forecaster),
        ("residual_forecaster", model.residual_forecaster),
    ]

    for name, forecaster in forecasters:

        print("\n" + "=" * 75)
        print(f"FORECAST HEAD: {name}")
        print("=" * 75)

        head = forecaster.head

        # Print all modules inside the forecast head.
        for module_name, module in head.named_modules():
            print(f"{module_name}: {type(module).__name__}")

        # Inspect the head's forward method.
        print("\nHEAD FORWARD SIGNATURE:")
        print(inspect.signature(head.forward))

        print("\nHEAD FORWARD SOURCE:")

        try:
            print(inspect.getsource(head.forward)[:20000])
        except (OSError, TypeError) as error:
            print("Could not inspect head source:", error)

        # Print any forecast-channel-mixing related attributes.
        print("\nEXOGENOUS / MIXING ATTRIBUTES:")

        for attribute_name in dir(head):

            if any(
                keyword in attribute_name.lower()
                for keyword in ["exog", "forecast_channel", "mixing", "fcm"]
            ):
                try:
                    attribute = getattr(head, attribute_name)
                    print(
                        f"{attribute_name}: "
                        f"{type(attribute).__name__}"
                    )
                except Exception:
                    pass



def inspect_fcm_block():
    """
    Inspect the Forecast Channel Mixing implementation
    and identify how future exogenous channels are consumed.
    """
    import inspect

    from tsfm_public.models.tinytimemixer import modeling_tinytimemixer

    print("\n" + "=" * 75)
    print("FORECAST CHANNEL MIXING SOURCE")
    print("=" * 75)

    module = modeling_tinytimemixer

    for name, obj in inspect.getmembers(module, inspect.isclass):
        if "ForecastChannel" in name or name == "ForecastChannelMixer":
            print(f"\nCLASS: {name}")

            try:
                print("\nINIT SIGNATURE:")
                print(inspect.signature(obj.__init__))

                print("\nFORWARD SIGNATURE:")
                print(inspect.signature(obj.forward))

                print("\nFORWARD SOURCE:")
                print(inspect.getsource(obj.forward))

            except (AttributeError, TypeError) as error:
                print("Inspection error:", error)
                
                



# ---------------------------------------------------------
# 5. MAIN EXECUTION
# ---------------------------------------------------------

def main():
    """Run internal architecture inspection."""

    print("Loading Granite TTM R3...")

    model = load_model()

    print("Model loaded successfully.")

    inspect_components(model)
    
    inspect_exogenous_implementation(model)
    
    inspect_forecast_head(model)
    
    inspect_fcm_block()

    # Inspect how input and future values are processed.
    inspect_method(model, "_forward_decomposed")

    # Inspect the underlying forecasting architecture.
    inspect_method(model, "forward")

    # Inspect model configuration class.
    print("\nCONFIGURATION SOURCE")
    print(inspect.getsource(type(model.config))[:12000])


if __name__ == "__main__":
    main()
