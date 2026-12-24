-- CAST-54 rollback: remove only authoring-owned draft state. Foundation
-- organizations, users, assessments, assessment_versions, and questions
-- remain intact; the migration ledger version is removed by the runner.

DROP INDEX IF EXISTS authoring_rubric_levels_criterion;
DROP TABLE IF EXISTS authoring_rubric_levels;
DROP TABLE IF EXISTS authoring_rubric_criteria;
DROP INDEX IF EXISTS authoring_questions_draft_position;
DROP TABLE IF EXISTS authoring_questions;
DROP INDEX IF EXISTS authoring_drafts_tenant_status;
DROP TABLE IF EXISTS authoring_drafts;
