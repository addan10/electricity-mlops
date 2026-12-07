from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction
)

model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
    "models/granite-ttm-r3-multivariate",
    local_files_only=True
)

print("\nPARENT CONFIG ATTRIBUTES:")
print([
    key for key in vars(model.config)
    if "config" in key.lower() or "mq_" in key.lower()
])

for name in ["trend_forecaster", "residual_forecaster"]:
    child = getattr(model, name)

    print(f"\n{name.upper()}")
    print("mq_use_decoder_pool:",
          child.config.mq_use_decoder_pool)
    print("mq_cond_path:",
          child.config.mq_cond_path)
    print("mq_cond_mode:",
          child.config.mq_cond_mode)
    print("prediction_channel_indices:",
          child.config.prediction_channel_indices)
    print("exogenous_channel_indices:",
          child.config.exogenous_channel_indices)
