# Electricity Demand Forecasting for Private Operators

**FYP, Fall 2026.** A decision-support platform that forecasts 30
hours of hourly electricity demand for **private electricity operators
in Pakistan** - housing societies (Bahria Town, DHA), university
campuses, industrial estates - so their generation teams can schedule
gensets, buy spot power, and avoid both shortfalls and over-generation.

Validated on US EIA Balancing-Authority data (Columbus) because
comparable operator-level Pakistani data was not accessible during
development. The commercial deployment path to a real Pakistani
operator is a single fine-tune on their shared data.

Full product pitch: `docs/BUSINESS_FRAMING.md`.

## Honest short version

- Target market: **Pakistani private electricity operators**.
- Training + validation: **US EIA Balancing Authority hourly data**,
  Columbus as the primary case.
- 1-hour MAPE on Columbus: **2.25 %** (MAE 8.9 MW on a ~2000 MW system).
- 30-hour MAPE on Columbus: **9.52 %** (MAE 38.4 MW).
- Recursive chaining beyond 30 hours fails catastrophically (MAE skill
  score -3.49 vs weekly naive). We only sell the 30-hour window.
- Future weather is historical climatology, not a real weather forecast.
  Every response labels it.
- Any "supply" or "gap" number in the UI is simulated and labeled.
  We have demand data only.

See `docs/01_AUDIT_REPORT.md` for the full numbers and
`data/processed/backtesting/honest_baselines.json` for the clean
baseline recomputation.

## Layout

```
backend/     FastAPI + Pydantic + Motor + Argon2 + PyJWT. ~63 Python files, ~75 tests.
frontend/    Next.js 15 App Router + TypeScript + Tailwind v4 + shadcn/ui + Motion.
src/         Offline ML pipeline: training, evaluation, feature building, cleaning.
data/        Raw + cleaned + backtest artefacts. Gitignored above a few MB.
models/      Granite base + multivariate + fine-tuned checkpoints.
docs/        Audit report, defense notes, business framing, ADRs, project log.
docker-compose.yml   Mongo + backend + web, one command.
.github/     CI workflow + PR template.
```

## Run (one command, Docker)

```powershell
cp backend/.env.example .env
# set JWT_ACCESS_SECRET + JWT_REFRESH_SECRET in .env (>= 32 chars each)
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend Swagger: http://localhost:8000/docs

## Run (local dev, no Docker)

Backend (needs Python 3.12 - 3.14 does not have torch wheels yet, but
if your machine's security policy allows unsigned Python DLLs, 3.14
also works; see `docs/01_AUDIT_REPORT.md` section 11):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt -r backend\requirements-dev.txt
copy backend\.env.example .env
pytest backend/tests -q
uvicorn backend.app.main:app --reload
```

Frontend (another terminal):

```powershell
cd frontend
pnpm install
copy .env.example .env.local
pnpm dev
```

## Seeding the first admin (when Mongo is on)

```powershell
# add ADMIN_EMAIL + ADMIN_PASSWORD to .env (temporarily)
python -m backend.scripts.seed_admin
# delete ADMIN_PASSWORD from .env after.
```

## What this project is NOT

- **Not a national-grid forecaster.** Target is private operators, not
  DISCOs or NEPRA.
- **Not deployed to a real Pakistani operator yet.** Commercial path
  described in `docs/BUSINESS_FRAMING.md` and ADR-0005.
- **Not a long-horizon forecaster.** The 30-hour window is honest;
  everything beyond that collapses.
- **Not a weather model.** Future weather is historical climatology;
  every response says so.
- **Not a supply / gap analyzer.** We have demand only; any gap number
  in later views is simulated and labeled.

## Docs / audit trail

- `docs/BUSINESS_FRAMING.md` - the product pitch, one page.
- `docs/01_AUDIT_REPORT.md` - Phase-1 deliverable per the master prompt.
- `docs/DEFENSE_NOTES.md` - 30-minutes-before-panel briefing.
- `docs/adrs/*.md` - architecture decision records (5 so far).
- `docs/PROJECT_LOG.md` - every patch and decision, newest first.
- `data/processed/backtesting/honest_baselines.json` - clean baseline
  numbers (corrects the old summary's 81.75 % bogus MAPE to 10.88 %).