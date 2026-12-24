-- CAST-40 rollback: remove only the additive release lifecycle columns and
-- their index. Foundation assessments, assessment_versions, and audit rows
-- remain intact; the migration ledger version is removed by the runner.

DROP INDEX IF EXISTS assessments_tenant_draft;
ALTER TABLE assessments DROP COLUMN draft_id;
ALTER TABLE assessments DROP COLUMN scheduled_at;
ALTER TABLE assessments DROP COLUMN ended_at;
