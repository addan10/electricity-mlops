
"""
Inspect actual runtime tensor dimensions inside the
trend and residual quantile heads.
"""

import torch
from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)

model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
    "models/granite-ttm-r3-multivariate",
    local_files_only=True,
)

model.eval()


def inspect_head(name, child):
    """
    Attach temporary hooks to inspect quantile head inputs.
    """

    head = child.multi_quantile_head_block

    print(f"\n========== {name} ==========")
    print("Conditioning mode:", getattr(head, "mq_cond_mode", None))
    print("Conditioning path:", getattr(head, "mq_cond_path", None))
    print("Decoder pooling:", head.mq_use_decoder_pool)

    print("pw1:", head.pw1)
    print("pw2:", head.pw2)

    for attr in ["dec_proj", "dec_tok_proj", "dec_flat_to_hidden"]:
        module = getattr(head, attr, None)
        print(f"{attr}:", module)

   
    def hook(module, args, kwargs):
        """
        Inspect positional and keyword inputs of the quantile head.
        """

        mean_hat = args[0] if len(args) > 0 else None

        decoder_hidden = kwargs.get("decoder_hidden_state")

        print(f"\n{name} quantile head received:")
        print(
            "mean_hat:",
            None if mean_hat is None else tuple(mean_hat.shape),
        )
        print(
            "decoder_hidden_state:",
            None if decoder_hidden is None
            else tuple(decoder_hidden.shape),
        )

    # Capture keyword arguments as well as positional arguments.
    head.register_forward_pre_hook(
        hook,
        with_kwargs=True,
    )


    head.register_forward_pre_hook(hook)


inspect_head("TREND", model.trend_forecaster)
inspect_head("RESIDUAL", model.residual_forecaster)

past_values = torch.randn(2, 512, 7)
future_values = torch.randn(2, 30, 7)

try:
    with torch.inference_mode():
        model(
            past_values=past_values,
            future_values=future_values,
        )
except Exception as error:
    print("\nForward pass error:", error)
