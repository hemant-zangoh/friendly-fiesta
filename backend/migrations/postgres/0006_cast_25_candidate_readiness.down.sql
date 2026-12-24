-- CAST-25 rollback: drop only the readiness state owned by this migration.

DROP INDEX IF EXISTS candidate_readiness_tenant_invitation;
DROP TABLE IF EXISTS candidate_readiness;
