-- CAST-54 (Plane step 21): assessment authoring drafts, question bank, and
-- rubric authoring. Draft state is owned by this ticket and stays separate
-- from released assessment content (0001 assessments/assessment_versions),
-- which CAST-40 owns for publication. Additive: existing rows are preserved.

CREATE TABLE authoring_drafts (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL,
    scheduled_at TEXT,
    score_threshold INTEGER NOT NULL DEFAULT 0,
    revision INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    CHECK (duration_minutes >= 1),
    CHECK (score_threshold >= 0),
    CHECK (revision >= 1)
);

CREATE INDEX authoring_drafts_tenant_status
    ON authoring_drafts (organization_id, status);

CREATE TABLE authoring_questions (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    draft_id TEXT NOT NULL,
    question_type TEXT NOT NULL,
    prompt TEXT NOT NULL,
    position INTEGER NOT NULL,
    points_max INTEGER NOT NULL DEFAULT 0,
    requirements TEXT NOT NULL DEFAULT '',
    ai_policy_enabled INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, draft_id, position),
    FOREIGN KEY (organization_id, draft_id)
        REFERENCES authoring_drafts (organization_id, id),
    CHECK (question_type IN (
        'short_text', 'long_text', 'numeric', 'multiple_choice', 'rubric'
    )),
    CHECK (position >= 1),
    CHECK (points_max >= 0),
    CHECK (ai_policy_enabled IN (0, 1))
);

CREATE INDEX authoring_questions_draft_position
    ON authoring_questions (organization_id, draft_id, position);

CREATE TABLE authoring_rubric_criteria (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    label TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, question_id, position),
    FOREIGN KEY (organization_id, question_id)
        REFERENCES authoring_questions (organization_id, id),
    CHECK (position >= 1)
);

CREATE TABLE authoring_rubric_levels (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    criterion_id TEXT NOT NULL,
    max_points INTEGER NOT NULL,
    description TEXT,
    position INTEGER NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, criterion_id, position),
    FOREIGN KEY (organization_id, criterion_id)
        REFERENCES authoring_rubric_criteria (organization_id, id),
    CHECK (max_points >= 0),
    CHECK (position >= 1)
);

CREATE INDEX authoring_rubric_levels_criterion
    ON authoring_rubric_levels (organization_id, criterion_id, position);
