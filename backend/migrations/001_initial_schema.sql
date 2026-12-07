-- Supabase / PostgreSQL schema for electricity-mlops.
--
-- Run this once against a fresh Supabase project:
--   psql "<Supabase connection string>" -f backend/migrations/001_initial_schema.sql
-- or paste into the Supabase dashboard > SQL Editor.
--
-- Idempotent: every CREATE uses IF NOT EXISTS so re-running is safe.
--
-- Shapes mirror the former MongoDB documents. Each row's primary key is
-- exposed as `id` (UUID); application code reads it through an `_id`
-- alias to keep the service layer unchanged.

CREATE EXTENSION IF NOT EXISTS pgcrypto;  -- gen_random_uuid()


-- ---------------------------------------------------------------------------
-- users
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    email               TEXT        NOT NULL UNIQUE,
    password_hash       TEXT        NOT NULL,
    role                TEXT        NOT NULL DEFAULT 'user'
                                     CHECK (role IN ('user', 'admin')),
    status              TEXT        NOT NULL DEFAULT 'active'
                                     CHECK (status IN ('active', 'inactive')),
    is_email_verified   BOOLEAN     NOT NULL DEFAULT FALSE,
    email_verified_at   TIMESTAMPTZ,
    last_login_at       TIMESTAMPTZ,
    password_changed_at TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ---------------------------------------------------------------------------
-- sessions  (refresh-token sessions; one row per active login)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sessions (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    refresh_token_hash  TEXT        NOT NULL DEFAULT '',
    user_agent          TEXT,
    ip                  TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at          TIMESTAMPTZ NOT NULL,
    revoked_at          TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_created
    ON sessions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_expires
    ON sessions (expires_at);


-- ---------------------------------------------------------------------------
-- forecasts  (one row per /forecast call)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS forecasts (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID        REFERENCES users(id) ON DELETE SET NULL,
    region              TEXT        NOT NULL,
    horizon_hours       INTEGER     NOT NULL,
    model_version       TEXT        NOT NULL DEFAULT '',
    first_timestamp_utc TIMESTAMPTZ,
    payload             JSONB       NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_forecasts_user_created
    ON forecasts (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_forecasts_region_created
    ON forecasts (region, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_forecasts_created
    ON forecasts (created_at DESC);


-- ---------------------------------------------------------------------------
-- training_jobs  (one row per admin-triggered training run)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS training_jobs (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID        REFERENCES users(id) ON DELETE SET NULL,
    region              TEXT        NOT NULL,
    model_name          TEXT        NOT NULL,
    hyperparameters     JSONB       NOT NULL DEFAULT '{}'::jsonb,
    status              TEXT        NOT NULL DEFAULT 'queued'
                                     CHECK (status IN
                                            ('queued','running','completed','failed','cancelled')),
    progress            REAL        NOT NULL DEFAULT 0.0,
    message             TEXT        NOT NULL DEFAULT 'Queued',
    log                 JSONB       NOT NULL DEFAULT '[]'::jsonb,
    metrics             JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_training_jobs_created
    ON training_jobs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_training_jobs_status_created
    ON training_jobs (status, created_at DESC);


-- ---------------------------------------------------------------------------
-- password_reset_tokens  (SHA-256 hashes only; raw tokens never stored)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash          TEXT        NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at          TIMESTAMPTZ NOT NULL,
    used_at             TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_prt_token_hash
    ON password_reset_tokens (token_hash);
CREATE INDEX IF NOT EXISTS idx_prt_expires
    ON password_reset_tokens (expires_at);


-- ---------------------------------------------------------------------------
-- email_verification_tokens  (same pattern)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS email_verification_tokens (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash          TEXT        NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at          TIMESTAMPTZ NOT NULL,
    used_at             TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_evt_token_hash
    ON email_verification_tokens (token_hash);
CREATE INDEX IF NOT EXISTS idx_evt_expires
    ON email_verification_tokens (expires_at);


-- ---------------------------------------------------------------------------
-- observations  (hourly demand + weather; unique by region + timestamp)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS observations (
    region          TEXT        NOT NULL,
    timestamp_utc   TIMESTAMPTZ NOT NULL,
    demand_mw       REAL        NOT NULL,
    t2m             REAL        NOT NULL,
    t2mdew          REAL        NOT NULL,
    t2mwet          REAL        NOT NULL,
    qv2m            REAL        NOT NULL,
    rh2m            REAL        NOT NULL,
    prectotcorr     REAL        NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source          TEXT        NOT NULL DEFAULT 'ingestion',
    PRIMARY KEY (region, timestamp_utc)
);
