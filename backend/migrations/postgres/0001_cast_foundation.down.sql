-- CAST-23 (CAST-PLAN-04): rollback for 0001_cast_foundation.sql.
-- Drops in reverse dependency order for a disposable database.

DROP TABLE IF EXISTS ai_artifacts;
DROP TABLE IF EXISTS audit_events;
DROP TABLE IF EXISTS checks;
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS submissions;
DROP TABLE IF EXISTS answers;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS questions;
DROP TABLE IF EXISTS assessment_versions;
DROP TABLE IF EXISTS assessments;
DROP TABLE IF EXISTS memberships;
DROP TABLE IF EXISTS roles;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS organizations;
