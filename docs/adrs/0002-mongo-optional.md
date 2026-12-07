# ADR-0002: MongoDB is optional; CSV fallback stays supported

## Status

Accepted - 2026-12-07.

## Context

The FYP is demonstrated on three kinds of environment:

1. The authors' laptops (Windows + Python venv, no infra).
2. The university panel's machine on demo day (Docker may or may not
   be allowed; a Mongo container is not guaranteed to work).
3. A production-ish deployment later (Mongo Atlas + hosted FastAPI).

Requiring MongoDB to boot would mean the demo cannot start on a
bare Windows laptop without extra setup. The project also already has
a working CSV path for live observations from earlier iterations.

## Decision

Treat MongoDB as **optional**:

- Empty `MONGO_URI` env var -> the backend runs without a database.
  - `POST /history` writes to `data/live/demand_history.csv`.
  - `/forecast` still works; the result is not saved.
  - Auth endpoints return `503 auth_unavailable` with a clear message.
  - `/health/ready` reports `mongo_connected: false`.
- `MONGO_URI` set + reachable -> the backend uses Motor for Mongo IO.
  - `POST /history` upserts into the `observations` collection.
  - Every `/forecast` is persisted to the `forecasts` collection.
  - Auth works.
- `MONGO_URI` set but UNREACHABLE at startup -> we log the error and
  continue in the Mongo-off mode (so a flapping database doesn't kill
  the whole app).

Code splits once: `history_service._upsert_mongo` vs `_upsert_csv`.
Everything above and below sees the same public function signature.

## Consequences

**We get:**

- Demo boots on a fresh laptop with one `uvicorn` command.
- No "please install MongoDB first" moment with the panel watching.
- A clean split line between the two storage modes that future work
  can collapse by just deleting the CSV path.

**We accept:**

- Two code paths to maintain for live observations (CSV + Mongo).
  The paths share the validator so semantics stay identical.
- No forecast history + no user accounts in the Mongo-off mode. We
  surface this honestly: auth returns 503 and `/forecasts` returns an
  empty list with `count: 0`.

## Alternatives considered

- **Require Mongo as a hard dependency.** Rejected: raises the demo
  bar from "python a.b" to "install Docker, pull mongo, orchestrate."
- **SQLite.** A real option; file-based so no server process, and the
  Python standard library ships the driver. We rejected it mostly
  because the forecast payload (list of 30 ForecastPoints each with 9
  quantiles) maps cleanly to a nested JSON document and awkwardly to
  rows. Also the master prompt asked for MongoDB.
- **No database; always CSV.** Rejected: no multi-user auth, no
  queryable forecast history. We want those features when the demo
  environment can support them.
- **Supabase / hosted Postgres.** Overkill for an FYP; adds an
  external dependency outside the team's control.