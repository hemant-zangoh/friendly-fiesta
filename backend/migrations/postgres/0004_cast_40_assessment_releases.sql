-- CAST-40 (Plane step 23): assessment release lifecycle. The immutable
-- release content itself lives in the foundation assessment_versions table
-- (0001), which CAST-40 owns for publication; this migration only adds the
-- additive lifecycle columns owned by this ticket. Existing rows are
-- preserved and no foundation table is redefined.

ALTER TABLE assessments ADD COLUMN draft_id TEXT;
ALTER TABLE assessments ADD COLUMN scheduled_at TEXT;
ALTER TABLE assessments ADD COLUMN ended_at TEXT;

CREATE INDEX assessments_tenant_draft
    ON assessments (organization_id, draft_id);
