-- CAST-26 (Plane step 29): candidate question navigation and versioned
-- answer drafts. Owns the per-question draft rows for one attempt session:
-- the written/choice payload plus the optimistic revision used for
-- conflict detection. The question_id references a question id inside the
-- session's pinned released-version snapshot, not the 0001 questions
-- table, so it carries no foreign key. Additive per the 0001 convention:
-- existing rows and tables are preserved and no foundation table is
-- redefined. Portable DDL applies to the SQLite development adapter and a
-- disposable PostgreSQL database.

CREATE TABLE question_answer_drafts (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    answer_kind TEXT NOT NULL,
    answer_text TEXT,
    choice_id TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, session_id, question_id),
    FOREIGN KEY (organization_id, session_id)
        REFERENCES sessions (organization_id, id),
    CHECK (answer_kind IN ('written', 'choice')),
    CHECK (revision >= 1),
    CHECK (
        (answer_kind = 'written' AND answer_text IS NOT NULL)
        OR (answer_kind = 'choice' AND choice_id IS NOT NULL)
    )
);

CREATE INDEX question_answer_drafts_tenant_session
    ON question_answer_drafts (organization_id, session_id);
