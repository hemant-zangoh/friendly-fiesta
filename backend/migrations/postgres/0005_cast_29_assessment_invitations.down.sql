-- CAST-29 rollback: drop only the invitation state owned by this migration.

DROP INDEX IF EXISTS candidate_invitations_candidate;
DROP INDEX IF EXISTS candidate_invitations_tenant_assessment;
DROP INDEX IF EXISTS candidate_invitations_tenant_status;
DROP INDEX IF EXISTS candidate_invitations_token;
DROP TABLE IF EXISTS candidate_invitations;
