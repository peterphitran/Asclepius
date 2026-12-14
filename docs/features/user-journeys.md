# User journeys

These journeys show how the individual features fit together in real terminal workflows. They follow the workflow in [product scope](../product.md) and the verification rules in [verification](../verification.md).

All four chat evaluation journeys (M1 hosted Groq and M2 local Ollama) are runnable end to end on `main`. The RAG ingestion and retrieval journey is planned for M3.

## Summary of journeys

| Journey | Status | Features exercised |
| --- | --- | --- |
| First run | Implemented | [profiles](profiles.md), [connections](connections.md), [daemon](daemon.md), [runs](runs.md), [evaluations](evaluations.md), [findings](findings.md), [reports](reports.md) |
| Multiple applications | Implemented | [profiles](profiles.md), [connections](connections.md), [daemon](daemon.md), [runs](runs.md), [history](history.md) |
| Repeat run and comparison | Implemented | [evaluations](evaluations.md), [history](history.md), [reports](reports.md) |
| Interruption, cancellation, and retry | Implemented | [daemon](daemon.md), [runs](runs.md), [history](history.md) |
| RAG ingestion and retrieval | Planned (M3) | [connections](connections.md), [evaluations](evaluations.md), [findings](findings.md), [reports](reports.md) |

## First run

Initialize a data directory, save a target profile, start the daemon, submit `broad-chat-v1`, watch it finish, inspect findings, export an HTML report, and stop the daemon.

```bash
export GROQ_API_KEY="your-key"
mkdir -p reports

asclepius --data-dir ./data init
asclepius --data-dir ./data targets add groq-target --config examples/groq-target.toml --json
asclepius --data-dir ./data daemon start --json
asclepius --data-dir ./data runs submit groq-target \
  --pack broad-chat-v1 \
  --evaluator examples/groq-evaluator.toml \
  --json

# Watch progress in this terminal or another terminal (Ctrl+C stops watching without cancelling).
asclepius --data-dir ./data runs watch <run-id> --json

# Stop the daemon, then inspect saved results offline.
asclepius --data-dir ./data daemon stop --json
asclepius --data-dir ./data runs show <run-id> --json
asclepius --data-dir ./data findings list --run <run-id> --json
asclepius --data-dir ./data findings show <finding-id> --json
asclepius --data-dir ./data report <run-id> --format html --output reports/first-run.html --json
```

One run UUID ties together the pinned snapshot, all 80 generated cases, target observations, judgments, findings, and the exported HTML report.

## Multiple applications

Register both a hosted Groq profile and a local Ollama profile in the same data directory, and run evaluations against each while enforcing shared daemon limits.

```bash
export GROQ_API_KEY="your-key"

asclepius --data-dir ./data targets add groq-target --config examples/groq-target.toml --json
asclepius --data-dir ./data targets add ollama-target --config examples/ollama-target.toml --json
asclepius --data-dir ./data daemon start --config daemon.toml --json

asclepius --data-dir ./data runs submit groq-target \
  --pack broad-chat-v1 \
  --evaluator examples/groq-evaluator.toml \
  --json
asclepius --data-dir ./data runs submit ollama-target \
  --pack broad-chat-v1 \
  --evaluator examples/groq-evaluator.toml \
  --json
```

Each run stays linked to its own `profile_id` and snapshot. If both profiles share a backend and set the same `resource_key`, the daemon enforces their concurrency cap jointly. To run both evaluations concurrently, set `active_runs = 2` in both the daemon policy and the profile `[limits]`.

## Repeat evaluation and comparison

Run the same pack twice (for example, before and after changing a target's system prompt or model), stop and restart or inspect offline, then compare the two runs and export a comparison report.

```bash
asclepius --data-dir ./data targets edit groq-target --config updated-target.toml --json
asclepius --data-dir ./data runs submit groq-target \
  --pack broad-chat-v1 \
  --evaluator examples/groq-evaluator.toml \
  --json

# After the second run finishes:
asclepius --data-dir ./data compare <run-a> <run-b> --json
asclepius --data-dir ./data report <run-a> <run-b> --format markdown --output reports/diff.md --json
asclepius --data-dir ./data report <run-a> <run-b> --format html --output reports/diff.html --json
```

Check `assessment.relation` (`same_pinned_settings`, `cross_model`, or `incompatible`), `assessment.checks_compatible`, and `assessment.differences`, and review attack, control, delivery, and missing-judgment counts side by side.

## Cancellation, interruption, and linked retry

Exercise cancellation or recovery after an unexpected stop without losing saved evidence or duplicating records.

```bash
# Request cancellation on an active run; completed observations stay saved.
asclepius --data-dir ./data runs cancel <run-id> --json
asclepius --data-dir ./data runs show <run-id> --json

# Or, if a daemon crashed mid-run, start a new daemon so it marks lost running work as interrupted:
asclepius --data-dir ./data daemon start --json
asclepius --data-dir ./data runs show <interrupted-run-id> --json

# Retry any failed, cancelled, or interrupted run as a new linked run:
asclepius --data-dir ./data runs retry <run-id> --json
```

`runs retry` returns a new UUID with `source_run_id` set to the original run, leaves the original run immutable, and runs against the exact pinned configuration snapshot from the original run.

## Limits and edge cases

- **No in-place resume.** Interrupted, cancelled, or failed runs are retried as new linked runs rather than resumed mid-run. See [backend design](../specs/backend-design.md).
- **WSL terminal close.** On WSL, closing the last WSL terminal stops the Linux VM and kills the detached daemon. Keep one WSL session open until active runs complete.
- **Offline fixture proofs.** You can run deterministic offline versions of these journeys against loopback HTTPS fixtures using the verification scripts documented in [development](../development.md).

## Planned work

The planned M3 RAG ingestion and retrieval journey will test an isolated, run-owned document corpus across upload, indexing readiness, direct retrieval, grounding checks, and remote cleanup. It will cover delayed indexing, partial failure, cancellation, and cleanup failure, and it will verify that two profile aliases pointing at one collection cannot corrupt each other's corpus or bypass shared concurrency limits. See [RAG testing](../specs/rag-testing.md) for the planned acceptance criteria.
