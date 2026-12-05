ALTER TABLE waiver_audit_log ADD COLUMN IF NOT EXISTS seq bigserial;

CREATE UNIQUE INDEX IF NOT EXISTS waiver_audit_log_seq_idx ON waiver_audit_log (seq);
