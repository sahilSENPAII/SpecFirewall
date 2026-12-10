CREATE INDEX IF NOT EXISTS verification_runs_status_source_created_idx
    ON verification_runs (status, source, created_at DESC);
