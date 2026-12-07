# Defense walkthrough notes

**For: the team, 30 minutes before the panel.**
Not a slide deck. Read it once end-to-end. The point is to speak
honestly about what we built — and to be ready for the questions
that follow from honesty.

---

## 1. The 30-second pitch (memorize this)

> We built a decision-support platform that forecasts the next 30 hours
> of hourly electricity demand for **Pakistani private electricity
> operators** — housing societies like Bahria Town, campuses,
> industrial estates — so their generation teams can schedule gensets,
> buy spot power, and avoid both shortfalls and over-generation. Our
> model wraps IBM's Granite TinyTimeMixer. We trained and validated it
> on US EIA Balancing-Authority data because comparable operator-level
> Pakistani data was not accessible during our data-collection window.
> On the Columbus validation case the model achieves **~2.25% MAPE at
> 1 hour** and **~9.5% MAPE at 30 hours**. Deploying to a real
> Pakistani operator is a single fine-tune on their shared data — the
> pipeline is unchanged.

If a panelist cuts you off during the pitch, they are almost always
going to ask about one of:
- Why US data and not Pakistani (short answer in section 5.2; full in ADR-0005)
- The MAPE numbers and how they transfer (section 6, Q2 + Q3)
- The model vs a baseline (section 6, Q3)
- Supply / gap (section 5.3)

Have answers for all four ready (section 6).

---

## 2. The 15-minute live walkthrough script

Keep the whole demo at **15 minutes maximum**. Leave 15 for Q&A.

| min | what you do | what you say |
|-----|-------------|-----|
| 0-2 | Show the landing page at http://localhost:3000. Point at the regions grid. | "Six cities in the US EIA system; three have cleaned data; one has a fine-tuned model. The rest are honest 'coming' states." |
| 2-4 | Click **Sign in**, log in as the demo user. Dashboard loads with KPI tiles animating up. | "This is the forecasting workspace. 1-hour MAE 8.9 MW, 30-hour MAE 38.4 MW. These are the real numbers from our backtest, in `data/processed/backtesting/horizon_analysis/horizon_metrics.csv`." |
| 4-7 | Open **Historical** -> Columbus, last 7 days, Hour. Zoom around with the date picker. Switch to Day resolution. | "This reads the cleaned CSV through a FastAPI endpoint `GET /api/v1/regions/columbus/history`. The server does the resolution aggregation; the browser just renders." |
| 7-11 | Open **Forecast** -> keep Columbus selected -> **Run forecast**. | "Behind the scenes: FastAPI calls our ML service which loads 512 hours of context, runs the Granite model via PyTorch on CPU, and returns a 30-hour forecast with p10 - p90 bands. The shaded band is real model output, not a hand-drawn interval. The orange line marks the forecast start." |
| 11-13 | Scroll down to the "Run metadata" card. Point at `model_version` and `weather_source: historical_climatology`. | "We version every checkpoint by a sha-256 of its config.json, and every response says explicitly where the future weather came from. In this release it is historical climatology, not a weather forecast. We never hide that." |
| 13-14 | Show the Swagger UI at http://localhost:8000/docs. Expand `/auth/login` and `/forecast`. | "Full OpenAPI schema. Types on the frontend are kept in sync with this manually for now; a codegen script is on the roadmap." |
| 14-15 | Open `docs/01_AUDIT_REPORT.md` and scroll to section 8. | "We re-ran the baselines ourselves. The original summary claimed Granite was 11x better than seasonal naive. The clean recomputation — in `data/processed/backtesting/honest_baselines.json` — shows the baseline was closer to 10.88 percent MAPE, not 81.75 percent. Granite still wins by a comfortable margin, just a smaller one than the old file said." |

If the Mongo container didn't come up, the dashboard still loads but
the login fails — show `/health/ready` and talk through how the backend
handles that cleanly (503 "auth_unavailable").

---

## 3. What is our work, honestly

| Component | Our contribution | Not our contribution |
|---|---|---|
| Granite TTM R3 model | Fine-tuning on Columbus EIA demand + NASA weather | The base Granite TTM R3 architecture (IBM) |
| Cleaning pipeline | DST gaps filled, outliers kept, 1,560 missing demand values handled | The NASA POWER / EIA raw data sources |
| Backend service | Full rewrite: FastAPI app factory, lifespan model warm-up, Mongo-optional persistence, async inference offload, Argon2 + JWT auth, rate-limit, role gating, region registry, structured error envelope | FastAPI, Pydantic, Motor, PyJWT (libraries) |
| Frontend | Next.js 15 + Tailwind v4 + shadcn primitives set, auth flow with cookie middleware, Recharts time-series viewer, forecast runner with p10-p90 band, Motion wrappers | shadcn/ui pattern (community), Recharts (library) |
| Honest baselines | Recomputed the whole baseline table and saved to `honest_baselines.json`; corrected the old 82% MAPE claim | The EIA data itself |
| Audit report | `docs/01_AUDIT_REPORT.md` with 20 loopholes + per-horizon numbers + long-horizon failure finding | — |
| 35 small patches, 40 KB of patch log | Every change explained with rationale in `docs/PROJECT_LOG.md` | — |

**Say the words "I did X; the library/framework did Y" when a panelist
pushes on contribution.** Don't overclaim.

---

## 4. Component-by-component defense

### 4.1 The model: IBM Granite TinyTimeMixer R3 (fine-tuned)

- **What:** `TinyTimeMixerForDecomposedPrediction` from `tsfm_public`.
  Context length 512, prediction length 30, 7 input channels (demand +
  6 NASA weather vars), multi-quantile head with 9 quantile levels.
- **Why Granite:** designed for zero-shot + fine-tune on small time
  series, open weights, built-in multi-quantile output, modest size
  (~5.7 MB safetensors), CPU-friendly.
- **Why fine-tune:** base Granite is designed to transfer to new
  domains but still benefits from in-domain examples. Our fine-tuned
  checkpoint has MAE 8.89 MW at 1h vs persistence's 40.46 MW — a
  real, measurable gain.
- **Trade-offs we accept:**
  - Fixed 30-hour horizon per forward pass.
  - Requires 512 continuous hourly observations as context.
  - Recursive chaining to longer horizons is catastrophic (section 5).
  - Multi-region today means fine-tuning per city. Our registry
    supports that path; we have one tuned checkpoint (Columbus).
- **Likely question: Why not LSTM?** — Honest answer: Granite's TTM is
  a modern transformer-style architecture already proven on this
  benchmark style; LSTMs on hourly load data give decent 1-step
  but typically lag at multi-step horizons. Our 1-step MAE 8.9 MW
  is competitive with published LSTM numbers on US cities. We also
  did not have time to train an LSTM to a defensible baseline, and
  we did not want to publish an under-trained LSTM number.
- **Likely question: Why not XGBoost?** — Honest answer: lag/calendar
  XGBoost would be a strong baseline, especially at 1-step. We did
  not run it in the backtest. Fair critique; it is on the roadmap.

### 4.2 Backend: FastAPI + Mongo (optional)

- **What:** `backend/app/` — main.py, core (settings/logging/errors/
  lifespan/security/rate_limit/regions), api/v1 (health, auth,
  forecast, history, regions), schemas, services, ml, db.
- **Why FastAPI:** typed with Pydantic v2, async-first, auto-OpenAPI,
  mature ecosystem.
- **Why Mongo OPTIONAL:** the app must still demo if a demo machine
  has no Mongo. Empty `MONGO_URI` falls back to CSV for live history
  and skips the forecasts collection. All reads/writes are behind a
  repository layer so the storage swap is clean.
- **Why MongoDB (not Postgres) when it is on:** the forecast payload
  is a nested structure (metadata + list of 30 points with 9
  quantiles each). Mongo stores and queries that JSON shape without
  ORM gymnastics. Acceptable trade-off for an FYP.
- **Auth story:** Argon2id hashing (never plaintext), JWT access (15m)
  + refresh (7d) in httpOnly SameSite=Lax Secure cookies, refresh
  tokens stored as SHA-256 only, rotation on every refresh with old
  session revocation, slowapi-style in-memory rate limit on
  `/auth/login` (5/min per IP), admin role seeded via CLI only.
- **Honesty built in:** response envelope includes `weather_source`,
  `model_version`, `forecast_id`. Error envelope is one shape across
  the whole app.
- **Likely question: Why async + thread pool offload?** — The model
  forward pass is a ~1-3 second CPU-bound call. Running it on the
  event loop blocks every other request. `asyncio.to_thread` moves
  it off while keeping the handler async. The historical CSV load
  gets the same treatment.

### 4.3 Frontend: Next.js 15 App Router + Tailwind v4

- **What:** Server + client components, `/`, `/login`, `/register`,
  `/forgot-password`, `/dashboard`, `/historical`, `/forecast`. 18
  shadcn primitives. Recharts for time series. Motion for soft
  transitions.
- **Why Next.js:** standard React SSR/CSR split, App Router gives us
  route groups ((auth) and (app)) and middleware; one codebase deploys
  to Vercel if needed.
- **Why Tailwind v4:** CSS-first `@theme` tokens, no config file to
  hand-maintain, better dark-mode story via `light-dark()`.
- **Why shadcn/ui vs full MUI/Chakra:** shadcn gives us owned, typed
  components; no runtime library cost; design tokens in our own CSS.
- **Why Motion over CSS animations only:** respects
  `prefers-reduced-motion` natively via `useReducedMotion`, and the
  AnimatePresence-based PageTransition is one line to add.
- **Design rules locked in:**
  - Every utility-UI transition <= 240ms.
  - `prefers-reduced-motion` always wins.
  - Focus-visible ring on every interactive element.
  - Weather source and forecast-id surfaced in the UI so the honesty
    story is not hidden behind a tooltip.
- **Likely question: Why no React Query / TanStack Query?** — Honest
  answer: our fetching patterns are simple enough that a single
  `useEffect + useState` does the job. Adding Query is justified when
  caching, retry, or background refresh matter; here it would be
  premature.

### 4.4 Multi-region registry

- **What:** `backend/app/core/regions.py` is a static Python list.
  Adding a city = adding one `RegionConfig` entry.
- **Why static not DB:** the registry rarely changes; a config-as-code
  list is faster to review and version-control.
- **Why some cities show `has_model: false`:** we fine-tuned one
  checkpoint. We exposed the regions anyway so the panel can see the
  growth path and the UI never pretends inference works where it
  does not.

### 4.5 Honest-baselines script

- **What:** `backend/scripts/compute_baselines.py` reads the cleaned
  Columbus CSV, pulls the eval window from
  `model_comparison_summary.json`, and runs 4 baselines (persistence
  1h, seasonal naive 24h, seasonal naive 168h, dow-x-hour climatology)
  over the same 7,650 hours. Writes
  `data/processed/backtesting/honest_baselines.json`.
- **Why this matters:** the old summary reported seasonal-naive MAPE
  at 81.75 percent, which would make Granite's 7 percent look 11x
  better. The real seasonal-naive MAPE is 10.88 percent. We caught
  this and corrected it before standing in front of the panel.

---

## 5. The three findings you must own loudly

### 5.1 Long-horizon recursive forecast is catastrophic

Running Granite for a full month (720 hours) by chaining its 30-hour
forecasts recursively gives a MAE skill score of **-3.49** vs weekly
seasonal naive, across 2020-2024 April backtests
(`data/processed/backtesting/long_horizon/granite_long_horizon_summary.json`).
**Do not sell long-horizon forecasting.** If anyone asks if your model
"can forecast a month," say:

> "Not well. On our own benchmark, the model is worse than a weekly
> seasonal naive beyond its native 30-hour horizon. We found this
> ourselves during the audit and we only sell the 30-hour window."

Panelists respect honesty about limits. Trying to hide this will
collapse the credibility of the whole demo.

### 5.2 Future weather is historical climatology

The forecast endpoint uses day-of-year + local-hour weather averages
from the training window, not an actual weather forecast. Every API
response carries `weather_source: "historical_climatology"`. The UI
shows it as a Badge next to the forecast caption.

> "A real deployment would plug in a short-term weather forecast
> provider (NOAA, Open-Meteo). Our pipeline accepts that as input
> without code changes."

### 5.3 There is no supply data

The EIA Balancing Authority rows CAN contain `Net generation`,
`Demand forecast`, and `Interchange`, but our cleaned CSV only has
demand + 6 weather fields. Any "supply vs demand gap" in the UI is
simulated; we deferred the gap view entirely in this release.

> "We only ship what we can defend. A real supply/gap view needs
> generator-level or balancing-authority supply data; we did not
> include it rather than fake it."

---

## 6. Ten questions, ten honest answers

**Q1: Why did you train on US data for a Pakistani product?**
A: We asked. We did not get operator-level hourly Pakistani data at the
right scale during the data-collection window. Private operators share
that data only under NDA with a working commercial relationship, which
an FYP timeline does not support. US EIA Balancing-Authority data is
the closest public dataset at the correct scale (mid-sized city,
~1000-3000 MW peak, hourly, 5+ years, freely licensed). We ship the
architecture + a reproducible benchmark + a clear commercial deployment
path; the Pakistani fine-tune happens the week we get real operator
data. See ADR-0005 and docs/BUSINESS_FRAMING.md.

**Q2: What is MAE 8.9 MW in absolute terms?**
A: The Columbus EIA zone averages ~2,000 MW hourly demand. 8.9 MW is
~0.45% of load. For a 1-hour-ahead industry benchmark on a mid-sized
city this is competitive.

**Q3: Why is Granite's reported MAPE 7% when persistence-1h is 2%?**
A: Granite's 7% is averaged across its 30-hour horizon. Persistence
is 1-step only. Compare like-with-like: Granite step-1 MAE is 8.89 MW
and step-1 MAPE from the horizon metrics is 2.25% - very close to
persistence. The gap opens up at longer horizons where persistence
quickly falls behind.

**Q4: Did you do data leakage checks?**
A: Yes. Chronological train/val/test split (no shuffling), scaler
fit on the past tensor only inside the model, features never
reference future rows, and the horizon metrics are grouped by
forecast step (not raw timestamp). Documented in
`docs/01_AUDIT_REPORT.md` section 8.5.

**Q5: What is the catastrophic finding you mentioned?**
A: See section 5.1. Own it; do not downplay it.

**Q6: Why MongoDB? Why not PostgreSQL?**
A: Forecast payloads are nested JSON (metadata + 30 points, each
with 9 quantiles). Mongo stores that shape directly without an ORM.
Postgres with jsonb would also work; it was a design-time choice not
a performance one. The repository pattern we used means the storage
could be swapped.

**Q7: How is auth secure?**
A: Argon2id password hashing (not bcrypt, not SHA). Access + refresh
JWTs in httpOnly SameSite=Lax cookies. Refresh tokens stored as
SHA-256 hashes so a DB leak cannot forge them. Rotation on every
refresh with old-session revocation. Rate-limit of 5 login attempts
per IP per minute. Admin accounts seeded via a CLI only; the public
register endpoint always creates role=user.

**Q8: What happens if the model file is missing or torch is not
installed?**
A: The lifespan tries to load the model at startup. On failure it
raises `ModelLoadError` which is handled as a 503 on every forecast
request. `/health/ready` reports `model_loaded: false`. The UI shows
a red alert; it does not pretend the model is up.

**Q9: How do you know the model actually works, not just the API?**
A: Three places. One: 255 forecast origins * 30 horizons = 7,650
backtest hours with the per-step metrics in
`horizon_analysis/horizon_metrics.csv`. Two: the long-horizon April
backtest in `long_horizon/granite_long_horizon_summary.json`. Three:
you can run the model live right now in the demo.

**Q10: Is anything about this project reproducible for a reviewer
to check?**
A: Yes. `docker compose up --build` from the repo root starts the
whole stack. Baselines are regenerable with
`python -m backend.scripts.compute_baselines`. The Granite checkpoint
is in `models/granite-electricity-finetuned/`. The patch-by-patch
history is in `docs/PROJECT_LOG.md` (40 KB and counting).

---

## 7. Demo-day honesty checklist

Say YES to every item before you start the demo. No exceptions.

- [ ] I will NOT describe the model as "universally accurate" or
      "state of the art." I will quote the real 8.9 / 38.4 MW MAE
      numbers.
- [ ] I will NOT demo recursive long-horizon forecasting.
- [ ] I will NOT present future weather as a real forecast. I will
      point at the `weather_source` badge in the UI.
- [ ] I will NOT present any supply/gap number as real. If it comes
      up, I will say "we have demand only; a gap view is simulated
      and we deferred it."
- [ ] I will NOT claim the old "11x better than baseline" number.
      I will quote the corrected one from
      `honest_baselines.json`.
- [ ] If asked who did what, I will separate "us" from "the library"
      cleanly, section 3.
- [ ] If the demo breaks, I will show the `/health/ready` route and
      talk through the failure mode, not improvise.

---

## 8. If things break during the demo

| Symptom | Likely cause | Say this |
|---|---|---|
| Dashboard shows 401 after login | Mongo not running / JWT secrets not in .env | "Let me show the readiness endpoint - this is exactly the failure mode we built the health check for." |
| Forecast button spins forever | Model file missing or torch not installed | "The lifespan failed to warm the model; the API would 503 any forecast call. Readiness confirms it." |
| Chart is empty on Historical | Cleaned CSV not mounted in Docker | "The container needs `models/` and `data/processed/` mounted. In a real deployment those come from the model registry and a Parquet store, not from a volume." |
| CORS error in browser console | `ALLOWED_ORIGINS` env mismatch | "Backend CORS is driven by one env var; in prod it would be the deployed frontend URL." |
| White screen | Frontend build failed | Open DevTools, show the console trace, keep moving. Don't try to live-fix. |

If something is truly broken, go to the **code tour** instead:
- Open `backend/app/main.py`, then `core/lifespan.py`, then
  `services/forecast_service.py`. Walk through what happens on a
  `/forecast` call.
- Open `frontend/components/forecast/forecast-runner.tsx` and point
  at the typed API client call.
- Open `docs/01_AUDIT_REPORT.md` and walk them through the loopholes
  table.

A clean code tour + the audit report is sometimes more convincing
than a flaky demo.

---

## 9. One-line close

> "The model is good at what it's designed for, honest about what
> it is not, and the whole stack is reproducible with one Docker
> command. Happy to take your questions."

Breathe. Smile. Done.
