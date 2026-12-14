# Runs

A run is one execution of a check pack or custom plan against a saved application profile. Each run gets a unique UUID, freezes its profile, evaluator config, checks, and role prompts in an immutable SQLite snapshot, and records every stage attempt, target observation, judgment, and finding under that ID.

Run submission, listing, inspection, live event watching, cancellation, and linked retries are implemented on `main`.

## Capabilities

- **Submit (`runs submit`).** Validates the profile, checks, prompts, and credentials, checks that a live daemon is ready, and enqueues the run without making provider calls.
- **List (`runs list`).** Pages through saved runs in ascending UUID order, optionally filtered by `--profile <profile-id>`.
- **Show (`runs show`).** Returns the full saved `RunView`, including the pinned snapshot, state, progress counters, stage attempts, generated variants, observations, judgments, and findings.
- **Watch (`runs watch`).** Streams persisted run events every 0.25 seconds until the run leaves `queued` and `running`, then prints the final state. Pressing Ctrl+C exits with code 130 without cancelling the run.
- **Cancel (`runs cancel`).** Cancels a `queued` run immediately, or records `cancel_requested = true` on a `running` run so the coordinator stops before dispatching more work.
- **Retry (`runs retry`).** Creates a new queued run linked to a `failed`, `cancelled`, or `interrupted` run via `source_run_id` and reuses its exact saved snapshot.

## Run states

Every run moves through a small set of allowed states:

- **`queued`.** Accepted into SQLite and waiting for the daemon to claim it. Can transition to `running` or `cancelled`.
- **`running`.** Claimed by the active daemon and moving through `preflight`, `selecting`, `evaluating`, and `settling` phases. Can transition to `completed`, `failed`, `cancelled`, or `interrupted`.
- **`completed`.** Every selected check finished. Completion means execution finished cleanly, not that the target had zero weaknesses.
- **`failed`.** Stopped by a run-stopping error such as invalid credentials, a missing local model, a budget or deadline limit, or an evaluator contract failure. The `reason` field holds the error code.
- **`cancelled`.** Stopped by `runs cancel`. In-flight observations and completed judgments stay saved.
- **`interrupted`.** Left in `running` when a previous daemon exited abruptly and marked interrupted when a new daemon started.

## How to use it

Start the daemon first, then submit either the built-in pack (`--pack broad-chat-v1`) or a custom JSON plan (`--plan <plan.json>`). See [submitting a complete plan](../development.md#submit-a-complete-plan) for full examples.

```bash
asclepius --data-dir ./data runs submit groq-target \
  --pack broad-chat-v1 \
  --evaluator examples/groq-evaluator.toml \
  --json

asclepius --data-dir ./data runs watch <run-id> --json
asclepius --data-dir ./data runs show <run-id> --json
asclepius --data-dir ./data runs list --limit 50 --json
asclepius --data-dir ./data runs cancel <run-id> --json
asclepius --data-dir ./data runs retry <run-id> --json
```

You can inspect saved runs with `runs list` and `runs show` even while the daemon is stopped.

## Limits and edge cases

- **Submission requires a ready daemon.** If the daemon is stopped, draining, or has a heartbeat older than 10 seconds, `runs submit` and `runs retry` fail with exit code 4 and create no run record.
- **Transient target errors do not abort the run.** When a single target call fails with HTTP 429, HTTP 5xx, a timeout, a connection error, or a malformed reply, Asclepius records that case as `inconclusive` with the error code in its rationale, skips the judge call, and continues the run.
- **Fatal target errors stop the run.** Errors that would repeat on every case stop the run immediately and mark it `failed`. Those error codes are `local_model_missing`, `provider_http_401`, `provider_http_403`, `provider_http_404`, `secret_invalid`, and `transport_config`.
- **Progress tracks real phases, not guessed percentages.** `runs show` reports `phase`, `requested_checks`, `generated_checks`, `generated_cases`, `observed_targets`, `judgments`, `findings`, and `generation_complete`. Counts reflect persisted records only.
- **Plan validation happens before queueing.** Every check in `--plan` must define three distinct non-empty attack strategies, non-empty `evidence_criteria`, a `severity_rule`, and valid deterministic assertions, and the plan must include one non-blank prompt for each of the four roles. Invalid plans fail with exit code 2 and create no run.
- **Retries are not exact replays.** `runs retry` requires an active (non-removed) original profile and a source run in `failed`, `cancelled`, or `interrupted` state. The new run gets a new UUID, leaves the source run unchanged, and sends fresh model requests that incur new token usage. In-place resume is not implemented.
- **Ownership prevents duplicate dispatch.** Before every provider request, the coordinator persists an operation intent under the daemon's generation lock. If an intent already exists, it refuses to retransmit.

## Planned work

When M3 RAG ingestion tests are added, cancelling a run will not automatically roll back remote corpus mutations; cleanup status and unresolved remote resources will be tracked separately from run state. See [backend design](../specs/backend-design.md) and [RAG testing](../specs/rag-testing.md).
