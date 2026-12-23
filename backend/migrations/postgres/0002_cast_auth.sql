-- CAST-24 (CAST-PLAN-03): workspace authentication and recovery state.
--
-- Authentication state is account-level rather than tenant-level. Workspace
-- membership remains owned by 0001 and is read from active membership records.

CREATE TABLE auth_credentials (
    user_id TEXT PRIMARY KEY REFERENCES users (id),
    password_hash TEXT NOT NULL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    verified_at TEXT,
    password_updated_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE auth_email_verifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users (id),
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    consumed_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX auth_email_verifications_user
    ON auth_email_verifications (user_id, expires_at);

CREATE TABLE auth_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users (id),
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX auth_sessions_user_expiry
    ON auth_sessions (user_id, expires_at);

CREATE TABLE auth_password_resets (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users (id),
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    consumed_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX auth_password_resets_user_expiry
    ON auth_password_resets (user_id, expires_at);

CREATE TABLE auth_throttle_events (
    id TEXT PRIMARY KEY,
    purpose TEXT NOT NULL,
    subject_hash TEXT NOT NULL,
    occurred_at TEXT NOT NULL
);

CREATE INDEX auth_throttle_lookup
    ON auth_throttle_events (purpose, subject_hash, occurred_at);

CREATE TABLE auth_audit_events (
    id TEXT PRIMARY KEY,
    actor_user_id TEXT REFERENCES users (id),
    subject_type TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    action TEXT NOT NULL,
    outcome TEXT NOT NULL,
    occurred_at TEXT NOT NULL
);

CREATE INDEX auth_audit_subject
    ON auth_audit_events (subject_type, subject_id, occurred_at);
