-- CAST-29 (Plane step 25): candidate invitations and assessment lifecycle.
-- Owns recruiter-issued candidate invitation state: issuance bound to a
-- tenant, candidate email, and an immutable release (assessment id plus the
-- pinned version number), expiry, deduplication, token rotation counters,
-- delivery intent, and the invited/accepted/revoked lifecycle. The token
-- itself is never stored; only its SHA-256 hash. Portable DDL per the 0001
-- convention: applies to the SQLite development adapter and a disposable
-- PostgreSQL database. Additive: existing rows and tables are preserved.

CREATE TABLE candidate_invitations (
    organization_id TEXT NOT NULL,
    id TEXT NOT NULL,
    assessment_id TEXT NOT NULL,
    release_version INTEGER NOT NULL,
    candidate_email TEXT NOT NULL,
    candidate_user_id TEXT,
    group_label TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'invited',
    token_hash TEXT NOT NULL,
    token_rotations INTEGER NOT NULL DEFAULT 0,
    delivery_state TEXT NOT NULL DEFAULT 'pending',
    expires_at TEXT,
    last_reminded_at TEXT,
    accepted_at TEXT,
    revoked_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, id),
    UNIQUE (organization_id, assessment_id, candidate_email),
    FOREIGN KEY (organization_id, assessment_id)
        REFERENCES assessments (organization_id, id),
    CHECK (status IN ('invited', 'accepted', 'revoked')),
    CHECK (delivery_state IN ('pending', 'sent', 'unavailable')),
    CHECK (release_version >= 1),
    CHECK (token_rotations >= 0)
);

-- Token lookup for accept/resend paths; hashes only, never plaintext.
CREATE INDEX candidate_invitations_token
    ON candidate_invitations (token_hash);

CREATE INDEX candidate_invitations_tenant_status
    ON candidate_invitations (organization_id, status);

CREATE INDEX candidate_invitations_tenant_assessment
    ON candidate_invitations (organization_id, assessment_id);

CREATE INDEX candidate_invitations_candidate
    ON candidate_invitations (organization_id, candidate_email);
