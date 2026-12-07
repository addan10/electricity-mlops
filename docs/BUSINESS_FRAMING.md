# Business framing - what we are actually selling

**Audience:** the FYP panel, future stakeholders, the team itself when
anyone asks "what is this product?" Read this once; it drives every
line of copy on the website and every slide in a pitch.

---

## The one-paragraph pitch

> A decision-support platform that forecasts the next 30 hours of
> electricity demand for private operators - housing societies,
> campuses, industrial estates - so their generation teams can schedule
> gensets, buy spot power, and avoid both shortfalls and over-generation.
> Our model wraps IBM's Granite TinyTimeMixer and is trained on US EIA
> Balancing-Authority data because that was the only public dataset at
> the right scale. Deploying to a real Pakistani operator is a single
> fine-tune run on their own data.

---

## Who is the customer

**Primary:** large Pakistani private housing societies and campuses
that run their own generation.

- Bahria Town (country's largest private housing operator).
- DHA regional operators.
- University campuses with on-site gensets (NUST, FAST, LUMS, etc.).
- Industrial estates with captive power plants.

**Secondary (longer term):** small DISCOs and smart-city testbeds.

**Not targeted:** national grid operators, NEPRA-regulated DISCOs,
multi-region utilities. Those require a different sales motion and
regulatory posture.

---

## Why these customers care

- Private generation is expensive. Each hour of over-generation wastes
  fuel; each hour of under-generation forces load-shedding or
  emergency buys at spot rates.
- A 30-hour view lets a generation team schedule gensets and plan buys
  for the next shift with real numbers, not gut feeling.
- Even a 1-2 percent accuracy improvement translates to meaningful fuel
  savings at operator scale.

---

## What we actually ship

- A FastAPI backend that serves 30-hour hourly forecasts over HTTP,
  with cookie auth, role separation (admin vs operator), and
  forecast-history persistence in MongoDB.
- A Next.js web app that lets an operator log in, pick their region,
  browse historical consumption, run a forecast, see the result on an
  interactive chart, and review past forecasts.
- An admin panel for the operator's IT / ops lead to manage their own
  team's accounts.
- A region-registry mechanism that lets us add a new operator with one
  config entry once we have their data.

---

## Why we trained on US data, honestly

- Pakistani operators do not publish operator-level hourly load.
- Approaching private operators directly requires an NDA + commercial
  relationship that an FYP timeline does not support.
- US EIA Balancing-Authority data is the closest public dataset at the
  correct scale (mid-sized city, ~1000-3000 MW peak, hourly, 5+ years,
  freely licensed).
- Training on US data proves that the architecture learns the task.
  Deploying to a Pakistani operator requires one additional fine-tune
  on their data - the pipeline is unchanged.

**If a panelist asks "why not Pakistani data?" the honest answer is:**
*"We asked. We did not get it at the right scale during the data-
collection window. US EIA was the best available substitute. We ship
the architecture + the deployment path; the Pakistani fine-tune
happens the week we get real operator data."*

---

## What the Columbus validation actually proves

- **The model learns.** 1-hour MAPE 2.25%, 30-hour MAPE 9.52% on a
  mid-sized city with 5+ years of training data. These numbers are
  defensible and reproducible.
- **The pipeline is production-shaped.** 512-hour context load, async
  inference, quantile-capable head, versioned output, saved to Mongo.
- **The failure modes are known.** Recursive long-horizon chaining is
  catastrophic; weather is climatology, not a forecast; 1 of the 4
  baselines needed to be recomputed because the published summary was
  wrong. All documented in docs/01_AUDIT_REPORT.md.

---

## What transfers to a Pakistani operator and what does not

**Transfers:**

- The architecture (Granite TinyTimeMixer, 512h context, 30h horizon).
- The data pipeline (cleaning, climatology join, context window
  builder, async inference offload).
- The accuracy *shape* (low error at 1h, growing linearly to 30h).
- Percent-error metrics (MAPE).

**Does not transfer:**

- Absolute MW error numbers (Columbus is ~2000 MW; a housing society is
  ~30-100 MW; errors scale with peak).
- The specific fine-tune weights (different city, different climate).
- Any numeric claim without a re-run on operator data.

---

## The honest ask at the panel

> "We have a working product, validated on the best public data at the
> right scale, with a clear commercial deployment path. We are asking
> for the panel's endorsement to continue this into a Pakistani pilot
> with an operator who agrees to share data under NDA."