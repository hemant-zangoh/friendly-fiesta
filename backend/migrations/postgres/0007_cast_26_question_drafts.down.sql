-- CAST-26 down: drop only the question draft table this ticket added.
DROP INDEX IF EXISTS question_answer_drafts_tenant_session;
DROP TABLE IF EXISTS question_answer_drafts;
