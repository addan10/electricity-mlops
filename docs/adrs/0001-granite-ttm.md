# ADR-0001: Use IBM Granite TinyTimeMixer R3 as the primary forecaster

## Status

Accepted - 2026-12-07.

## Context

We need an hourly electricity demand forecaster for US EIA Balancing
Authority cities. Hardware budget is CPU-only; wall-clock budget per
request is under two seconds. Training data per city sits around five
years of hourly observations (~44k rows). The model must support
exogenous weather features and emit prediction intervals.

## Decision

Use the fine-tuned IBM Granite TinyTimeMixer R3 checkpoint
(`TinyTimeMixerForDecomposedPrediction`) with:

- context length 512 hours,
- prediction length 30 hours,
- seven input channels (demand plus six NASA POWER weather features),
- multi-quantile head with nine quantile levels (p10..p90).

Fine-tuning runs offline on Columbus; the serving backend only loads the
resulting `models/granite-electricity-finetuned/` checkpoint.

## Consequences

**We get:**

- 1-hour MAE of 8.9 MW on the Columbus test window, 30-hour MAE 38.4 MW
  (documented in `data/processed/backtesting/horizon_analysis/horizon_metrics.csv`).
- Free quantile output (we expose the p10-p90 band in the UI).
- CPU-friendly inference: ~5.7 MB safetensors, forward pass in the low
  seconds on an unloaded core.

**We accept:**

- Fixed 30-hour prediction length per forward pass. Longer horizons
  require recursive chaining, which the audit confirmed is catastrophic
  (ADR-0001's companion finding: MAE skill score -3.49 vs weekly naive
  on the full-April backtests). We do not sell long-horizon forecasting.
- Multi-region requires fine-tuning per city. The region registry
  records which cities currently have a tuned checkpoint.
- The specific `transformers_version: "5.23.0"` recorded in the
  checkpoint's `config.json` pins the compatible transformers release.

## Alternatives considered

- **Zero-shot Granite TTM.** Drops the fine-tune step, works for any
  region immediately. Rejected because the backtest MAE was materially
  worse on Columbus than the fine-tuned variant, and fine-tuning is
  cheap (minutes on CPU with the shipped scripts).
- **LSTM / Seq2Seq RNN.** A fair baseline; rejected because training
  one to a defensible number inside the FYP window is risky and the
  published numbers on similar US cities put tuned LSTMs in the same
  neighborhood as Granite's 1-step MAE without matching its native
  30-hour multi-step output.
- **Gradient-boosted trees (XGBoost / LightGBM) with lag + calendar
  features.** Would almost certainly beat persistence at 1-step and
  could rival Granite at short horizons. Not ruled out; flagged as a
  follow-up baseline. Rejected as the primary forecaster because the
  built-in multi-quantile output of Granite is a product feature we
  want in the UI without wiring quantile regressors manually.
- **Classical SARIMA / Holt-Winters.** Strong on univariate hourly
  load but does not consume exogenous weather natively. Rejected.
- **Hand-written multi-step neural net.** Rejected: implementation
  risk inside the FYP window; no clear accuracy or interpretability
  advantage over a published, pretrained open-weight model.

## Related

- `docs/01_AUDIT_REPORT.md` section 8 for the real numbers table.
- `data/processed/backtesting/honest_baselines.json` for the clean
  baseline recomputation.
- `data/processed/backtesting/long_horizon/granite_long_horizon_summary.json`
  for the catastrophic recursive-chain finding.