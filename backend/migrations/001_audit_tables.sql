CREATE TABLE IF NOT EXISTS verification_runs (
    run_id uuid PRIMARY KEY,
    source text NOT NULL CHECK (source IN ('mcp_ide', 'bitbucket_pr', 'judge_sim')),
    pr_id text,
    jira_issue_key text NOT NULL,
    commit_sha text,
    status text NOT NULL CHECK (status IN ('PASS', 'BLOCKED', 'NEEDS_REVIEW', 'OVERRIDDEN')),
    violations_json jsonb NOT NULL DEFAULT '[]',
    tier2_status text NOT NULL CHECK (tier2_status IN ('OK', 'TIER2_UNAVAILABLE', 'SKIPPED')),
    latency_ms integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS verification_runs_commit_sha_idx ON verification_runs (commit_sha);

CREATE TABLE IF NOT EXISTS waiver_audit_log (
    waiver_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES verification_runs (run_id),
    adr_page_id text NOT NULL,
    approver_account_id text NOT NULL,
    reason text NOT NULL,
    prev_hash text NOT NULL,
    entry_hash text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now()
);
