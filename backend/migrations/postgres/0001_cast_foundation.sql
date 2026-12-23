-- CAST-23 (CAST-PLAN-04): tenant-aware foundation schema.
--
-- Portable DDL: the same file applies to a disposable PostgreSQL database
-- (staging verification before production enablement) and to the SQLite
-- development adapter used by tests. PostgreSQL-specific tuning (row-level
-- security, native types, partitioning) is deferred to later approved
-- migrations. See docs/api/storage.md for the access policies and recovery
-- runbook.
--
-- Tenant scoping rules:
--   * Every tenant-owned table carries organization_id and is keyed
--     (organization_id, id).
--   * Child references use composite foreign keys
--     (organization_id, parent_id) -> parent(organization_id, id), so a row
--     can never reference a parent that belongs to another tenant.
--   * Every read and write path must filter by organization_id first.

-- Tenants and identity ----------------------------------------------------

CREATE TABLE organizations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE roles (
    organization_id TEXT NOT NULL REFERENCES organizations (id),
    id TEXT NOT NULL,
    name TEXT NOT NULL,
    permissions TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, name)
);

CREATE TABLE memberships (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    user_id TEXT NOT NULL REFERENCES users (id),
    role_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, user_id, role_id),
    FOREIGN KEY (organization_id, role_id) REFERENCES roles (organization_id, id)
);

-- Assessments and content --------------------------------------------------

CREATE TABLE assessments (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    current_version INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id)
);

CREATE INDEX assessments_tenant_status
    ON assessments (organization_id, status);

CREATE TABLE assessment_versions (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    assessment_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, assessment_id, version_number),
    FOREIGN KEY (organization_id, assessment_id)
        REFERENCES assessments (organization_id, id)
);

CREATE TABLE questions (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    assessment_version_id TEXT NOT NULL,
    question_type TEXT NOT NULL,
    prompt TEXT NOT NULL,
    position INTEGER NOT NULL,
    scoring_guidance TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, assessment_version_id, position),
    FOREIGN KEY (organization_id, assessment_version_id)
        REFERENCES assessment_versions (organization_id, id)
);

-- Attempts: sessions, answers, submissions --------------------------------

CREATE TABLE sessions (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    assessment_version_id TEXT NOT NULL,
    candidate_user_id TEXT NOT NULL REFERENCES users (id),
    invitation_id TEXT,
    status TEXT NOT NULL DEFAULT 'started',
    draft_content TEXT,
    started_at TEXT NOT NULL,
    submitted_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    FOREIGN KEY (organization_id, assessment_version_id)
        REFERENCES assessment_versions (organization_id, id)
);

CREATE INDEX sessions_tenant_status
    ON sessions (organization_id, status);

CREATE INDEX sessions_candidate
    ON sessions (organization_id, candidate_user_id);

CREATE TABLE answers (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    answer_text TEXT,
    artifact_reference TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, session_id, question_id),
    FOREIGN KEY (organization_id, session_id)
        REFERENCES sessions (organization_id, id),
    FOREIGN KEY (organization_id, question_id)
        REFERENCES questions (organization_id, id)
);

CREATE TABLE submissions (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted',
    submitted_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, session_id),
    FOREIGN KEY (organization_id, session_id)
        REFERENCES sessions (organization_id, id)
);

-- Review, checks, audit, AI artifacts --------------------------------------

CREATE TABLE reviews (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    submission_id TEXT NOT NULL,
    reviewer_user_id TEXT NOT NULL REFERENCES users (id),
    outcome TEXT NOT NULL,
    notes TEXT,
    reviewed_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    FOREIGN KEY (organization_id, submission_id)
        REFERENCES submissions (organization_id, id)
);

CREATE INDEX reviews_tenant_submission
    ON reviews (organization_id, submission_id);

CREATE TABLE checks (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    check_type TEXT NOT NULL,
    outcome TEXT NOT NULL,
    detail TEXT,
    run_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    FOREIGN KEY (organization_id, session_id)
        REFERENCES sessions (organization_id, id)
);

CREATE INDEX checks_tenant_session
    ON checks (organization_id, session_id);

CREATE TABLE audit_events (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    actor_user_id TEXT REFERENCES users (id),
    subject_type TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    action TEXT NOT NULL,
    outcome TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id)
);

CREATE INDEX audit_events_tenant_occurred
    ON audit_events (organization_id, occurred_at);

CREATE INDEX audit_events_subject
    ON audit_events (organization_id, subject_type, subject_id);

CREATE TABLE ai_artifacts (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    session_id TEXT,
    artifact_type TEXT NOT NULL,
    provider_hint TEXT,
    status TEXT NOT NULL DEFAULT 'blocked_pending_approval',
    content TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    FOREIGN KEY (organization_id, session_id)
        REFERENCES sessions (organization_id, id)
);

CREATE INDEX ai_artifacts_tenant_session
    ON ai_artifacts (organization_id, session_id);
