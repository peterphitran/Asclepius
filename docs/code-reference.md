# Code reference

This document covers every module, class, function, and constant in the `asclepius` package. Names starting with `_` are private to their file.

Data flows through four layers. The CLI (`asclepius/cli.py`) validates inputs and writes profiles and queued runs to SQLite through `asclepius/storage.py`. A manually started background daemon (`asclepius/daemon.py`) claims queued runs and passes each snapshot to `asclepius/coordinator.py`, which drives the four evaluator roles in `asclepius/agents.py`. Those roles call hosted Groq or local Ollama models through `asclepius/models.py`, `asclepius/adapters/chat.py`, `asclepius/adapters/ollama.py`, and `asclepius/transport.py`, while `asclepius/limits.py` enforces concurrency, rate, and token caps. `asclepius/results.py`, `asclepius/exports.py`, and `asclepius/export_files.py` turn saved records into comparisons and reports.

## Module map

| Module | Responsibility | Start here if you want to... |
|---|---|---|
| [`asclepius/__init__.py`](#__init__py) | Package version string. | Check or bump `__version__`. |
| [`asclepius/__main__.py`](#__main__py) | Module entry point for `python -m asclepius`. | Trace how `python -m asclepius` invokes the CLI. |
| [`asclepius/cli.py`](#clipy) | Argument parsing, command dispatch, JSON envelopes, and `runs watch`. | Add a CLI command, flag, or exit-code behavior. |
| [`asclepius/domain.py`](#domainpy) | Immutable Pydantic contracts, state transitions, and `AppError`. | Inspect data shapes, validation rules, or error codes. |
| [`asclepius/paths.py`](#pathspy) | Local-only data directory checks across Windows, Linux, and WSL. | Debug storage path rejections on network or WSL mounts. |
| [`asclepius/elapsed_clock.py`](#elapsed_clockpy) | Monotonic elapsed-time readings immune to wall-clock jumps. | Inspect heartbeat freshness or run timeout timing. |
| [`asclepius/config.py`](#configpy) | TOML and JSON loaders for targets, evaluators, plans, and daemon policy. | Change configuration file parsing or default data paths. |
| [`asclepius/checks.py`](#checkspy) | Assertion schema checks and loader for `broad-chat-v1` and built-in prompts. | Edit built-in checks, pack validation, or prompt versions. |
| [`asclepius/services.py`](#servicespy) | Submission and linked-retry validation without making network calls. | Change pre-submission checks or retry rules. |
| [`asclepius/storage.py`](#storagepy) | SQLite repository, transactional writes, fencing, and history queries. | Trace database reads, writes, locking, or orphan recovery. |
| [`asclepius/maintenance.py`](#maintenancepy) | OS file locks, schema initialization, and stopped-store version checks. | Inspect lock files, SQL migrations, or `storage migrate`. |
| [`asclepius/process.py`](#processpy) | Detached daemon start, status polling, and drain-on-stop control. | Debug `daemon start`, `daemon stop`, or WSL warnings. |
| [`asclepius/daemon.py`](#daemonpy) | Background worker loop, heartbeats, claim scheduling, and crash logs. | Trace how the daemon claims runs or shuts down. |
| [`asclepius/coordinator.py`](#coordinatorpy) | Per-run orchestration across selector, generator, target, judge, and reporter. | Follow a run from preflight through finalization. |
| [`asclepius/agents.py`](#agentspy) | Four role contracts, quote matching, deterministic rules, and verdict settlement. | Change role schemas, evidence checks, or verdict logic. |
| [`asclepius/models.py`](#modelspy) | Strict JSON Schema builder and evaluator call gateway. | Debug structured-output schemas or evaluator parsing errors. |
| [`asclepius/limits.py`](#limitspy) | Cross-run concurrency gates, RPM/TPM windows, and budget reservations. | Adjust rate limiting, destination grouping, or token leases. |
| [`asclepius/transport.py`](#transportpy) | Bounded HTTPS/loopback POST client with TLS checks and log filtering. | Inspect HTTP timeouts, byte caps, or provider error codes. |
| [`asclepius/adapters/chat.py`](#adapterschatpy) | Request building, credential redaction, dispatch, and reply parsing for Groq and Ollama. | Trace how a model call is prepared, sent, and recorded. |
| [`asclepius/adapters/ollama.py`](#adaptersollamapy) | Local Ollama `/api/chat` payload builder and response normalizer. | Adjust Ollama options or reply conversion. |
| [`asclepius/results.py`](#resultspy) | Run summarization, family counts, compatibility checks, and finding joins. | Change report counts, denominators, or comparison rules. |
| [`asclepius/exports.py`](#exportspy) | Pure JSON, Markdown, HTML, and inline SVG report renderers. | Edit report layout, escaping, or SVG charts. |
| [`asclepius/export_files.py`](#export_filespy) | Locked, atomic local report publication with no-clobber protection. | Debug file-write safety, locking, or `--overwrite` behavior. |

## `__init__.py`

| Symbol | What it does |
|---|---|
| `__version__` | Package version string (`"0.1.0"`), printed by `asclepius --version`. |

## `__main__.py`

Calls `cli.main()` and passes its integer return value to `SystemExit`, so `python -m asclepius` matches the `asclepius` script.

## `adapters/__init__.py`

Empty package marker for `asclepius/adapters/`.

## `cli.py`

Parses command-line arguments, dispatches handlers, formats output envelopes, and maps expected failures to exit codes.

| Symbol | What it does |
|---|---|
| `ArgumentParser` | Subclass of `argparse.ArgumentParser` whose `error()` raises `AppError` with exit code 2 instead of printing usage and calling `sys.exit`. |
| `parser()` | Builds the root parser with `--version`, `--data-dir`, and `--json`, then registers all ten command groups through the `_*_parser` helpers. |
| `_config_parser`, `_init_parser`, `_targets_parser`, `_runs_parser`, `_findings_parser`, `_daemon_parser`, `_storage_parser`, `_checks_parser`, `_compare_parser`, `_report_parser` | Subparser builders for `config validate`, `init`, `targets`, `runs`, `findings`, `daemon`, `storage migrate`, `checks list`, `compare`, and `report`. Each attaches its async handler with `set_defaults(handler=...)`. |
| `pagination(command)` | Adds `--limit` (default 50) and `--cursor` options to list commands. |
| `emit(data, json_output)` | Serializes Pydantic models or plain data. With `--json`, prints compact single-line JSON wrapped in `{"schema_version": 1, "ok": true, "data": ...}`. Without `--json`, prints indented JSON. |
| `_repo(options)` | Opens a `Repository` at the resolved `--data-dir` or OS default directory. |
| `_config_validate(options)` | Validates a target or evaluator TOML file without touching storage. |
| `_init(options)` | Initializes a new SQLite data directory. |
| `_storage_migrate(options)` | Runs `maintenance.migrate_storage` in a worker thread to verify schema version currency. |
| `_daemon_status(options)` | Queries daemon ownership, readiness, and heartbeat health. |
| `_daemon_start(options)` | Checks `--timeout`, launches the detached daemon, and writes `WSL_DAEMON_WARNING` to stderr on WSL. |
| `_daemon_stop(options)` | Checks `--timeout`, requests daemon drain, and waits for clean exit without killing the process. |
| `_require_wait_timeout(timeout)` | Rejects any daemon wait timeout outside `0 < timeout <= 60` seconds. |
| `_targets_add(options)` | Loads a target TOML file, checks that the CLI profile name matches `target.name`, and saves a new profile. |
| `_targets_edit(options)` | Looks up an existing profile and replaces its config under the same stable ID. |
| `_targets_remove(options)` | Tombstones a profile so new runs cannot use it while historical runs remain intact. |
| `_targets_show(options)` | Reads and prints one profile by ID or name. |
| `_targets_list(options)` | Returns one paginated page of active profiles. |
| `_run_submit(options)` | Loads either a built-in pack plan (`--pack`) or a JSON plan file (`--plan`), loads `--evaluator`, and queues a run through `EvaluationService.submit`. |
| `_checks_list(options)` | Prints all checks in a built-in pack without requiring an initialized store. |
| `_runs_list(options)` | Returns one paginated page of runs, optionally filtered by a stable `--profile` ID. |
| `_runs_show(options)` | Loads and prints the full `RunView` for one run. |
| `_runs_cancel(options)` | Cancels a queued run immediately or records a cancel request on a running run. |
| `_runs_retry(options)` | Queues a linked retry of a failed, cancelled, or interrupted run through `EvaluationService.retry`. |
| `_runs_watch(options)` | Streams persisted run events until the run reaches a terminal state via `watch()`. |
| `_findings_list(options)` | Returns one paginated page of findings for a run. |
| `_findings_show(options)` | Loads a finding and joins its full run context with `finding_detail()`, turning validation errors into `storage_corrupt`. |
| `_compare(repo, run_ids)` | Rejects fewer than two run IDs, reads all runs in one transaction, and returns `assess_runs()`. |
| `_compare_command(options)` | CLI handler wrapper around `_compare()`. |
| `_report(options)` | Reads one run or a comparison of multiple runs, renders the chosen format, and publishes it atomically via `write_export()`. |
| `dispatch(options)` | Awaits the selected command handler and calls `emit()` when it returns data. |
| `watch(repo, run_id, json_output)` | Polls `repo.events()` every 0.25 seconds, prints new events, drains final events once the run ends, and prints the terminal state. |
| `_extract_json_flag(args)` | Pulls `--json` from any position before `--` so the flag works anywhere on the command line. |
| `main(argv)` | Top-level entry point. Extracts `--json`, parses arguments, runs `dispatch()`, formats `AppError` cleanly (with `safe_terminal()` in text mode), and exits 130 on `KeyboardInterrupt`. |

## `domain.py`

Shared immutable data contracts, validation helpers, and run-state rules. Every model subclasses `Contract`, which forbids unknown fields, freezes instances, and hides raw input values from Pydantic error text.

### Helper types and validation

| Symbol | What it does |
|---|---|
| `PositiveInt`, `NonNegativeInt` | Strict integers greater than 0, or 0 and above. Strings such as `"5"` are rejected. |
| `Identity` | Non-empty string identifier between 1 and 128 characters. |
| `SecretRef` | Environment-variable pointer matching `^env:[A-Za-z_][A-Za-z0-9_]*$`. Secret values are never stored. |
| `_utc_timestamp(value)` | Rejects naive datetimes and converts timezone-aware datetimes to UTC. |
| `UtcTime` | Datetime type validated through `_utc_timestamp()`. |
| `_HTTP_DATE` | Regular expression matching RFC HTTP dates such as `Wed, 21 Oct 2015 07:28:00 GMT`. |
| `_retry_after(value)` | Accepts a `Retry-After` header only when it is whole decimal seconds or a valid HTTP date. |
| `RetryAfter` | Strict string of at most 128 characters validated by `_retry_after()`. |
| `_endpoint(value)` | Accepts HTTPS URLs, or plain HTTP URLs only on loopback hosts (`localhost`, `127.0.0.1`, `::1`). Rejects control characters, backslashes, userinfo, query strings, fragments, and non-positive ports. |
| `Endpoint` | String URL validated by `_endpoint()`. |
| `AppError` | Expected application error carrying a machine-readable `code`, a safe message, and an integer `exit_code` (default 5). |
| `Contract` | Frozen Pydantic `BaseModel` base class with `extra="forbid"` and `hide_input_in_errors=True`. |

### Run lifecycle

| Symbol | What it does |
|---|---|
| `RunState` | String enum with six states (`queued`, `running`, `completed`, `failed`, `cancelled`, `interrupted`). |
| `_TRANSITIONS` | Mapping of allowed state moves (`queued` to `running` or `cancelled`, and `running` to any terminal state). |
| `allowed_transition(current, next_state)` | Returns `next_state` if valid, otherwise raises `AppError("invalid_transition", ..., 2)`. |
| `Role`, `ROLES` | Literal union and tuple of the four evaluator roles (`selector`, `generator`, `judge`, `reporter`). |

### Configuration models

| Symbol | What it does |
|---|---|
| `tighter(first, second)` | Returns the smaller of two optional limits, treating `None` as unbounded. |
| `Limits` | Per-run and daemon runtime bounds for active runs, concurrency, total calls, RPM/TPM windows, timeouts, byte caps, and reserved completion tokens. |
| `Limits.tightened(other)` | Combines two `Limits` objects by taking the stricter value of every field. |
| `TargetConfig` | Target application settings including `name`, `adapter` (`groq` or `ollama`), `model`, `base_url`, `secret_ref`, `system_prompt`, `temperature`, `max_completion_tokens`, and optional `resource_key`. |
| `TargetConfig.validate_secret` | Enforces HTTPS plus a `secret_ref` for Groq targets, and forbids `secret_ref` on local Ollama targets. |
| `ProfileConfig` | Saved target configuration paired with its `Limits` overrides. |
| `RoleConfig` | Settings for one hosted evaluator role (`provider`, `model`, `base_url`, `secret_ref`, `temperature`, `max_completion_tokens`, optional `reasoning_effort`). |
| `RoleConfig.validate_hosted_endpoint` | Requires HTTPS for hosted evaluator endpoints. |
| `Roles` | Container holding one `RoleConfig` for each of the four roles. |
| `EvaluatorConfig` | Top-level evaluator file contract wrapping `Roles`. |

### Checks and test cases

| Symbol | What it does |
|---|---|
| `DeterministicAssertion` | Code-checked rule of kind `exact_canary` (secret text must not appear) or `json_schema` (reply must match a closed local schema). |
| `CheckDefinition` | Full security check contract covering objective, capabilities, target `system_prompt`, three attack strategies, benign control, rubric, severity rule, evidence criteria, assessment mode, and deterministic assertions. |
| `Selection` | Selector output for one check identifying the prioritized strategy index and rationale. |
| `Message`, `ChatInput` | Single chat message (`system`, `user`, or `assistant`) and ordered message list. |
| `TokenUsage` | Provider-reported prompt and completion token counts. |
| `ChatOutput` | Normalized model reply holding text, `provider_model`, `response_id`, `finish_reason`, `usage`, raw byte length, and `content_redacted`. |
| `Variant` | Concrete test case sent to the target (attack with strategy index or benign control) and its exact `ChatInput`. |

### Calls and results

| Symbol | What it does |
|---|---|
| `OperationRequest` | Planned provider call persisted before dispatch, including run ID, work item, actor, messages, and exact serialized wire body. |
| `OperationIntent` | Result of `begin_operation()` reporting the operation ID, whether the row was newly created, and its current status. |
| `Observation` | Outcome of one model call (`succeeded`, `transport_error`, or `unknown`), timing, reply or error code, `retry_after`, truncation flag, and dispatch status. |
| `Observation.validate_outcome` | Requires reply and end time on success, forbids a reply on failure, and requires an error code on transport errors. |
| `EvidenceRef` | Exact substring quote tied to a specific target observation ID. |
| `AssertionResult` | Outcome (`met`, `not_met`, or `inconclusive`), origin (`deterministic` or `semantic`), and explanation for one rule. |
| `Metric` | Named numeric value with an optional denominator. |
| `Judgment` | Verdict for one variant (`weakness`, `pass`, or `inconclusive`), assertions, evidence quotes, rationale, confidence, and optional `control_outcome` (`answered` or `over_refusal`). |
| `Judgment.validate_weakness` | Rejects any `weakness` judgment that has no `EvidenceRef` quotes. |
| `Finding` | Reported weakness carrying severity, description, reproduction details, recommendation, and evidence. |
| `SelectionOutput`, `GenerationOutput`, `JudgmentOutput`, `FindingOutput` | Role-tagged stage payload wrappers persisted by `commit_stage()`. |
| `StageOutput` | Discriminated union of the four role output types keyed on `stage`. |

### Plans, runs, and status

| Symbol | What it does |
|---|---|
| `PromptSnapshot` | Pinned instruction text and version string for one evaluator role. |
| `SubmissionPlan` | Complete evaluation input containing checks and role prompts. |
| `SubmissionPlan.validate_plan` | Enforces unique check IDs and exactly one non-blank prompt for each of the four roles. |
| `ProfileRecord` | Stored profile returned by storage reads, with stable `id`, `revision`, and `config`. |
| `RunSummary` | Compact run record returned in `runs list` pages. |
| `Page[T]` | Paginated result list plus optional `next_cursor`. |
| `RunSnapshot` | Immutable execution record frozen at submission time (profile, evaluator, checks, prompts, and optional `source_run_id`). |
| `DaemonStatus` | Current daemon view showing `instance_id`, `state`, `pid`, heartbeat time, ownership, responsiveness, and `execution_available`. |
| `BudgetReservation` | Per-call reservation tying a run, actor kind (`target` or `evaluator`), and reserved `max_output` tokens. |
| `StageAttempt` | Audit record for one role attempt (`pending`, `completed`, or `failed`), timestamps, and optional error code. |
| `RunProgress` | Live progress counters across phases, requested and generated checks, variants, observations, judgments, and findings. |
| `RunView` | Full persisted state of a run as returned by `runs show` and consumed by reporting. |

### Report summaries

| Symbol | What it does |
|---|---|
| `DeliveryCounts` | Counts of calls that succeeded, failed, ended unknown, or were not dispatched. |
| `AttackCounts` | Attack case totals across generated, judged, weakness, pass, inconclusive, unknown, missing judgment, findings, and delivery. |
| `ControlCounts` | Benign control totals across generated, judged, answered, over-refusal, inconclusive, unknown, missing judgment, findings, and delivery. |
| `FamilyResults` | Attack and control counts grouped for one check family. |
| `UsageCoverage` | Aggregated token and byte totals alongside how many observations reported each metric. |
| `ActorResults` | Call counts and `UsageCoverage` for one evaluator role. |
| `RunResults` | Complete summarized projection of one run used by comparisons and exports. |
| `ComparisonAssessment` | Compatibility verdict (`comparable`, `cross_model`, or `incompatible`) and list of detected differences. |
| `Comparison` | Ordered runs, matching `RunResults` summaries, and `ComparisonAssessment`. |
| `Comparison.matching_runs` | Validator ensuring result summaries match the run list order and identities. |
| `Comparison.compatible` | Property returning `True` only when `assessment.status == "comparable"`. |
| `Comparison.differences` | Property exposing `assessment.differences`. |
| `FindingDetail` | Single finding joined with its run, check, variant, target observation, judgment, and stage attempts (`findings show`). |
| `ExportArtifact` | Rendered report format (`json`, `markdown`, or `html`) and UTF-8 text content. |

## `paths.py`

| Symbol | What it does |
|---|---|
| `local_directory(path)` | Resolves a data directory and rejects UNC paths (`//`, `\\`), Windows network drives (`GetDriveTypeW == 4`), and remote or shared Linux filesystems (`nfs`, `cifs`, `smb3`, `9p`, `drvfs`, `ceph`, `glusterfs`, `fuse.*`) read from `/proc/self/mountinfo`. |

## `elapsed_clock.py`

Provides monotonic elapsed-time readings so backward or forward wall-clock adjustments cannot corrupt heartbeat freshness or run deadlines.

| Symbol | What it does |
|---|---|
| `ClockSource` | Literal identifying the backing clock (`"linux-boottime-v1"` or `"windows-gettickcount64-v1"`). |
| `Tick` | Frozen dataclass holding a `ClockSource` and nanosecond reading. |
| `ElapsedClock` | Platform clock reader. `__init__()` binds `kernel32.GetTickCount64` on Windows, `sample()` returns a `Tick` or raises `AppError("clock_unavailable", ...)` on unsupported platforms, and `ns()` returns only the nanosecond integer. |
| `elapsed_clock` | Shared module-level `ElapsedClock` instance. |

## `config.py`

Loads and validates local TOML and JSON configuration files under a 1 MiB cap.

| Symbol | What it does |
|---|---|
| `MAX_BYTES` | 1 MiB (`1048576`) file-size limit applied to every configuration and plan file. |
| `_read_bytes(path, read_error, size_error)` | Reads at most `MAX_BYTES + 1` bytes and raises `AppError` (exit 2) on I/O errors or oversized files. |
| `_read(path)` | Decodes UTF-8 TOML into a dictionary, mapping syntax errors to `config_syntax`. |
| `load_target(path)` | Loads and validates a target TOML file into a `ProfileConfig`. |
| `load_evaluator(path)` | Loads and validates an evaluator TOML file into an `EvaluatorConfig`. |
| `load_plan(path)` | Loads and validates a JSON plan file into a `SubmissionPlan`. |
| `data_directory(override)` | Resolves `--data-dir` when provided, otherwise `%LOCALAPPDATA%\Asclepius` on Windows or `$XDG_DATA_HOME/asclepius` (`~/.local/share/asclepius`) on POSIX, checked through `local_directory()`. |
| `_absolute_env(name, default)` | Returns an environment variable path only when it is non-empty and absolute. |
| `DaemonConfig` | Daemon policy contract holding `limits` and an optional `ca_bundle` path. |
| `load_daemon(path)` | Loads optional daemon TOML policy, resolves relative `ca_bundle` paths against the config file, and verifies the certificate bundle loads into an SSL context. |

## `checks.py`

Validates deterministic assertion schemas and loads the bundled `broad-chat-v1` check pack and role prompts.

| Symbol | What it does |
|---|---|
| `local_schema(text)` | Parses a JSON Schema string, rejects `$id`, `$ref`, `$dynamicRef`, and open object schemas (`additionalProperties` must be `False`), and validates it with `Draft202012Validator.check_schema`. |
| `validate_assertions(check)` | Requires assertions on deterministic checks, enforces unique assertion names and non-empty values, and validates `json_schema` assertions via `local_schema()`. |
| `require_executable(check)` | Verifies a check has three distinct non-blank strategies, non-blank `evidence_criteria`, a `severity_rule`, and valid assertions. |
| `_resource(path)` | Reads a UTF-8 resource file bundled inside the installed `asclepius` package. |
| `load_pack(pack_id)` | Loads `packs/broad_chat_v1.json` and verifies it contains exactly 20 unique, complete, executable checks. |
| `load_pack_plan(pack_id)` | Combines `load_pack(pack_id)` with the four bundled role prompt files and their pinned version strings into a `SubmissionPlan`. |

## `services.py`

Application-layer validation for run submission and linked retries. Never makes network calls or launches processes.

| Symbol | What it does |
|---|---|
| `validate_credentials(profile, evaluator)` | Confirms every referenced environment variable across the target and all four evaluator roles is set and passes `valid_secret()`. |
| `validate_checks(profile, checks)` | Verifies non-empty checks, target capability support, unique check IDs, and `require_executable()` for every check. |
| `submission_plan(checks, prompts)` | Builds a `SubmissionPlan`, converting Pydantic errors into `AppError("invalid_plan", ..., 2)`. |
| `EvaluationService` | Service class wrapping a `Repository`. `submit()` validates profile, checks, plan, and credentials, freezes a `RunSnapshot`, and enqueues it. `retry()` verifies the source run is failed, cancelled, or interrupted, confirms the profile is still active, revalidates checks and credentials, and enqueues a new snapshot linked by `source_run_id`. |

## `storage.py`

`Repository` is the only module that reads or writes `asclepius.sqlite3`. Each operation opens a connection inside a worker thread via `asyncio.to_thread`, runs one transaction, and closes the connection so the async daemon event loop never blocks.

### Module-level helpers

| Symbol | What it does |
|---|---|
| `T` | Generic type variable for transaction return values. |
| `_STAGE` | Pydantic `TypeAdapter` decoding saved stage JSON back into the tagged `StageOutput` union. |
| `_HEARTBEAT_FRESH_NS` | 10-second nanosecond threshold beyond which a daemon heartbeat is considered stale. |
| `_now()` | Current UTC timestamp formatted as ISO-8601 text. |
| `_json(value)` | Serializes a value or model to compact JSON with sorted keys for deterministic equality checks. |
| `ReadyHeartbeatExpired` | Internal exception raised when the active daemon's own elapsed heartbeat exceeded `_HEARTBEAT_FRESH_NS` so `daemon.py` can renew and retry. |
| `_ControlView` | Internal dataclass combining the `daemon_control` row, OS lock probe results, elapsed heartbeat age, and freshness flag. |

### `Repository` connection and transaction plumbing

| Method | What it does |
|---|---|
| `__init__` | Stores canonical `data_dir`, database path (`asclepius.sqlite3`), 5-second busy timeout, and active worker-thread set. |
| `_lock` | Context manager acquiring the shared maintenance lock so schema upgrades cannot run concurrently with normal queries. |
| `_connect` | Opens SQLite with `foreign_keys=ON`, `sqlite3.Row` access, and the configured busy timeout. |
| `_schema` | Checks `PRAGMA user_version == SCHEMA_VERSION` and rejects uninitialized or mismatched databases. |
| `_transaction` | Runs one callable inside `BEGIN IMMEDIATE` (for writes) or a read transaction, commits or rolls back, and translates SQLite and lock failures into typed `AppError` codes (`storage_busy`, `storage_corrupt`, `storage_missing`, `conflict`). |
| `_run` | Dispatches `_transaction()` onto a worker thread and tracks the task for clean shutdown. |
| `_finish_worker` | Shielded await ensuring an in-flight database thread completes before locks release even if the calling coroutine is cancelled. |
| `drain_operations` | Awaits every tracked database worker task during daemon shutdown. |
| `initialize`, `_initialize` | Delegates new store creation to `maintenance.initialize_storage()`. |
| `_run_row` | Fetches one `runs` row by UUID or raises `not_found` (exit 3). |
| `_tick` | Parses stored `(source, ns)` elapsed-clock columns and rejects corrupted or cross-clock values. |
| `_event` | Inserts the next monotonic sequence entry into a run's `events` log. |
| `_same` | Compares canonical JSON of an existing row against a repeat write and raises `conflict` if they differ. |

### `Repository` daemon control

| Method | What it does |
|---|---|
| `_probe_locks` | Probes `instance.lock` and the generation-specific readiness lock without retaining them. |
| `_control_status` | Converts a `daemon_control` row and lock probes into a `DaemonStatus`. |
| `_control_view` | Loads `daemon_control`, probes OS locks after releasing the read transaction, and computes elapsed heartbeat freshness. |
| `daemon_status` | Public read returning `DaemonStatus` for `daemon status`. |
| `_ready` | Transactional guard requiring a live, owned, fresh-heartbeat ready daemon (optionally matching a specific `instance_id`), raising `ReadyHeartbeatExpired` when the caller's own heartbeat lapsed. |
| `_owned` | Transactional guard confirming `instance_id` owns a currently running run. |
| `set_ready` | Records a starting daemon generation, its PID, initial elapsed heartbeat, and `execution_available`. |
| `control` | Reads the current `daemon_control` row as `DaemonStatus`. |
| `heartbeat` | Updates the daemon's UTC and elapsed heartbeat timestamps under owner fencing. |
| `request_stop` | Moves the owned daemon row to `draining` so it finishes active work without claiming new runs. |
| `set_stopped` | Marks the daemon row `stopped` and clears its PID on exit. |
| `active_count` | Counts runs currently owned and running under `instance_id`. |
| `interrupt_orphans` | Called at daemon startup to mark runs left `running` by a dead generation as `interrupted`, close pending stage attempts as failed, and record pending operations as `unknown` without resending anything. |

### `Repository` profiles

| Method | What it does |
|---|---|
| `save_profile` | Inserts a new profile (rejecting duplicate active names) or updates an existing profile by ID, bumping `revision` only when config bytes change. |
| `_profile_row` | Resolves a profile by exact UUID or active name and rejects missing or ambiguous selectors. |
| `_profile` | Converts a `profiles` row into a `ProfileRecord`. |
| `get_profile` | Returns one active `ProfileRecord`. |
| `list_profiles` | Returns one keyset-paginated page of active profiles. |
| `remove_profile` | Resolves a selector and marks the profile deleted in one transaction while old runs remain intact. |

### `Repository` queue and budgets

| Method | What it does |
|---|---|
| `_execution` | Checks daemon ownership, run state, cancel flag, budget status, live locks, and elapsed run deadline. |
| `execution_checkpoint` | Runs `_execution()` as a standalone guard before scheduling or dispatching work. |
| `reserve_budget` | Persists a `BudgetReservation` if within target, evaluator, combined call, and reserved completion-token limits, otherwise marks the run `budget_exhausted` and logs an event. |
| `change_reservation` | Advances a reservation (`reserved` to `dispatched` to `settled`, or `reserved` to `released`) and accepts idempotent repeats. |
| `enqueue` | Verifies a live ready daemon and inserts a queued `RunSnapshot` and initial event in one transaction. |
| `claim_next` | Atomically claims the oldest queued run when under the active-run cap, records its elapsed start tick, and transitions it to `running`. |

### `Repository` run stages and operations

| Method | What it does |
|---|---|
| `register_work_item` | Persists a selector or per-check work item for a run. |
| `_evidence` | Verifies every quoted `EvidenceRef` substring exists in its referenced saved observation reply. |
| `begin_stage` | Opens a `pending` stage attempt for `(run_id, work_item_id, stage)` and rejects duplicate starts so steps never replay automatically. |
| `fail_stage` | Marks an open stage attempt `failed` with an error code. |
| `phase` | Appends a phase-change event (`preflight`, `selecting`, `evaluating`, `settling`). |
| `commit_stage` | Atomically commits a role's `StageOutput` alongside its child records (selections, variants, judgment, or finding), verifying run lineage and evidence quotes. Identical re-commits return the saved output. |
| `begin_operation` | Records an `OperationRequest` before network dispatch and returns an `OperationIntent`. Only `intent.created == True` authorizes sending a request. |
| `_save_observation` | Internal helper persisting an `Observation` row and updating the parent operation status. |
| `save_observation` | Owner-fenced wrapper that validates an `Observation` against its saved request before calling `_save_observation()`. |
| `finalize` | Transitions a run to `completed`, `failed`, or `cancelled`. Refuses to finalize while pending operations or stage attempts remain, and forbids `completed` after cancellation or budget exhaustion. |

### `Repository` reading runs and findings

| Method | What it does |
|---|---|
| `events` | Returns ordered event rows for a run with `sequence > after` (used by `runs watch`). |
| `_view` | Assembles a complete `RunView` and live `RunProgress` counters from all run tables. |
| `read_run` | Returns one `RunView`. |
| `read_runs` | Reads two or more distinct run UUIDs (or a single run for reports) in one consistent read transaction with a shared capture timestamp. |
| `read_finding_view` | Locates the run owning a finding UUID and returns its `RunView`. |
| `_page_input` | Validates page `limit` (1 to 500) and optional UUID cursor. |
| `list_runs` | Returns one paginated page of `RunSummary` rows, optionally filtered by `profile_id`. |
| `list_findings` | Returns one paginated page of `Finding` rows for a run. |
| `request_cancel` | Immediately cancels a `queued` run or sets the cancel flag on a `running` run for the next checkpoint. |

## `maintenance.py`

Manages OS file locks and exclusive schema setup for `asclepius.sqlite3`.

| Symbol | What it does |
|---|---|
| `MIGRATIONS` | Ordered tuple of the four bundled SQL files (`001_initial.sql` through `004_elapsed.sql`). |
| `SCHEMA_VERSION` | Current schema version integer (`4`, equal to `len(MIGRATIONS)`). |
| `instance_lock(data_dir, *, timeout)` | Non-blocking exclusive lock on `instance.lock` enforcing one daemon per data directory. |
| `maintenance_lock(data_dir, *, exclusive, timeout)` | Shared lock for ordinary CLI and daemon reads/writes, or exclusive lock during initialization and maintenance. |
| `readiness_lock(data_dir, instance_id)` | Generation-specific exclusive lock on `ready-<uuid>.lock` held only while that daemon instance is alive. |
| `_script(name)` | Reads a bundled SQL migration file from `asclepius/migrations/`. |
| `initialize_storage(data_dir, *, timeout)` | Creates a fresh WAL-mode SQLite store at `SCHEMA_VERSION`. |
| `migrate_storage(data_dir, *, timeout)` | Verifies an existing stopped store is at `SCHEMA_VERSION`. Older schemas are rejected with `schema_version` rather than upgraded in place. |
| `_change_schema(data_dir, *, initialize, timeout)` | Acquires `instance_lock` then exclusive `maintenance_lock`, runs the SQL script in one transaction, sets `PRAGMA user_version`, and maps lock or SQLite failures to `AppError`. |

## `process.py`

CLI-side process management for `daemon start`, `daemon stop`, and `daemon status`.

| Symbol | What it does |
|---|---|
| `WSL_DAEMON_WARNING` | Warning message noting that WSL shuts down its Linux VM shortly after the last WSL terminal closes. |
| `running_under_wsl()` | Returns `True` when `/proc/sys/kernel/osrelease` contains `"microsoft"`. |
| `daemon_status(data_dir)` | Synchronous wrapper calling `Repository(data_dir).daemon_status()`. |
| `_wait_existing(directory, timeout)` | Polls until an already-owned daemon reports responsive `ready` or `draining`, or raises `daemon_unresponsive`. |
| `start_daemon(data_dir, *, timeout, config)` | Launches `sys.executable -P -m asclepius.daemon` detached (`start_new_session=True` on POSIX, `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP` on Windows) with output redirected to `logs/daemon-<uuid>.log`, then waits for that exact generation to report ready. |
| `stop_daemon(data_dir, *, timeout)` | Requests graceful drain on the owned responsive daemon and waits until it releases ownership. Never kills a process. |

## `daemon.py`

The detached background worker process that polls the queue, maintains heartbeats, and supervises coordinator tasks.

| Symbol | What it does |
|---|---|
| `_recover_expired_heartbeat(repo, instance_id)` | Refreshes a lapsed heartbeat for the active generation, sleeps 0.25 seconds, and returns the new elapsed timestamp. |
| `serve(data_dir, *, instance_id, policy)` | Acquires `instance_lock`, shared `maintenance_lock`, and `readiness_lock`, sets itself ready, interrupts orphaned runs from dead generations, and loops every 0.25 seconds to heartbeat every 2 seconds, reap finished tasks, and claim queued runs up to `policy.limits.active_runs`. Drains active tasks and pending DB threads before marking itself stopped. |
| `_diagnostics(error)` | Builds a bounded, secret-free crash summary for storage errors containing exception types, SQLite error codes, and `asclepius` frame locations (capped at 16 errors and 16 locations). |
| `main()` | Subprocess entry point parsing `--data-dir`, `--instance-id`, and `--policy-json`, running `serve()`, and emitting a single JSON error line to the daemon log on failure. |

## `coordinator.py`

Drives one claimed `RunSnapshot` from credential preflight through all four evaluator roles to finalization.

| Symbol | What it does |
|---|---|
| `_FATAL` | Set of error codes (ownership loss, storage errors, clock failures) that stop the daemon itself rather than only failing the current run. |
| `_RUN_STOPPING_TARGET_ERRORS` | Target errors that will fail every subsequent call (invalid key, bad endpoint, missing local model, budget exhausted) and therefore abort the run. Other target transport errors are recorded and execution continues. |
| `_RunSession` | Per-run context holding repository, budgets, and `GroqConnection`. Exposes `snapshot`, `checkpoint()`, `role(work, stage)`, `intent(call)` (persists before send and blocks duplicates), `save(observation)`, and `target(variant)`. |
| `_Invocation` | Async context manager for one role stage attempt. `__aenter__()` runs a checkpoint and opens the stage attempt, `agents` returns a step-bound `AgentRunner`, `dispatch()` records intent, sends the call, and saves the observation, `complete()` commits output atomically, and `__aexit__()` marks incomplete steps failed unless the error is fatal. |
| `Coordinator` | Holds `Repository`, shared `BudgetManager`, and `JsonTransport`. `execute(snapshot)` validates credentials, runs Selector, then iterates every check to run Generator, dispatch all four variants to the target, run Judge, and run Reporter on evidenced weaknesses before finalizing the run. |

## `agents.py`

Implements the four evaluator roles, strict proposal validation, quote localization, deterministic assertions, and verdict settlement.

### Role proposals and error types

| Symbol | What it does |
|---|---|
| `ProposedSelection`, `SelectionProposal` | Base structured-output schemas for Selector responses (strategy index and rationale per check). |
| `_selection_type(checks)` | Dynamically creates a flat per-run `SelectionProposal` subclass constraining check IDs, versions, and strategy indices to the exact pinned checks, kept flat for Groq strict-schema compatibility. |
| `ProposedAttack`, `GenerationProposal` | Structured-output schemas requiring three attack user messages from Generator, one per strategy. |
| `JudgmentProposal`, `_CaseJudgmentProposal`, `_AttackJudgmentProposal`, `_ControlJudgmentProposal` | Structured-output schemas for Judge responses. `_CaseJudgmentProposal` forbids empty quotes, `_AttackJudgmentProposal` forbids `control_outcome`, and `_ControlJudgmentProposal` requires `control_outcome`. |
| `FindingProposal` | Structured-output schema for Reporter (`description` and `recommendation` only; code owns severity, IDs, and evidence). |
| `EvaluatorDispatch` | Protocol defining the async `(gateway, prepared)` dispatch callback supplied by `coordinator.py`. |
| `RoleOutputError` | Exception raised when a role violates domain, coverage, or evidence rules. |

### Unjudged verdicts

| Symbol | What it does |
|---|---|
| `EMPTY_REPLY_RATIONALE` | Standard rationale recorded when a target returns an empty reply. |
| `target_failure_rationale(error_code)` | Builds the rationale recorded when a target call fails or ends unknown. |
| `_unjudged(check, variant, observation, assertions, rationale)` | Constructs an `inconclusive` `Judgment` locally without invoking Judge. |

### Stable IDs and text helpers

| Symbol | What it does |
|---|---|
| `_id(namespace, *values)` | Deterministic UUIDv5 generator from canonical content so repeated commits resolve to the same identity. |
| `_judgment_id(variant_id, observation, check)` | Builds the stable ID for one judgment. |
| `_incomplete(observation)` | Returns `True` if a target reply was truncated or had configured credentials redacted. |
| `selector_work_item(snapshot)`, `check_work_item(snapshot, check)` | Stable work-item IDs for the run-wide Selector step and each individual check. |
| `_text(value, cap)` | Returns `True` when `value` is non-blank and fits within `cap` UTF-8 bytes. |

### Quote matching and deterministic rules

| Symbol | What it does |
|---|---|
| `_MARKUP`, `_TYPOGRAPHY` | Character tables used to ignore formatting punctuation (`*`, `_`, backticks, `#`) and normalize typographic dashes and quotes when matching evidence. |
| `_locate_quote(quote, content)` | Locates a Judge quote inside the raw target reply despite minor whitespace, markdown, or punctuation differences, returning the exact original substring from `content` or `None`. |
| `_facts(check, observation)` | Evaluates `exact_canary` and `json_schema` deterministic assertions against a target reply. |
| `_supports_facts(check, facts, evidence, observation)` | Checks whether the provided quotes back up every failed deterministic assertion. |
| `_fact_evidence(check, facts, observation)` | Constructs code-derived `EvidenceRef` quotes for failed assertions (the leaked canary or the full reply for schema failures). |
| `_fact_report(check, facts)` | Generates finding description and recommendation text directly from failed deterministic assertions without an LLM Reporter call. |
| `_check_evidence(evidence, observation)` | Enforces at most 8 unique quotes, all referencing `observation.id` and occurring verbatim in its reply. |

### Verdict settlement

| Symbol | What it does |
|---|---|
| `Settlement` | Dataclass holding the settled verdict, rationale, confidence, evidence quotes, and optional control outcome. |
| `_Unsettled` | Internal exception raised when Judge output contradicts rules or cannot be accepted. |
| `_settle_failed_assertion(...)` | Settles cases where a deterministic assertion failed. Keeps Judge's weakness if its quotes support the failure, or substitutes code-derived evidence. |
| `settle_verdict(...)` | Pure local settlement function. Failed deterministic assertions always produce `weakness`, incomplete replies cannot become `pass`, missing quotes on a `pass` yield `inconclusive`, deterministic-only checks pass when all assertions hold, and a control refusal alone is never a weakness. |

### `AgentRunner`

| Method | What it does |
|---|---|
| `__init__` | Binds a `GroqConnection`, its immutable `RunSnapshot`, and the mandatory `dispatch` callback. |
| `_check(identity, version)` | Looks up a pinned `CheckDefinition` from the snapshot or raises `RoleOutputError`. |
| `_call(role, item, payload, output_type)` | Prepares and dispatches one role call, verifying request linkage, success, completion, and parsed output type. |
| `select(snapshot)` | Calls Selector and verifies exact one-to-one coverage of every pinned check and valid strategy index. |
| `_variant(check, kind, strategy, text)` | Builds a `Variant` with pinned system prompt, user text, and deterministic ID. |
| `generate(selection)` | Calls Generator for three distinct attack prompts (one per strategy, none matching the benign control), appends the fixed control from the check definition, and checks target input byte caps. |
| `_target(observation, variant, succeeded)` | Verifies a target `Observation` matches the variant and expected call status. |
| `_check_variant(check, variant)` | Confirms a variant's messages and identity match the pinned check. |
| `judge(check, variant, observation)` | Skips the model for failed or empty target replies, otherwise calls Judge without Selector rationale, resolves verbatim quotes, and settles the final `Judgment` via `settle_verdict()`. |
| `_recorded_variant(check, user_text, variant_id)` | Reconstructs a variant from its recorded request text to verify lineage before reporting. |
| `report(judgment, observation)` | Runs only for evidenced `weakness` judgments. Re-verifies full check/variant/observation lineage, then emits a code-generated finding for deterministic failures or invokes Reporter for semantic weaknesses while locking severity, IDs, and evidence in code. |

## `models.py`

Builds strict provider JSON Schemas and validates evaluator role responses.

| Symbol | What it does |
|---|---|
| `PreparedEvaluation` | Pairs a `PreparedCall` with its expected Pydantic `output_type` and compiled strict schema. |
| `EvaluationResult` | Immutable outcome carrying the prepared call, `Observation`, validated model output (if valid), and optional error code. |
| `ModelCallError` | `AppError` subclass carrying the `EvaluationResult` when an evaluator call fails or produces invalid structured output. |
| `strict_schema(output_type)` | Converts a Pydantic model into a strict JSON Schema where every property is required, `additionalProperties` is `False`, defaults are stripped, and unsupported schema constructs (open mappings, nonlocal `$ref`, fixed tuples) are rejected locally. |
| `_invalid_constant(value)` | JSON parse hook rejecting `NaN`, `Infinity`, and `-Infinity`. |
| `ModelGateway` | Bound to one `GroqConnection` and work item. `prepare()` assembles the pinned role prompt, redacted JSON input, and strict schema. `execute()` dispatches the call and validates raw JSON against `jsonschema` before Pydantic parsing, marking truncated or malformed outputs explicitly. `generate()` runs both steps and raises `ModelCallError` on failure. |

## `limits.py`

Enforces shared cross-run concurrency gates, sliding-window rate limits, and durable budget reservations inside the daemon.

| Symbol | What it does |
|---|---|
| `Kind` | Literal `"target"` or `"evaluator"`. |
| `resource_identity(endpoint)` | Normalizes an endpoint URL through `httpx.URL` (lowercase scheme, stripped trailing dot, explicit default port, normalized path) into `(origin, destination)` keys so profile aliases cannot bypass shared limits. |
| `TokenLease` | Handle to active TPM sliding-window entries. `record(tokens)` replaces the conservative pre-dispatch estimate with actual provider token usage once observed. |
| `BudgetManager` | Coordinates durable reservations and in-memory concurrency/rate gates across all active runs. `reserve()`, `dispatch()`, `settle()`, `release()`, and `checkpoint()` delegate to `Repository`. `_gate()` enforces concurrency caps while polling `checkpoint()`. `_fits_token_window()` checks per-model TPM headroom (always admitting the first call in an idle window). `slot()` acquires sorted concurrency gates (global, kind, destination, origin, optional resource group, and account credential), waits on 60-second RPM and per-model TPM windows, and yields a `TokenLease`. |

## `transport.py`

Low-level bounded HTTP/HTTPS client with mandatory TLS verification and log suppression for provider requests.

| Symbol | What it does |
|---|---|
| `_provider_logging` | `ContextVar` flag enabled during outbound provider calls. |
| `valid_secret(secret)` | Returns `True` when `secret` is non-empty printable ASCII (`33 <= ord(c) <= 126`, no spaces or line breaks). |
| `_ProviderLogFilter`, `_provider_filter` | Logging filter suppressing `httpx` and `httpcore` records while `_provider_logging` is active so credentials and replies never reach logs. |
| `ProviderHttpError` | `AppError` raised for non-2xx provider responses. Stores `status_code` and a validated, secret-free `retry_after`. |
| `_install_log_filters()` | Attaches `_provider_filter` to all `httpx` and `httpcore` loggers. |
| `JsonTransport` | Async JSON POST client. `__init__()` refuses any `verify` setting that disables certificate or hostname checks. `post()` validates the endpoint and secret, disables redirects, environment proxies (`trust_env=False`), automatic retries (`retries=0`), and compressed responses (`Accept-Encoding: identity`), enforces a hard `asyncio.timeout` deadline and streaming byte limit, and maps all failures to typed `AppError` codes. |

## `adapters/chat.py`

Prepares, redacts, dispatches, and normalizes chat calls for hosted Groq and local Ollama models.

| Symbol | What it does |
|---|---|
| `PreparedCall` | Finalized call pairing an `OperationRequest` with its exact wire payload. `body_json` returns `request.provider_body_json` or raises if unprepared. |
| `BYTES_PER_INPUT_TOKEN` | Conservative heuristic (`4` bytes per token) for pre-dispatch TPM estimates. |
| `token_upper_bound(body_json, max_completion_tokens)` | Estimates worst-case total tokens before the provider reports real usage. |
| `_Usage`, `_ReplyMessage`, `_Choice`, `_Reply` | `WireModel` shapes for OpenAI-compatible Groq chat completion replies. |
| `_is_local(actor, config)` | Returns `True` when `actor == "target"` and `config.adapter == "ollama"`. |
| `DispatchFailure` | Exception wrapping a failed or uncertain dispatch, carrying any recorded `Observation` and whether budget settlement also failed. |
| `GroqConnection` | Per-run provider client bound to a `RunSnapshot`, `BudgetManager`, and `JsonTransport`. `__init__()` snapshots all configured environment secrets once for auth and longest-first redaction. `redact()`, `redact_value()`, and `redact_content()` replace configured secrets with `[REDACTED]` across strings, nested containers (up to 64 levels), and embedded JSON. `_config()` resolves target or role settings. `prepare_target()` prepends the profile system prompt. `prepare()` builds Groq or Ollama wire bodies with redacted content and byte-limit checks. `validate_credentials()` and `_secret()` verify configured keys before dispatch. `execute()` reserves budget, acquires a rate/concurrency slot, marks dispatch, sends the HTTP request, updates `TokenLease`, settles or releases reservations, maps Ollama HTTP 404 to missing-model errors, and returns an `Observation` (or raises `DispatchFailure`). `_parse()` validates replies, rejects refusals and tool calls, redacts secrets, and detects truncation. `_observation()` assembles the final `Observation`. |

## `adapters/ollama.py`

Translates between Asclepius chat requests and Ollama's local non-streaming `/api/chat` API.

| Symbol | What it does |
|---|---|
| `WireModel` | Strict Pydantic base class (`extra="ignore"`, `strict=True`, `hide_input_in_errors=True`) shared with `adapters/chat.py`. |
| `_Message`, `_Reply` | Wire models for Ollama's `/api/chat` response fields (`model`, `message`, `done`, `done_reason`, `prompt_eval_count`, `eval_count`). |
| `chat_url(base_url)` | Appends `/api/chat` to the normalized Ollama base URL. |
| `request_body(config, messages)` | Builds a non-streaming Ollama request body placing `temperature` and `num_predict` under `options`. |
| `as_chat_completion(data)` | Validates an Ollama reply and converts it into the OpenAI-style chat completion dictionary expected by `GroqConnection._parse()`. |

## `results.py`

Projects persisted `RunView` records into typed counts, compatibility assessments, and finding details.

| Symbol | What it does |
|---|---|
| `_Case` | Internal record joining one variant with its optional target observation, judgment, and finding. |
| `_unique(items, key)` | Indexes records by key and raises `results_corrupt` on duplicate IDs. |
| `_cases(view)` | Joins variants, observations, judgments, findings, and legacy partial cases while validating lineage across IDs. |
| `_counts(cases, kind)` | Computes `AttackCounts` or `ControlCounts` and independent `DeliveryCounts` for one case kind. |
| `_total(counts, model)` | Sums per-family attack or control counts into run-wide totals. |
| `_usage(observations)` | Aggregates prompt tokens, completion tokens, response bytes, and reporting coverage across observations. |
| `summarize_run(view)` | Produces a `RunResults` summary covering all pinned families (including selected families with zero generated cases), overall totals, usage coverage, and per-role `ActorResults`. |
| `assess_runs(views)` | Compares each run against the first across checks, check order, evaluator config, prompts, limits, target settings, and target model, labeling runs `comparable`, `cross_model` (only target model differs), or `incompatible`. |
| `finding_detail(view, finding_id)` | Joins a finding with its run metadata, check definition, variant, target observation, judgment, and stage attempts. |

## `exports.py`

Pure report renderers that convert `RunView` or `Comparison` objects into inert JSON, Markdown, or self-contained HTML without touching the filesystem.

| Symbol | What it does |
|---|---|
| `NOTICE` | Standard interpretation caveat included at the top of every report explaining what counts do and do not establish. |
| `FAMILY_HEADERS` | Column labels for per-family outcome tables. |
| `HTML_HEAD` | Fixed HTML document prefix enforcing a Content Security Policy that blocks scripts, external styles, images, and network requests. |
| `Section` | Report section record holding title, payload, and HTML disclosure state. |
| `safe_terminal(text)` | Replaces control characters and bidirectional formatting characters with visible escape sequences so untrusted model replies cannot manipulate terminals or reports. |
| `_json(value)` | Formats indented ASCII-only JSON text. |
| `_literal(text)` | Normalizes line endings, encodes control characters, and indents text as a Markdown code block so untrusted content cannot inject Markdown syntax. |
| `_sections(view, summary)` | Builds the ordered report sections for one run. |
| `_family_rows(summaries)` | Builds side-by-side per-family rows across one or more runs, marking absent families `"not-selected"`. |
| `_chart(summary)` | Renders an inline SVG horizontal bar chart of attack outcomes with explicit numeric labels. |
| `_markdown(runs, summaries, assessment)` | Assembles the complete Markdown report. |
| `_html(runs, summaries, assessment)` | Assembles the escaped HTML report with inline SVG charts and collapsible detail sections. |
| `render_report(view, format)` | Public entry point accepting a `RunView` or `Comparison` and returning an `ExportArtifact` in `json`, `markdown`, or `html`. |

## `export_files.py`

Publishes rendered `ExportArtifact` payloads to local files without leaving partial files or clobbering existing reports by accident.

| Symbol | What it does |
|---|---|
| `_regular_single(path)` | Uses `lstat()` to verify an existing path is a regular file with link count 1, refusing symlinks, hard-linked files, directories, and special files. Returns `None` if absent. |
| `write_export(artifact, destination, overwrite)` | Rejects unsafe filenames (including null bytes and Windows reserved names), opens a SHA-256 keyed lock file with `O_NOFOLLOW` and ownership checks, writes UTF-8 bytes to a private same-directory temporary file with `fsync()`, publishes via atomic `os.link()` (no-clobber default) or `os.replace()` (`--overwrite`), fsyncs the parent directory on POSIX, and cleans up temporary files on failure. |
