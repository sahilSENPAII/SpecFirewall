CREATE TABLE IF NOT EXISTS compiled_adrs (
    adr_page_id text PRIMARY KEY,
    confluence_version integer NOT NULL,
    title text NOT NULL,
    owner_account_id text NOT NULL,
    module_patterns text[] NOT NULL,
    compiled_rules_json jsonb NOT NULL,
    raw_text_hash text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS preflight_contracts (
    contract_id uuid PRIMARY KEY,
    jira_issue_key text NOT NULL,
    epic_key text,
    resolved_adr_ids text[] NOT NULL,
    owner_map_json jsonb NOT NULL,
    governing_rules_json jsonb NOT NULL,
    contract_markdown text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS preflight_contracts_issue_created_idx
    ON preflight_contracts (jira_issue_key, created_at DESC);

ALTER TABLE verification_runs
    ADD COLUMN IF NOT EXISTS contract_id uuid REFERENCES preflight_contracts (contract_id);
