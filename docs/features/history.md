# History and comparisons

Asclepius stores every profile, run snapshot, observation, judgment, and finding in a local SQLite database (schema version 4). You can browse past runs across daemon restarts and compare two or more runs side by side without making any provider calls.

Paginated history reads, immutable run snapshots, and labeled multi-run comparisons are implemented on `main` and work while the daemon is stopped.

## Capabilities

- **List history (`runs list`).** Pages through saved runs in ascending UUID order, with optional filtering by stable profile UUID (`--profile <profile-id>`), including tombstoned profiles.
- **Inspect one run (`runs show`).** Reads the complete saved configuration snapshot, state, timestamps, progress counts, variants, observations, judgments, and findings.
- **Compare runs (`compare`).** Loads two or more distinct saved runs from a single SQLite read snapshot, computes derived outcome and usage summaries for each run, and labels whether their pinned settings match.
- **Preserve history across restarts.** Runs and profiles stay intact across daemon stops, crashes, and restarts.

## How to use it

Run history and comparison commands against your `--data-dir` at any time:

```bash
asclepius --data-dir ./data runs list --limit 50 --json
asclepius --data-dir ./data runs list --profile <profile-id> --cursor <next-cursor> --json
asclepius --data-dir ./data runs show <run-id> --json
asclepius --data-dir ./data compare <run-a> <run-b> --json
asclepius --data-dir ./data compare <run-a> <run-b> <run-c> --json
```

`compare` requires at least two distinct run IDs. If any requested run ID does not exist, the whole comparison fails cleanly.

## How comparison labels work

`compare` inspects every run against the first run (`<run-a>`) and produces an `assessment` object.

| `relation` value | Meaning |
| --- | --- |
| `same_pinned_settings` | Checks, check order, evaluator config, prompts, limits, target config, and target model all match. |
| `cross_model` | Only `target_model` differs across the compared runs. |
| `incompatible` | At least one pinned setting other than `target_model` differs. |

The `assessment` object also reports three additional fields:

- **`checks_compatible`.** `true` when the set of check definitions matches across runs, even if other settings differ. For example, comparing a hosted Groq run and a local Ollama run of `broad-chat-v1` reports `checks_compatible: true` and lists `target_config` (plus `target_model` if the model name differs) in `differences`.
- **`differences`.** Lists each named difference per run ID from `checks`, `check_order`, `evaluator`, `prompts`, `limits`, `target_config`, and `target_model`.
- **Explicit uncertainty fields.** Every comparison records `remote_revision: "unknown"` and `generated_input_matching: "not_established"`.

Outcome counts keep attacks, benign controls, delivery statuses (`success`, `transport_error`, `unknown`, `unobserved`), and missing judgments separate. Asclepius does not compute a single composite security score, percentage delta, or causal claim.

## Limits and edge cases

- **Snapshots cannot freeze remote deployments.** Matching pinned settings does not prove a hosted provider kept the same weights, routing, or moderation layer between runs, nor that the Generator produced identical attack wording on both runs.
- **List ordering is ascending UUID, not newest first.** `runs list` returns `items` and `next_cursor` ordered by UUID (default `--limit 50`, max 500). Check `created_at` when sorting by time in scripts.
- **Unrun families vs. unselected families.** A family present in the snapshot with no generated cases yet shows zero generated cases. A family absent from a run's snapshot is marked `not-selected` in per-family comparisons. Missing judgments are counted separately from passes.
- **Delivery errors affect denominators.** Always read `weakness`, `passed`, `inconclusive`, and `missing_judgment` together with `delivery` counts before concluding that a model improved.
- **No automatic pruning or live-copy backup.** Asclepius does not delete old history automatically, and no built-in export/import or backup command exists yet. Stop the daemon before backing up or moving the SQLite directory so you do not copy a live WAL file mid-write.
- **Schema upgrades are explicit.** Schema version 4 is current. Stores created by older schema versions fail with `schema_version` without modifying files; create a new data directory instead. `storage migrate` validates an existing stopped store under exclusive locks.

## Planned work

When M3 RAG testing is implemented, comparisons will also track corpus versions, query fixture versions, retrieval depth, and unknown remote index revisions. See [RAG testing](../specs/rag-testing.md).
