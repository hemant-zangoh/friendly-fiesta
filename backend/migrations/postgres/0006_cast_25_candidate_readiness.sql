-- CAST-25 (Plane step 27): candidate readiness prior to the scored attempt.
-- Owns consent, device/environment check, and non-scored practice state for
-- an accepted invitation. Additive per the 0001 convention: existing rows
-- and tables are preserved and no invitation or assessment table is
-- redefined. Readiness never starts an attempt clock; start authorization
-- is recorded here only and the session handoff lands with CAST-55.

CREATE TABLE candidate_readiness (
    organization_id TEXT NOT NULL,
    invitation_id TEXT NOT NULL,
    consent_state TEXT NOT NULL DEFAULT 'not_given',
    consent_revision INTEGER NOT NULL DEFAULT 0,
    consented_at TEXT,
    device_check_state TEXT NOT NULL DEFAULT 'pending',
    device_checked_at TEXT,
    practice_state TEXT NOT NULL DEFAULT 'not_started',
    practice_completed_at TEXT,
    start_authorized_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (organization_id, invitation_id),
    FOREIGN KEY (organization_id, invitation_id)
        REFERENCES candidate_invitations (organization_id, id),
    CHECK (consent_state IN ('not_given', 'given')),
    CHECK (consent_revision >= 0),
    CHECK (device_check_state IN ('pending', 'passed', 'failed')),
    CHECK (practice_state IN ('not_started', 'completed'))
);

CREATE INDEX candidate_readiness_tenant_invitation
    ON candidate_readiness (organization_id, invitation_id);
