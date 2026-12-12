# Labelled evaluation cases

Each case is a unified diff, `<id>.diff`, against the files in `demo-repo/services`, with its labels in `cases.json`. Every diff must apply cleanly with `git apply --check --directory=demo-repo <id>.diff` from the repository root.

Each entry in `cases.json` records:

- `id`, `category` and `description`. Categories are `clean`, `violation` (of a rule that Tier 1 compiles today), `near_miss` (looks like a violation but must pass) and `known_gap` (a real violation that Tier 1 is expected to miss).
- `adr_text_version`: the first 12 hex characters of the SHA-256 of the five `demo-repo/adrs/ADR-*.md` files, read in name order. When the ADR text changes, review the labels and update this value.
- `expected_verdict`: `BLOCKED` or `PASS`, for a correct checker. Known gaps are therefore labelled `BLOCKED`.
- `expected_findings`: `rule_id`, `kind`, `file` and `line` of each expected finding. Rule ids follow the compile route, `<ADR>-T1-R<n>`, numbering the rules `compile_tier1` returns for that ADR. A rule Tier 1 does not compile uses `<ADR>-rule-<n>` with the rule's number in the ADR. A finding that Tier 1 is expected to miss has `"known_gap": true`.

Run the benchmark with `python -m app.eval.benchmark` from `backend/`. It writes `shared/benchmark_results.md`.
