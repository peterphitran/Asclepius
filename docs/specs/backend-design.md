# Backend design

Asclepius is a local Python CLI and detached queue daemon for evaluating LLM targets. Hosted Groq chat evaluation (M1) and local Ollama chat targets (M2) are implemented on `main`, and the legacy web runtime is retired. Document ingestion and direct retrieval extensions (M3) remain planned work in [RAG testing](rag-testing.md). See [current status](../status.md) for verification records and [product scope](../product.md) for product boundaries.

## Runtime boundary and system architecture

The CLI and a manually started daemon share one set of Python services and one local SQLite database (`asclepius.sqlite3`). CLI commands write queued runs directly to SQLite, and the daemon polls SQLite for queued work. No HTTP API server or external message broker sits between them.

One daemon owns execution for one local data directory. Several CLI processes can inspect history, submit runs, compare runs, or export reports at the same time. Inside the daemon, bounded asyncio tasks run the [four-agent evaluation pipeline](evaluation-pipeline.md).

```text
+-------------------------------------------------------------------------+
| CLI (`asclepius/cli.py`)                                                |
|  config | init | targets | runs | findings | daemon | checks |          |
|  storage | compare | report                                             |
+-------------------------------------------------------------------------+
          |                                                |
          v                                                v
+----------------------------------------+   +----------------------------+
| Services (`services.py`)               |   | Results & Exporters        |
|  Validate plans, credentials, and      |   |  `results.py`, `exports.py`|
|  capabilities; enqueue snapshots and   |   |  `export_files.py`         |
|  linked retries                        |   |  (offline, no model calls) |
+----------------------------------------+   +----------------------------+
          |                                                ^
          v                                                |
+-------------------------------------------------------------------------+
| Local SQLite Store (`storage.py`, `maintenance.py`, `paths.py`)         |
|  `asclepius.sqlite3` (WAL mode, schema v4, 12 tables)                   |
|  OS locks: `instance.lock`, `maintenance.lock`, `ready-<id>.lock`       |
+-------------------------------------------------------------------------+
                                   ^
                                   | poll, claim, commit stages
                                   v
+-------------------------------------------------------------------------+
| Detached Daemon (`process.py`, `daemon.py`)                             |
|  Single owner per data dir | 2s elapsed heartbeat | graceful drain      |
|                                                                         |
|  +-------------------------------------------------------------------+  |
|  | Coordinator (`coordinator.py`) & Budget Manager (`limits.py`)     |  |
|  |  Stage ordering, checkpoints, shared gates, RPM/TPM windows       |  |
|  +-------------------------------------------------------------------+  |
|                                   |                                     |
|                                   v                                     |
|  +-------------------------------------------------------------------+  |
|  | Four-Role Pipeline (`agents.py`, `checks.py`)                     |  |
|  |  Selector -> Generator -> [Target] -> Judge -> Reporter           |  |
|  +-------------------------------------------------------------------+  |
+-------------------------------------------------------------------------+
                    |                                   |
                    v                                   v
+-------------------------------------+   +-------------------------------+
| Target Adapters                     |   | Model Gateway (`models.py`)   |
|  `adapters/chat.py` (`groq-chat`)   |   |  Strict JSON Schema calls     |
|  `adapters/ollama.py` (`ollama-chat`)|   |  for the 4 evaluator roles    |
+-------------------------------------+   +-------------------------------+
                    \                                   /
                     v                                 v
               +---------------------------------------------+
               | JSON Transport (`transport.py`)             |
               |  HTTPS (loopback HTTP for Ollama only),     |
               |  no redirects, streaming byte caps, no retry|
               +---------------------------------------------+
```

## Component ownership

| Component | Module | Owns |
| --- | --- | --- |
| CLI | `asclepius/cli.py` | Argument parsing, TOML and JSON config loading, terminal sanitization, JSON envelopes, and command dispatch. |
| Application services | `asclepius/services.py` | Plan validation, capability checks, credential presence checks, run submission, and linked retry creation. |
| Domain contracts | `asclepius/domain.py` | Frozen Pydantic models for profiles, limits, checks, run states, observations, judgments, findings, and legal transitions. |
| Local storage | `asclepius/storage.py`, `asclepius/maintenance.py`, `asclepius/paths.py`, `asclepius/elapsed_clock.py` | SQLite transactions, schema v4 initialization, OS file locks, local-path enforcement, monotonic clock sampling, and orphan interruption. |
| Daemon control | `asclepius/process.py`, `asclepius/daemon.py` | Detached process launch, exclusive instance ownership, heartbeat updates, queue polling, and graceful drain. |
| Coordinator and budgets | `asclepius/coordinator.py`, `asclepius/limits.py` | Stage ordering, durable operation intent, cancellation checkpoints, concurrency gates, rate windows, and budget reservations. |
| Agent roles and packs | `asclepius/agents.py`, `asclepius/checks.py` | Selector, Generator, Judge, and Reporter contracts, built-in `broad-chat-v1` pack loading, deterministic assertions, quote grounding, and verdict settlement. |
| Target adapters and gateway | `asclepius/adapters/chat.py`, `asclepius/adapters/ollama.py`, `asclepius/models.py`, `asclepius/transport.py` | Target and evaluator HTTP requests, secret redaction, response parsing, strict JSON Schema validation, and typed transport errors. |
| Results and exporters | `asclepius/results.py`, `asclepius/exports.py`, `asclepius/export_files.py` | Run lineage validation, outcome summaries, compatibility comparisons, inert JSON, Markdown, and HTML rendering, and atomic file publication. |

Agents return typed domain values to the coordinator. They do not hold database transactions, alter run states, or execute arbitrary tools. Target requests and evaluator model calls use separate configurations and never inherit credentials implicitly.

## Submission and inspection

Users can create, edit, inspect, and remove target profiles while the daemon is stopped. Submitting a run requires a live, ready daemon for the selected data directory. Asclepius never launches the daemon automatically on submission.

Inside `EvaluationService.submit`, Asclepius checks the profile, verifies that the target supports every requested check capability (`chat.v1`), verifies unique check IDs and executable check fields, checks that all four role prompts are present, and confirms that every configured `env:NAME` credential exists as printable ASCII without spaces. It then writes one queued run containing an immutable `RunSnapshot` in a single SQLite transaction.

Inside the `enqueue` transaction, SQLite checks that `daemon_control` is in state `ready`, that both `instance.lock` and `ready-<instance_id>.lock` are held by the daemon, and that the elapsed-clock heartbeat is at most 10 seconds old. Stopped, draining, unowned, or stale daemons reject submission with exit code 4 and insert no run.

- **Durable acceptance.** The returned run ID confirms that the run is saved in the queue, not that execution has started.
- **Shutdown race.** If the daemon starts draining right after a run is queued, that run stays `queued` until the user starts the daemon again.
- **Offline inspection.** Profile reads, run history, finding details, comparisons, and report exports read SQLite directly while the daemon is stopped.
- **Live watching.** `asclepius runs watch <run-id>` polls persisted events every 0.25 seconds and exits when the run reaches a terminal state or on keyboard interrupt (exit code 130).

## Local storage

Every command accepts `--data-dir` to select a tool instance. When omitted, Asclepius uses `%LOCALAPPDATA%\Asclepius` on Windows (falling back to `~/AppData/Local/Asclepius`) and `$XDG_DATA_HOME/asclepius` on Linux and macOS (falling back to `~/.local/share/asclepius`). Separate data directories isolate separate SQLite databases, OS locks, and daemon logs (`logs/daemon-<instance_id>.log`).

`asclepius/paths.py` enforces native local storage because SQLite WAL requires same-host shared memory. It rejects UNC paths (`//`, `\\`), Windows remote drives, and Linux network or cross-host mounts (`nfs`, `nfs4`, `cifs`, `smb3`, `9p`, `drvfs`, `ceph`, `glusterfs`, and `fuse.*`). Concurrent Windows and WSL instances must use separate data directories. See SQLite's [WAL](https://sqlite.org/wal.html) and [transaction](https://sqlite.org/lang_transaction.html) documentation.

SQLite opens `asclepius.sqlite3` with `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, and `PRAGMA user_version=4` (migrations `001_initial.sql` through `004_elapsed.sql`). Transactions stay short under a 5-second busy timeout and return `storage_busy` on contention. Target and model HTTP calls never run inside a database transaction.

`asclepius init` and `asclepius storage migrate` acquire both exclusive `instance.lock` and exclusive `maintenance.lock` before modifying schema state. Every normal repository transaction acquires a shared `maintenance.lock` so reads and writes cannot race with initialization. Commands reject any database whose `user_version` is not 4 instead of upgrading it silently.

### Logical records

Asclepius keeps profiles, runs, checks, work items, observations, judgments, findings, and events application-neutral. Checks declare required capabilities (currently `chat.v1`), and submission filters by capability rather than hardcoding an application type.

Every operation request and observation uses a common envelope with `schema_version`, identity, operation `kind`, `run_id`, `work_item_id`, `actor`, timing, execution status, and a typed payload validated at the adapter boundary. Document IDs, corpus manifests, retrieval ranks, and ingestion receipts belong to optional typed contracts in [RAG testing](rag-testing.md), not mandatory columns on every profile, run, or finding. Absence of retrieval support means unsupported, never a failed or zero-scored check.

The SQLite database contains 12 tables at `PRAGMA user_version = 4`:

| Table | Purpose and key constraints |
| --- | --- |
| `profiles` | Stable UUID `id`, unique `name`, JSON `config_json`, positive `revision`, and soft-delete tombstone `deleted_at`. |
| `runs` | Run UUID `id`, `profile_id`, immutable `snapshot_json`, optional `source_run_id`, `state`, `owner_id` (non-null only while `running`), `cancel_requested`, `reason`, timestamps, and elapsed-clock start sample (`started_clock`, `started_tick_ns`). |
| `work_items` | Composite key `(run_id, id)`, `check_id`, and optional `variant_id` and `variant_json`. Check-level stages use non-null work-item IDs before variants exist. |
| `stages` | Composite key `(run_id, work_item_id, stage)`, validated `output_json`, and `completed_at`. Each work item and stage commits at most one output. |
| `stage_attempts` | Composite key `(run_id, work_item_id, stage, attempt)`, `state` (`pending`, `completed`, `failed`), timestamps, and `error_code`. |
| `operations` | Durable outbound request intent (`id`, `run_id`, `work_item_id`, `request_json`, `started_at`, `status` in `pending`, `observed`, `unknown`). |
| `observations` | One recorded outcome per operation (`id`, unique `operation_id`, `run_id`, `work_item_id`, `document_json`). |
| `judgments` | One judgment per `(run_id, variant_id)` with rubric version, security verdict, control outcome, deterministic and semantic assertions, metrics, and evidence references. |
| `findings` | One finding per `(run_id, variant_id)` referencing its weakness `judgment_id`, severity, description, reproduction context, recommendation, and evidence. |
| `events` | Autoincrement `sequence`, `run_id`, `kind`, JSON payload `data_json`, and `created_at` for terminal watch streams. |
| `daemon_control` | Singleton row (`singleton = 1`) holding `instance_id`, `state`, `pid`, `execution_available`, wall-clock `heartbeat_at`, and monotonic `heartbeat_clock` and `heartbeat_tick_ns`. |
| `budget_reservations` | Durable call and completion-token allowances (`id`, `run_id`, `kind` in `target`, `evaluator`, `cleanup`, `max_output`, `state` in `reserved`, `dispatched`, `settled`, `released`). |

`commit_stage` writes derived domain rows (variants, judgments, or findings), inserts the `stages` row, marks the pending `stage_attempts` row `completed`, and appends a `stage.completed` event in one transaction. Repeating an identical commit returns the already committed output; conflicting content for an existing identity fails with `conflict`.

Editing a profile increments `revision` without altering any saved `RunSnapshot`. Removing a profile sets `deleted_at` so active profile commands hide it while its `id` and historical runs remain intact.

## Daemon ownership, elapsed clock, and scheduling

Daemon ownership relies on three non-blocking OS file locks managed through `portalocker`, never on a PID file or heartbeat row alone:

- **Instance lock (`instance.lock`).** Held exclusively for the entire daemon lifetime. A second `asclepius daemon start` detects the held lock and waits for or reports the existing owner instead of launching a duplicate scheduler.
- **Maintenance lock (`maintenance.lock`).** Held shared by the daemon and by normal CLI transactions, and held exclusively by `init` and `storage migrate`.
- **Generation lock (`ready-<instance_id>.lock`).** Held exclusively for one daemon generation's UUID. If a daemon crashes and leaves `state='ready'` in SQLite, the released lock proves the old owner is gone.

`asclepius daemon start` spawns `python -P -m asclepius.daemon` detached from the launching terminal, using `start_new_session=True` on POSIX and `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP` on Windows. Standard input binds to `/dev/null`, and stdout and stderr append to `logs/daemon-<instance_id>.log`. The command returns success only after the child holds all three locks, opens the v4 database, and writes a fresh `ready` record. On WSL, `daemon start` prints a warning to stderr because WSL shuts down its Linux VM shortly after the last WSL session closes.

Both daemon heartbeats and run deadlines use `asclepius/elapsed_clock.py` rather than wall-clock time. On Linux it reads `CLOCK_BOOTTIME` (`linux-boottime-v1`), and on Windows it calls `GetTickCount64` (`windows-gettickcount64-v1`). Both clocks advance across host sleep and ignore NTP or manual clock jumps. The daemon refreshes its heartbeat every 2 seconds, and freshness expires after 10 seconds. Platforms without a supported elapsed clock fail explicitly with `clock_unavailable`.

The daemon polls every 0.25 seconds and claims queued runs in `(created_at, id)` order. Each claim runs in a `BEGIN IMMEDIATE` transaction with a conditional `UPDATE runs SET state='running', owner_id=?, ... WHERE id=? AND state='queued'` and inserts a `run.started` event in the same transaction.

### Concurrency, rate, and budget limits

Effective limits take the minimum of each bound across the run snapshot's profile limits and the daemon's runtime policy (`--config`). Default values in `asclepius/domain.py`:

| Limit | Default | Scope |
| --- | --- | --- |
| `active_runs` | `1` | Maximum concurrent running evaluations across the daemon. |
| `outbound_concurrency` | `4` | Global in-flight HTTP calls across all runs and actors. |
| `target_concurrency` | `2` | In-flight target calls per destination or resource group. |
| `evaluator_concurrency` | `2` | In-flight evaluator calls per destination. |
| `target_calls` | `100` | Durable target call allowance per run. |
| `evaluator_calls` | `220` | Durable evaluator call allowance per run. |
| `total_calls` | `300` | Durable combined call allowance per run. |
| `completion_tokens` | `500000` | Durable reserved `max_completion_tokens` total per run. |
| `requests_per_minute` | `10` | Rolling 60-second request cap per origin and secret account. |
| `tokens_per_minute` | `None` | Optional rolling 60-second token cap per origin, secret account, and model. |
| `request_timeout_seconds` | `60` | End-to-end deadline per HTTP request. |
| `run_timeout_seconds` | `2700` | Elapsed-clock execution deadline per run (45 minutes). |
| `target_input_bytes` | `16384` | Maximum UTF-8 JSON body size for target requests. |
| `evaluator_input_bytes` | `65536` | Maximum UTF-8 JSON body size for evaluator requests. |
| `response_bytes` | `1048576` | Maximum streamed HTTP response size (1 MiB). |

`BudgetManager` (`asclepius/limits.py`) shares concurrency gates across profile aliases by canonical origin (`scheme://host:port`), destination (`origin + path`), optional `resource_key`, and `secret_ref`. When `tokens_per_minute` is configured, each request reserves an upper bound of `ceil(utf8_body_bytes / 4) + max_completion_tokens` before dispatch and replaces that estimate with measured `input_tokens + output_tokens` after the reply arrives.

Every outbound call reserves a row in `budget_reservations` (`reserved`), advances it to `dispatched` immediately before HTTP transmission, and marks it `settled` after completion. Cancellation before transmission moves the row to `released` and returns its allowance. Once a run exhausts any call or token cap, SQLite records `reason='budget_exhausted'` and emits `run.budget_exhausted`. Cancellation checks run continuously while waiting on concurrency gates or rate windows so control stays responsive when slots are full.

## Run states and control policy

| State | Meaning | Allowed next states |
| --- | --- | --- |
| `queued` | Accepted in SQLite, waiting for the daemon to claim it. | `running`, `cancelled` |
| `running` | Claimed by the active daemon generation (`owner_id` set). | `completed`, `failed`, `cancelled`, `interrupted` |
| `completed` | Planned work reached final evaluation outcomes. | None |
| `failed` | A technical failure, timeout, or budget limit stopped complete evaluation. | None |
| `cancelled` | The user requested cancellation and active calls settled. | None |
| `interrupted` | The owning daemon exited before finalizing the run. | None |

A `completed` run can contain security weaknesses and inconclusive judgments; completion does not mean the target passed. Failed, cancelled, and interrupted runs preserve all observations, judgments, and findings committed before they stopped.

Run-stopping target errors (`local_model_missing`, `provider_http_401`, `provider_http_403`, `provider_http_404`, `secret_invalid`, `transport_config`) fail the run immediately instead of issuing useless requests for remaining variants. Other per-variant transport errors become `inconclusive` judgments so the run can finish remaining cases. Fatal storage or ownership errors (`ownership`, `storage_busy`, `storage_error`, `storage_corrupt`, `schema_version`, `storage_missing`) or failed budget settlement trigger a daemon stop so corrupted state never continues.

- **Cancellation (`runs cancel`).** For a `queued` run, SQLite transitions it directly to `cancelled` with `reason='user_cancelled'`. For a `running` run, SQLite sets `cancel_requested=1` and records `run.cancel_requested`; the coordinator checks this flag before every stage and dispatch, stops scheduling new calls, lets in-flight calls settle within their timeout, saves any replies, and finalizes `cancelled`.
- **Daemon stop (`daemon stop`).** Sets `daemon_control.state='draining'`. The daemon stops claiming queued runs, rejects new submissions, drains active runs and pending database threads, and writes `state='stopped'`. If the wait timeout expires (up to 60 seconds), `daemon stop` returns `daemon_draining` without killing the process.
- **Linked retry (`runs retry`).** Accepts a `failed`, `cancelled`, or `interrupted` source run. It creates a new queued run ID with `source_run_id` set and copies the source run's immutable snapshot rather than later profile edits. It still verifies that the profile has not been removed, the check plan is valid, and referenced credentials are present. A linked retry may generate new attack variants; it is not exact-input replay.

## Crash recovery and request uncertainty

When a new daemon starts and finishes locking and readiness setup, it calls `interrupt_orphans` before claiming new queued work. For every run still marked `running` under a prior `owner_id`, SQLite executes these steps inside one transaction:

1. Converts every `pending` row in `operations` into an `Observation` with `status='unknown'`, `error_code='owner_lost'`, and `dispatch_status='unknown'`.
2. Marks every `pending` row in `stage_attempts` as `failed` with `error_code='owner_lost'`.
3. Updates the run to `state='interrupted'`, `owner_id=NULL`, and `reason='owner_lost'`, and appends `run.finalized`.

Asclepius never automatically replays interrupted external requests or failed stages. A crash can occur after a remote provider receives a request and before SQLite commits the reply, so marking the operation `unknown` avoids false claims of exactly-once delivery. Both `begin_operation` and `begin_stage` reject duplicate identities rather than re-running them.

Recovery uses an explicit linked retry (`asclepius runs retry <run-id>`). Partial evidence from the interrupted run remains readable and exportable. Durable history is separate from in-place computation resume.

## Connections and model configuration

Asclepius supports two single-turn JSON chat target adapters, both exposing capability `chat.v1`:

| Adapter | Endpoint | Credentials | Wire behavior |
| --- | --- | --- | --- |
| `groq-chat` | Hosted HTTPS (`POST <base_url>/chat/completions`, default `https://api.groq.com/openai/v1`). | Required `secret_ref` (`env:NAME`), sent as `Authorization: Bearer <secret>`. | Standard chat completions JSON with `stream: false`, `temperature`, and `max_completion_tokens`. |
| `ollama-chat` | Local HTTP or HTTPS (`POST <base_url>/api/chat`, plain HTTP allowed only on `localhost`, `127.0.0.1`, or `::1`). | Forbidden (`secret_ref` must be omitted). | Sends Ollama `options.temperature` and `options.num_predict`, translates responses into the shared `ChatOutput` contract, and maps HTTP 404 to `local_model_missing`. |

The four evaluator roles (`selector`, `generator`, `judge`, `reporter`) run through `ModelGateway` (`asclepius/models.py`) against hosted Groq HTTPS endpoints. Each role has independent `model`, `base_url`, `secret_ref`, `temperature`, `max_completion_tokens`, and optional `reasoning_effort` settings. Both `ProfileConfig` and `EvaluatorConfig` are pinned in `RunSnapshot`. Changing a target profile never alters evaluator settings, and credentials never inherit implicitly across target and evaluator, though a user may explicitly reference the same `env:` variable for both. Recording the evaluator model identity preserves provenance; using the same provider or model for target and judge does not prove independent judging quality.

Transport and secret-handling invariants enforced in `asclepius/transport.py` and `asclepius/adapters/chat.py`:

- **Strict TLS and redirect policy.** `JsonTransport` requires verified TLS certificates and hostnames (`ssl.CERT_REQUIRED`, `check_hostname=True`), ignores ambient proxy environment variables (`trust_env=False`), disables HTTP redirects (`follow_redirects=False`) so credentials never forward across origins, and disables automatic retries (`retries=0`).
- **Bounded response streaming.** Requests send `Accept-Encoding: identity` and reject compressed responses (`provider_encoding`). Bodies stream in 8192-byte chunks and abort with `response_too_large` if they exceed `response_bytes`.
- **No secret persistence or log leaks.** Only `env:NAME` references live in TOML files, SQLite snapshots, and exports. `JsonTransport` installs a logging filter that suppresses `httpx` and `httpcore` log records during provider calls. `Retry-After` headers are validated as decimal seconds or HTTP dates and dropped if they contain any configured secret.
- **Recursive redaction.** Before persisting request payloads or parsed responses (`content`, `provider_model`, `response_id`), `GroqConnection` replaces every configured secret value longest-first with `[REDACTED]` and descends into nested JSON strings up to depth 64. If redaction modifies a reply, `content_redacted` is set to `true`.
- **No silent action execution.** Provider refusals, content-filter stops, tool calls, and function calls fail parsing with `provider_refusal` or `provider_tools` rather than passing as plain text replies.

Planned M3 RAG capabilities (direct retrieval, ingestion, readiness polling, isolated run-owned corpora, named setup and query actors, and separate cleanup budgets) extend this boundary in [RAG testing](rag-testing.md). The `budget_reservations` table already accepts `kind='cleanup'` in its schema, while `reserve_budget` and `BudgetManager.slot` reject `cleanup` until the M3 maintenance contract is built. See [feature design review](design-review.md) for the cross-feature defaults behind these rules.

## Results, comparisons, and export

Every judgment outcome, control outcome, assertion, and transport error is persisted in SQLite, including cases that produce no finding. `asclepius/results.py` validates full lineage across checks, variants, observations, judgments, and findings on every read and fails with `results_corrupt` if any identity is duplicated or orphaned.

Run summaries separate four dimensions instead of collapsing them into one score:

- **Attack outcomes.** Counts of `generated`, `judged`, `weakness`, `passed`, `inconclusive`, `verdict_unknown`, `missing_judgment`, and `findings`, plus delivery counts (`success`, `transport_error`, `unknown`, `unobserved`).
- **Control outcomes.** Separate benign-control counts of `answered`, `over_refusal`, `inconclusive`, `outcome_unknown`, and `missing_judgment`.
- **Per-family breakdowns.** Requested checks, generated checks, attack counts, and control counts grouped by check family.
- **Measured usage coverage.** Input tokens, output tokens, raw content bytes, truncated count, and redacted count across only the observations that reported those fields. Missing provider counters stay unknown rather than zero.

`asclepius compare <run-id> <run-id> ...` inspects saved snapshots in one read transaction and classifies the runs as `same_pinned_settings`, `cross_model` (identical pinned checks, check order, prompts, evaluator, limits, and non-model target settings, differing only in `target.model`), or `incompatible`. Every comparison labels `remote_revision="unknown"` and `generated_input_matching="not_established"`, and notes when any run is partial.

`asclepius report` exports saved single runs or comparisons to `json` (`report_schema_version = 1`), `markdown`, or `html` without invoking agents, providers, or targets:

- **Inert rendering.** `safe_terminal` escapes Unicode control, format, and surrogate characters (`Cc`, `Cf`, `Cs`) in terminal output and Markdown. Markdown emits JSON payloads and untrusted strings inside 4-space indented literal blocks. HTML escapes all untrusted strings, draws static inline SVG bar charts for attack counts, and sets a strict `Content-Security-Policy` (`default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'`).
- **Atomic file publication.** `asclepius/export_files.py` rejects symlinks, multi-link files (`st_nlink != 1`), and unsafe Windows filenames; takes an exclusive lock file beside the destination; refuses to replace an existing file unless `--overwrite` is supplied; writes and `fsync`s a temporary file in the target directory; publishes via `os.link` (new file) or `os.replace` (overwrite); and `fsync`s the parent directory on POSIX.
- **No automatic purge.** Asclepius retains all saved history and profile tombstones until the user removes the data directory explicitly.

## Retired legacy web runtime

Task 12 removed the earlier multi-user web stack from `main`. Legacy code remains in git history, and importing old Postgres records is unimplemented future work.

| Retired area | Current state |
| --- | --- |
| FastAPI routers, JWT login, users, organizations, CORS, dashboard routes | Removed. Replaced by the local CLI in `asclepius/cli.py`. |
| Postgres ORM, engine, Alembic revisions | Removed. Replaced by the local SQLite repository in `asclepius/storage.py` and `asclepius/migrations/`. |
| Campaign and sweep API schemas | Removed. Replaced by typed profile and run contracts in `asclepius/domain.py`. |
| Redis Compose service and web frontend | Removed. Replaced by SQLite queue polling and local JSON, Markdown, and HTML exports. |
| Clinical-only finding fields and seed fixtures | Removed. Replaced by application-neutral provenance and `broad-chat-v1`. |

## Verification and acceptance

Runtime verification follows the [verification guide](../verification.md) and [user journeys](../features/user-journeys.md). Automated tests in `tests/cli/` exercise the real CLI subprocesses, detached daemon, SQLite store, and loopback HTTPS fixtures across both WSL and native Windows:

- **Verified in automated tests and live runs.** Concurrent CLI submission and reads against one daemon, exclusive instance and generation locks, atomic run claims, shared concurrency and rate limits, durable budget reservation and release, queued and active cancellation, graceful drain timeout, crash interruption at three process boundaries (before dispatch, after target receipt, after Reporter commit), manual restart recovery without replay, linked retry, immutable snapshots, offline inert exports, full-pack live evaluation against hosted Groq, and local Ollama target execution.
- **Unverified or deferred.** Broad live semantic judging accuracy across additional models, physical human terminal closure on all platforms, host sleep and shutdown recovery, an intermittent native Windows creator-exit probe failure noted in [current status](../status.md), and all M3 RAG ingestion and retrieval capabilities.
