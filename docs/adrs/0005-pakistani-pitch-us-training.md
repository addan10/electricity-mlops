# ADR-0005: Pitch for Pakistani private operators; train/validate on US EIA data

## Status

Accepted - 2026-12-07.

## Context

Our FYP targets **private Pakistani electricity operators** - housing
societies like Bahria Town, DHA, large campuses, industrial estates -
that manage their own generation and distribution. These operators run
small-to-mid-sized grids (tens to low hundreds of MW peak) and face the
same core problem as a utility: predicting the next 24-30 hours of load
so generation can be scheduled and shortages avoided.

Our university panel endorsed this market during the Phase 1 review.

**We tried to get Pakistani operator data first.**

- IESCO, LESCO, and other DISCOs were contacted directly and through
  university channels. No accessible hourly operator-level dataset was
  shared with us during the data-collection window.
- Published Pakistani demand data exists at the national + grid
  aggregate level but not at the private-operator scale we are pitching.
- Private operators would normally share data under NDA + a working
  commercial relationship, which an FYP timeline cannot establish.

## Decision

Train and validate the model on **US EIA Balancing-Authority hourly
demand** data (plus NASA POWER weather for exogenous features). Treat
Columbus as the primary validation city because it is a mid-sized system
(~2000 MW peak) with clean, long-horizon, publicly licensed data.

**Pitch** the resulting architecture for Pakistani private operators.
The commercial deployment path is:

1. Operator signs an NDA + data-sharing agreement.
2. Operator exports >= 1 year of hourly load (plus weather if they have
   it) in a standard CSV schema that matches our ingestion contract.
3. We fine-tune the base Granite TTM on the operator's data and deploy
   their region in the registry (one entry change in
   `backend/app/core/regions.py`; no other code change).

## Consequences

**We get:**

- A defensible honest story at the panel: *"we built for Pakistani
  operators, validated on the only public dataset that matches the
  product's scale, and the same pipeline deploys to any operator that
  signs a data-sharing agreement."*
- A real, reproducible benchmark (MAPE 2.25% at 1 hour, 9.52% at 30
  hours on Columbus) that transfers directionally to any similar system.
- Zero fabrication: no Pakistani numbers claimed, no synthetic data
  passed off as real.

**We accept:**

- The MW figures on the dashboard are specific to Columbus's load scale.
  **Percent-error metrics (MAPE)** transfer to other operators;
  **absolute-MW metrics do not.**
- Domain transfer risk: a Pakistani society's load curve is likely to
  look similar (same diurnal + weekly patterns) but will differ in
  magnitude, holiday effects, and weather sensitivity. A fresh fine-tune
  on operator data is required before going live anywhere real.
- We do not actually ship a working Pakistani deployment today. We ship
  the architecture + a validated pipeline + a commercial path to deploy.

## Alternatives considered

- **Keep claiming we built "for US cities" and defend it that way.**
  Rejected because the Phase 1 panel explicitly endorsed the Pakistani
  private-operator pitch and we would be throwing that work away.
- **Simulate Pakistani data from the US distribution.** Rejected.
  Fabricating data for a defense is dishonest and the panel would catch
  it the moment they asked where the numbers came from.
- **Wait for a real Pakistani data partnership before shipping.**
  Rejected because the FYP timeline does not allow it. We commit to the
  partnership path as the commercial next step instead.
- **Use only aggregate Pakistani grid data from NEPRA / state sources.**
  Rejected: the aggregation level is wrong (country-scale, not operator-
  scale), and we would be forcing the wrong scale onto a model we built
  for the right one.

## Related

- `docs/BUSINESS_FRAMING.md` - the one-page product pitch.
- `docs/01_AUDIT_REPORT.md` section 11 open questions (the market
  decision was logged there).
- `docs/DEFENSE_NOTES.md` section 1 - the 30-second pitch starts with
  the Pakistani operator framing.