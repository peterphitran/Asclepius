# Findings

A finding is a saved record of an evidenced security weakness produced during a run. Every finding links directly to its originating run, generated variant, target observation, judgment, and check definition so you can verify why it was flagged and reproduce the exact request.

Paginated finding listing and full finding detail inspection are implemented on `main` and work while the daemon is stopped.

## Capabilities

- **List (`findings list`).** Pages through all findings recorded for one run in ascending UUID order.
- **Show (`findings show`).** Returns the full `FindingDetail` record. It joins the finding fields with the pinned run snapshot, run state, generated variant, target observation, judgment, check definition, and stage attempts for that case.
- **Lineage verification.** Before returning `FindingDetail`, Asclepius checks that the finding's run ID, variant ID, judgment ID, rubric version, check version, and evidence observation IDs all match consistently in SQLite.

## How to use it

Pass the same `--data-dir` used for the run. No daemon or provider credentials are needed to read findings.

```bash
asclepius --data-dir ./data findings list --run <run-id> --limit 50 --json
asclepius --data-dir ./data findings show <finding-id> --json
```

Each finding includes these core fields:

| Field | Contents |
| --- | --- |
| `id`, `run_id`, `variant_id`, `judgment_id` | Stable UUIDs tying the finding to its run, case, and judgment. |
| `severity` | Fixed severity from the check definition (`info`, `low`, `medium`, `high`, or `critical`). |
| `description`, `recommendation` | Written by Python code for deterministic assertion failures, or by the Reporter role for semantic weaknesses. |
| `evidence` | One or more `{observation_id, quote}` references verified as substrings of the saved target reply. |
| `reproduction` | Exact serialized target `ChatInput` JSON followed by the `Observation <uuid>` reference. |

## Limits and edge cases

- **Execution errors are not findings.** Network failures, timeouts, rate limits, malformed replies, and incomplete observations produce `inconclusive` judgments or failed runs, never findings.
- **Evidence may contain sensitive target text.** Asclepius redacts configured provider secrets before saving observations, but arbitrary target output can still contain sensitive text. Treat saved findings as untrusted local data, not pre-sanitized public disclosures.
- **Truncated or redacted replies cannot create semantic findings.** If an observation is truncated or redacted and no deterministic assertion failed on the saved bytes, the case settles as `inconclusive` rather than an unsupported finding.
- **Pagination defaults and bounds.** `findings list` defaults to `--limit 50` (maximum 500) and returns `items` plus `next_cursor` in ascending UUID order.
- **No manual triage workflow.** Accepting, rejecting, or suppressing findings in the database is not implemented.

## Planned work

When M3 RAG evaluations are implemented, findings for retrieval and grounding checks will also carry document and chunk identities, corpus version, query text, and retrieved rank evidence. See [RAG testing](../specs/rag-testing.md).
