-- Platform tables (idempotent). Applied on backend startup.
CREATE SCHEMA IF NOT EXISTS app;
DROP TABLE IF EXISTS app.alembic_version;  -- left over from the removed Alembic migrations module

CREATE SEQUENCE IF NOT EXISTS app.investigation_seq START 1001;

CREATE TABLE IF NOT EXISTS app.investigations (
    id          text PRIMARY KEY,
    prompt      text NOT NULL,
    scope       jsonb NOT NULL DEFAULT '[]',
    status      text NOT NULL DEFAULT 'running',     -- running | completed | failed
    report      jsonb,
    validation  jsonb,
    events      jsonb,
    saved_to_kb boolean NOT NULL DEFAULT false,
    created_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE TABLE IF NOT EXISTS app.fixes (
    id               text PRIMARY KEY,
    investigation_id text NOT NULL REFERENCES app.investigations(id) ON DELETE CASCADE,
    seq              int  NOT NULL,
    kind             text NOT NULL,                   -- sql | pipeline | api_replay | advice
    title            text NOT NULL,
    finding_ids      jsonb NOT NULL DEFAULT '[]',
    code             text NOT NULL,
    rollback         text,
    rationale        text,
    impact           text,
    params           jsonb NOT NULL DEFAULT '{}',
    status           text NOT NULL DEFAULT 'proposed', -- proposed | applied | failed | rejected
    approved_by      text,
    approved_at      timestamptz,
    result           jsonb
);

CREATE TABLE IF NOT EXISTS app.etl_runs (
    id          serial PRIMARY KEY,
    job         text NOT NULL,
    source_file text NOT NULL,
    status      text NOT NULL,                        -- running | success | failed
    rows_in     int  NOT NULL DEFAULT 0,
    rows_loaded int  NOT NULL DEFAULT 0,
    error       text,
    steps       jsonb NOT NULL DEFAULT '[]',
    schema_diff jsonb,
    started_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE TABLE IF NOT EXISTS app.pipeline_config (
    job            text PRIMARY KEY,
    column_aliases jsonb NOT NULL DEFAULT '{}',
    updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.api_request_log (
    id            bigserial PRIMARY KEY,
    service       text NOT NULL,
    method        text NOT NULL,
    path          text NOT NULL,
    status        int  NOT NULL,
    latency_ms    int  NOT NULL,
    request_body  jsonb,
    response_body jsonb,
    replay_of     bigint,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.services (
    name       text PRIMARY KEY,
    base_url   text NOT NULL,
    chaos      jsonb NOT NULL DEFAULT '{}'
);

-- Databases added on the Connect page. Source 0 (the demo database) comes from .env and is not stored here.
-- The password is stored as plain text: fine for this local POC, not for production.
CREATE TABLE IF NOT EXISTS app.data_sources (
    id          serial PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    host        text NOT NULL,
    port        int  NOT NULL DEFAULT 5432,
    dbname      text NOT NULL,
    username    text NOT NULL,
    password    text NOT NULL DEFAULT '',
    schema_name text NOT NULL DEFAULT 'public',
    active      boolean NOT NULL DEFAULT false,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Monitoring: drift guard, schema baselines, drift events, scheduled checks, health history, alerts.
ALTER TABLE app.pipeline_config ADD COLUMN IF NOT EXISTS drift_guard boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS app.schema_baselines (
    scope       text NOT NULL,                        -- 'job' or 'source:<id>'
    object      text NOT NULL,                        -- job name or table name
    columns     jsonb NOT NULL,                       -- file header list, or {column: type} for a table
    captured_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, object)
);

CREATE TABLE IF NOT EXISTS app.drift_events (
    id          serial PRIMARY KEY,
    detected_at timestamptz NOT NULL DEFAULT now(),
    kind        text NOT NULL,                        -- file | table
    scope       text NOT NULL,
    object      text NOT NULL,
    missing     jsonb NOT NULL DEFAULT '[]',
    added       jsonb NOT NULL DEFAULT '[]',
    changed     jsonb NOT NULL DEFAULT '[]',
    suggestion  jsonb NOT NULL DEFAULT '{}',          -- new column -> old column, for files
    run_id      int,
    status      text NOT NULL DEFAULT 'open',         -- open | mapped | accepted | dismissed
    resolved_at timestamptz
);

CREATE TABLE IF NOT EXISTS app.schedules (
    id             serial PRIMARY KEY,
    source_id      int  NOT NULL,
    agents         jsonb NOT NULL DEFAULT '["database"]',
    every_minutes  int  NOT NULL CHECK (every_minutes >= 5),
    drop_threshold int  NOT NULL DEFAULT 5,
    enabled        boolean NOT NULL DEFAULT true,
    last_run_at    timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.health_history (
    id               serial PRIMARY KEY,
    schedule_id      int,
    source_id        int  NOT NULL,
    investigation_id text NOT NULL,
    health           int  NOT NULL,
    issues           int  NOT NULL DEFAULT 0,
    api_failures     int  NOT NULL DEFAULT 0,
    failed_runs      int  NOT NULL DEFAULT 0,
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.alerts (
    id               serial PRIMARY KEY,
    created_at       timestamptz NOT NULL DEFAULT now(),
    level            text NOT NULL,                   -- info | warning | critical
    title            text NOT NULL,
    message          text NOT NULL,
    investigation_id text,
    read             boolean NOT NULL DEFAULT false
);

-- Pipelines made on the Pipelines page: definition, checked files (quality report + decision), held-back rows.
CREATE TABLE IF NOT EXISTS app.custom_pipelines (
    id           serial PRIMARY KEY,
    name         text NOT NULL UNIQUE,
    source_id    int  NOT NULL,
    target_table text NOT NULL,
    key_column   text NOT NULL,
    columns      jsonb NOT NULL,
    required     jsonb NOT NULL DEFAULT '[]',
    watch_inbox  boolean NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.pipeline_uploads (
    id          serial PRIMARY KEY,
    pipeline_id int  NOT NULL,
    filename    text NOT NULL,
    stored_path text NOT NULL,
    report      jsonb NOT NULL,                       -- columns, counts, issues, reasons per bad row
    status      text NOT NULL DEFAULT 'waiting',      -- waiting | loaded | rejected
    decision    text,                                 -- load_all | load_clean | fix_and_load | reject
    approved_by text,
    result      jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    decided_at  timestamptz
);

CREATE TABLE IF NOT EXISTS app.pipeline_review (
    id         serial PRIMARY KEY,
    upload_id  int  NOT NULL,
    row_no     int  NOT NULL,
    reasons    jsonb NOT NULL,
    row        jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Sign-in: users with a role, and sessions (only the SHA-256 of each token is stored).
CREATE TABLE IF NOT EXISTS app.users (
    id            serial PRIMARY KEY,
    username      text NOT NULL UNIQUE,
    password_hash text NOT NULL,                       -- scrypt
    role          text NOT NULL DEFAULT 'viewer' CHECK (role IN ('viewer', 'reviewer', 'admin')),
    active        boolean NOT NULL DEFAULT true,
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_login    timestamptz
);

CREATE TABLE IF NOT EXISTS app.sessions (
    token_hash text PRIMARY KEY,
    user_id    int  NOT NULL REFERENCES app.users ON DELETE CASCADE,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
