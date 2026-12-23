-- CAST-24 rollback: remove only authentication-owned state. Foundation
-- organizations, users, roles, memberships, assessments, and audit events
-- remain intact; the migration ledger version is removed by the runner.

DROP INDEX IF EXISTS auth_audit_subject;
DROP TABLE IF EXISTS auth_audit_events;
DROP INDEX IF EXISTS auth_throttle_lookup;
DROP TABLE IF EXISTS auth_throttle_events;
DROP INDEX IF EXISTS auth_password_resets_user_expiry;
DROP TABLE IF EXISTS auth_password_resets;
DROP INDEX IF EXISTS auth_sessions_user_expiry;
DROP TABLE IF EXISTS auth_sessions;
DROP INDEX IF EXISTS auth_email_verifications_user;
DROP TABLE IF EXISTS auth_email_verifications;
DROP TABLE IF EXISTS auth_credentials;
