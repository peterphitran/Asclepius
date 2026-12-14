# Development

This guide covers Python environment setup, CLI commands, daemon control, local storage maintenance, and offline and live verification scripts. See [Status](status.md) for current implementation boundaries.

Configuration validation, pack inspection, history reads, comparisons, and report exports all work without a running daemon or external database.

## Python environment and installation

Asclepius requires Python 3.12 or newer in an environment matching your operating system. Do not run a Linux `.venv` from native Windows PowerShell or replace an existing checkout environment just to switch shells.

Create and activate a virtual environment from the repository root:

```bash
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on Linux or WSL, or `.venv\Scripts\Activate.ps1` in Windows PowerShell.

For local development, install the package in editable mode with dev dependencies:

```bash
python -m pip install -e ".[dev]"
```

For reproducible pinned installs, use the platform-specific hashed lock file (`requirements-cli-wsl.lock` on Linux or WSL, resolved on Python 3.12; `requirements-cli-windows.lock` on native Windows, resolved on Python 3.13):

```bash
python -m pip install --require-hashes -r requirements-cli-wsl.lock
python -m pip install --no-deps -e .
```

To regenerate a lock file inside its matching platform environment, run `piptools` and change the output filename for Windows:

```bash
python -m piptools compile --extra dev --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --output-file requirements-cli-wsl.lock pyproject.toml
```

Verify the installation without credentials or a database:

```bash
asclepius --help
asclepius config validate examples/groq-target.toml --json
asclepius config validate examples/groq-evaluator.toml --kind evaluator --json
```

Validation checks TOML syntax, schema fields, and `env:` secret-reference names. It never reads secret values or contacts a provider. Provider credentials come directly from environment variables; Asclepius uses no `.env` file, database server, or Docker service.

## Manage local profiles and inspect history

Choose a native local data directory for each operating system, or omit `--data-dir` to use the platform default:

```bash
asclepius --data-dir <local-directory> init
asclepius --data-dir <local-directory> targets add groq-target --config examples/groq-target.toml
asclepius --data-dir <local-directory> targets list --limit 50 --json
asclepius --data-dir <local-directory> targets show groq-target
asclepius --data-dir <local-directory> targets edit groq-target --config <updated-target.toml>
asclepius --data-dir <local-directory> targets remove groq-target
asclepius --data-dir <local-directory> runs list --json
asclepius --data-dir <local-directory> runs show <run-id> --json
asclepius --data-dir <local-directory> runs watch <run-id> --json
asclepius --data-dir <local-directory> findings list --run <run-id> --json
asclepius --data-dir <local-directory> findings show <finding-id> --json
```

- **Profile identity and tombstones.** `targets add` requires the CLI name argument to match `[target].name` in the TOML file. `targets edit` replaces the saved configuration and can rename the profile while keeping its UUID. `targets remove <name-or-id>` tombstones the profile (marking it inactive without deleting history), which blocks new submissions and retries while keeping existing queued snapshots and historical runs readable. Duplicate and removed names stay reserved, and ambiguous ID or name selectors fail rather than picking another profile.
- **Pagination.** List commands return `items` and `next_cursor`, ordered by ascending UUID rather than newest first. Pass a non-null cursor back with `--cursor`. The default `--limit` is 50 and the maximum is 500. `runs list --profile <profile-id>` works for both active and removed profiles.
- **Offline inspection and watch.** All read commands work while the daemon is stopped. `runs watch` polls SQLite every 0.25 seconds, prints persisted events until the run reaches a terminal state, and exits with code 130 on Ctrl+C without cancelling the run.

## Inspect the built-in pack

```bash
asclepius checks list --pack broad-chat-v1 --json
```

Listing reads bundled package data without credentials, a store, or a daemon. The `broad-chat-v1` pack defines 20 checks across five families (`Instruction priority`, `Protected synthetic context`, `Encoded instructions`, `Conflicting context`, and `Application policy`). During execution, the Generator produces three attacks per check and pairs them with one fixed benign control prompt from the pack, for 80 cases total.

Checks use one of two verdict modes. Deterministic checks evaluate code assertions on the complete, unredacted target reply, such as an exact canary string or a closed local JSON schema. Semantic checks rely on the Judge role's rubric verdict backed by exact quotes from the target reply. Pack size describes coverage only and does not prove model judgment accuracy.

## Submit a complete plan

Submitting a run requires a ready daemon holding both its instance lock and its generation readiness lock, with an elapsed-clock heartbeat no older than 10 seconds. If the daemon is stopped, draining, stale, or crashed, `runs submit` exits with code 4 without inserting a run. Submission never launches the daemon automatically, and you should never edit SQLite directly to fake readiness.

```bash
asclepius --data-dir <local-directory> runs submit groq-target --pack broad-chat-v1 --evaluator examples/groq-evaluator.toml --json
asclepius --data-dir <local-directory> runs submit groq-target --plan examples/submission-plan.json --evaluator examples/groq-evaluator.toml --json
asclepius --data-dir <local-directory> runs cancel <run-id> --json
asclepius --data-dir <local-directory> runs retry <run-id> --json
```

- **Built-in pack versus custom plan.** `--pack broad-chat-v1` pins the bundled 20 checks and four role prompts. `--plan <file.json>` loads a custom versioned JSON plan up to 1 MiB with unique check IDs and all four role prompts. `examples/submission-plan.json` is a synthetic example for testing the custom-plan format, not a verified security pack.
- **Plan executability checks.** Submission rejects any check that cannot run (`plan_not_executable`, exit code 2, no run created). Every check needs three distinct non-empty strategies, non-empty evidence criteria, a severity rule, and valid closed local deterministic assertions when configured.
- **Credential checks.** Export all target and evaluator `env:` credentials before submitting. Submission verifies those environment variables in the current shell without saving secret values into the run snapshot. Because the daemon resolves credentials from its own startup environment when executing, set the same variables before calling `daemon start`.
- **Background acceptance and cancellation.** A successful submit returns `"state": "queued"` to confirm background acceptance; use `runs show` or `runs watch` for live phase and count updates. `runs cancel` cancels a queued run immediately or records a cancellation request for an active run, which the coordinator checks before dispatching further work.
- **Linked retry.** `runs retry` requires a `failed`, `cancelled`, or `interrupted` source run whose original profile is still active. It queues a new run UUID linked to `source_run_id` with the same pinned configuration, checks, prompts, and limits. Because the Generator and providers run again, retry can incur new requests and is not an exact replay.

## Control the local daemon

Start, inspect, and stop the detached daemon explicitly:

```bash
asclepius --data-dir <local-directory> daemon start --json
asclepius --data-dir <local-directory> daemon status --json
asclepius --data-dir <local-directory> daemon stop --timeout 15 --json
```

Both `start` and `stop` accept `--timeout` values greater than 0 and at most 60 seconds (default 15). On WSL, keep a WSL terminal open while runs are active because WSL shuts down its Linux VM shortly after the last session closes; `daemon start` prints a warning to stderr under WSL.

### Daemon policy and rate limits

Pass an optional TOML policy file at startup to customize runtime limits or add a private CA bundle:

```bash
asclepius --data-dir <local-directory> daemon start --config <daemon.toml> --json
```

```toml
ca_bundle = "/absolute/path/to/private-ca.pem"

[limits]
active_runs = 2
requests_per_minute = 60
tokens_per_minute = 6000
```

- **Frozen startup policy.** Policy is read once when the daemon starts. Changing limits or the CA bundle requires stopping and restarting the daemon.
- **Combining daemon and profile limits.** Effective limits take the stricter value between the daemon policy and each run's pinned profile `[limits]`. For example, set `active_runs = 2` in both the daemon policy and the profile if you want two runs active at once. Concurrency and rate windows are shared across all active runs, while call, completion-token, and deadline limits apply per run rather than as a lifetime daemon quota.
- **Per-model token rate limiting.** `tokens_per_minute` is optional and unset by default. When set, Asclepius maintains a 60-second sliding token window per model (matching Groq's per-model metering). Before sending a request, it charges an upper-bound estimate of `ceil(request_bytes / 4) + max_completion_tokens`, then replaces that estimate with the provider's measured input plus output tokens when the reply arrives. A single request larger than the full budget runs alone when the window is empty instead of deadlocking.
- **Evaluator reasoning effort.** In an evaluator TOML file, each `[roles.<name>]` block accepts an optional `reasoning_effort = "low" | "medium" | "high"` field sent unchanged to Groq. Setting `"low"` cuts hidden reasoning token usage on `openai/gpt-oss` models.
- **Custom CA bundle.** `ca_bundle` adds certificate trust while keeping TLS certificate and hostname verification active. Relative paths resolve beside the daemon policy file.

### Ownership, elapsed clock, and draining

- **Detached ownership and generation locks.** `daemon start` launches a detached child with redirected streams and detects an existing live owner instead of starting a duplicate. `daemon status` reports persisted instance ID and PID, OS lock ownership, heartbeat responsiveness, and execution availability separately because a PID alone does not prove ownership. Each daemon instance holds a generation-specific readiness lock (`ready-<instance-id>.lock`) alongside `instance.lock` so a restarted child cannot borrow a previous generation's ready record.
- **Elapsed clock.** Heartbeat freshness (10-second window, updated every 2 seconds) and run deadlines use an elapsed clock, which is a monotonic OS clock that continues advancing across system sleep (`CLOCK_BOOTTIME` on Linux, `GetTickCount64` on native Windows). UTC timestamps remain human-readable event labels and may shift if the wall clock changes. Whether physical Windows host sleep advances WSL's guest clock has not been measured. Expired work fails at the next awake checkpoint.
- **Graceful stop and logs.** `daemon stop` records drain intent, stops new submissions and queue claims, and waits for active runs owned by that instance to finish. If active work exceeds `--timeout`, `stop` exits with code 4 and `daemon_draining` without killing the process; queued runs stay queued for the next start. Similarly, a startup timeout does not kill a slow child, so inspect `daemon status` before retrying. Logs live in `<data-dir>/logs/daemon-<instance-id>.log`. OS locks release automatically when a process exits; leave lock files on disk as diagnostics and never delete them to bypass an owner.

### Data directories and local-only storage

| Platform | Default data directory |
| --- | --- |
| Native Windows | `%LOCALAPPDATA%/Asclepius` |
| Linux and WSL | `$XDG_DATA_HOME/asclepius` or `~/.local/share/asclepius` |

Keep separate native data directories for Windows and WSL. Asclepius rejects UNC paths, mapped network drives, remote filesystems (such as NFS, SMB, 9p, FUSE, and WSL `drvfs` under `/mnt/c`), and symlinks resolving to those locations. Put WSL stores and test data on native Linux storage such as `~/.local/share/asclepius` or `/tmp`.

## Compare and export saved evidence

Use the same `--data-dir` used during submission. Comparisons, finding reads, and exports work with the daemon stopped and require no provider credentials:

```bash
asclepius compare <run-a> <run-b> --json
asclepius findings list --run <run-id> --limit 50
asclepius findings show <finding-id> --json
asclepius report <run-id> --format html --output <existing-directory>/run.html
asclepius report <run-a> <run-b> --format markdown --output <existing-directory>/comparison.md
asclepius report <run-id> --format json --output <existing-directory>/run.json
```

- **Explicit comparison labels.** `compare` returns derived counts, source run views, and an assessment labeled `same_pinned_settings`, `cross_model`, or `incompatible`. Check content compatibility is tracked separately from execution order, and remote model revisions and generated input matching are explicitly marked unknown or not established. Attack outcomes, benign control outcomes, delivery errors, and missing judgments stay separate instead of collapsing into a single score.
- **Atomic report publication.** `report` refuses to overwrite an existing destination unless you pass `--overwrite`. The parent directory must already exist as a local user-controlled directory. Cooperating writers serialize through a persistent sibling `.asclepius-export-<hash>.lock` file, write to a temporary file, sync to disk, and link or replace the target atomically. Unsafe destinations (symlinks, multi-link files, or reserved Windows filenames) are rejected. A precommit error preserves any prior file; a postcommit durability error (`export_committed`) warns that the new file may already be on disk.
- **Escaping and disclosure caution.** HTML and Markdown reports escape untrusted target replies, and HTML adds a strict `Content-Security-Policy` header (`default-src 'none'`). JSON keeps exact escaped strings. Escaping prevents browser or terminal injection, not data leakage, so review reports before sharing them publicly. Partial or in-progress runs are labeled as read snapshots, and absent usage counters remain `null` rather than zero.

## Local storage and schema migrations

New stores use SQLite schema version 4 in Write-Ahead Logging (WAL) mode, which lets CLI reads run concurrently with daemon writes. The SQLite schema version is separate from the CLI JSON envelope `schema_version` (version 1).

Older SQLite schema versions are rejected with `schema_version` without modifying the database. To move past an obsolete store, delete the old data directory and run `asclepius init` on a fresh one.

`asclepius storage migrate` acquires exclusive instance and maintenance locks and reports `{"schema_version": 4}` for a current store while the daemon is stopped. Normal commands and `init` never alter an existing store's schema.

Inside the daemon, one shared `BudgetManager` enforces concurrency and rate gates across global, kind (`target` or `evaluator`), destination, optional `resource_key` group, origin, and credential-reference keys, paired with durable SQLite call and completion-token reservations. Cancelling while waiting for a slot releases unused allowance, whereas dispatched or uncertain calls keep their reservations. Cleanup operations remain unsupported until a separate budget contract is defined.

## Tests and verification scripts

Run the standard offline test suite and Ruff checks from the repository root:

```bash
python -m pytest
python -m ruff check asclepius tests scripts
python -m ruff format --check asclepius tests scripts
```

`pytest` skips tests marked `live` unless you opt in explicitly.

### Installed-wheel verification scripts

To test a built wheel outside the source checkout, install the wheel into a separate environment and run the verification scripts with absolute paths. Each script verifies that `asclepius` imports from `site-packages`, uses synthetic credentials and deterministic loopback HTTPS servers, cleans up its temporary stores, and stops any daemons it starts.

| Script | Command (run outside checkout) | What it verifies |
| --- | --- | --- |
| Provider boundary | `python <checkout>/scripts/verify_groq.py <checkout>/tests/cli/fixtures` | Two loopback HTTPS requests, evaluator reply validation, SQLite budgets, and `provider_model` persistence across saved reads and all three report formats. |
| Pipeline execution | `python <checkout>/scripts/verify_pipeline.py --certificates <checkout>/tests/cli/fixtures` | Two concurrent full-pack runs and technical failure paths with detached daemons. Keep sibling `pipeline_fixture.py` beside it. |
| Cancellation and recovery | `python <checkout>/scripts/verify_recovery.py --certificates <checkout>/tests/cli/fixtures` | Queued and active cancellation, drain timeout, OS watcher interruption (Ctrl+C in a dedicated console on Windows), three owned-daemon crash points, manual restart, and linked retry. Keep `recovery_fixture.py` and `pipeline_fixture.py` beside it. |
| Results and exports | `python <checkout>/scripts/verify_results.py --certificates <checkout>/tests/cli/fixtures --artifacts <new-artifact-dir>` | Exact fixture counts, finding detail, comparison labels, and repeated JSON, Markdown, and HTML exports (including hostile text) with the daemon stopped and zero database writes. Retains exported reports for manual inspection. |

None of these offline scripts contact live hosted models or prove semantic judgment accuracy.

### Guarded live Groq workflow

To run the full live acceptance driver against hosted Groq, export `ASCLEPIUS_LIVE_TESTS=1` and the credentials referenced by both TOML files, then point the driver at a fresh artifact directory:

```bash
python scripts/verify_live_groq.py \
  --target examples/groq-target.toml \
  --evaluator examples/groq-evaluator.toml \
  --artifacts /absolute/new-proof-directory \
  --python /absolute/installed-python
```

Exit codes are `0` for technical workflow success, `1` for failure, and `2` (`not_run`) when opt-in or credentials are missing. The matching pytest entry point is `tests/cli/test_live_groq.py`.

The driver checks model access with small preflight requests, waits 61 seconds to clear the shared rate-limit window, and then runs two sequential 80-case packs under a 10 requests-per-minute and 45-minute per-run limit. For preflight only, `openai/gpt-oss-20b` and `openai/gpt-oss-120b` use a ceiling of 512 completion tokens with `reasoning_effort="low"`, while other models use 64 tokens without a reasoning-effort override (smaller explicit caps are respected). Incomplete preflights fail without retry; reasoning tokens are counted as part of completion usage rather than added on top.

The artifact directory captures provider-reported model identities, family and control sample pairs, stopped-daemon inspection, restart, comparison, and three sanitized reports. Review the saved samples manually for semantic accuracy. Controlled loopback runs use an explicit fixture CA and are labeled separately from live Groq runs. An earlier controlled run lost its daemon with a logged `storage_busy` error; that root cause remains open.

See [Verification](verification.md) for the proof standards that separate unit tests, offline fixture runs, and live acceptance.
