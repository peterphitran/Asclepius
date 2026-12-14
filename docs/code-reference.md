# Code reference

Every function, class and constant in the `asclepius` package, file by file, in plain words.
Line numbers point at the current source. "Private" (a leading `_`) means only that file uses it.

How the pieces fit: the CLI (`cli.py`) saves requests into SQLite through `storage.py`. A
separate background process, the daemon (`daemon.py`), claims queued runs and hands each to
the coordinator (`coordinator.py`), which runs the four AI roles in `agents.py`. Those roles call
models through `models.py`, `adapters/chat.py` and `transport.py`, while `limits.py` keeps
spending in check. `results.py`, `exports.py` and `export_files.py` turn saved data into reports.

Contents:
[`__init__.py`](#__init__py) ·
[`__main__.py`](#__main__py) ·
[`cli.py`](#clipy) ·
[`domain.py`](#domainpy) ·
[`paths.py`](#pathspy) ·
[`elapsed_clock.py`](#elapsed_clockpy) ·
[`config.py`](#configpy) ·
[`checks.py`](#checkspy) ·
[`services.py`](#servicespy) ·
[`storage.py`](#storagepy) ·
[`maintenance.py`](#maintenancepy) ·
[`process.py`](#processpy) ·
[`daemon.py`](#daemonpy) ·
[`coordinator.py`](#coordinatorpy) ·
[`agents.py`](#agentspy) ·
[`models.py`](#modelspy) ·
[`limits.py`](#limitspy) ·
[`transport.py`](#transportpy) ·
[`adapters/chat.py`](#adapterschatpy) ·
[`adapters/ollama.py`](#adaptersollamapy) ·
[`results.py`](#resultspy) ·
[`exports.py`](#exportspy) ·
[`export_files.py`](#export_filespy)

---

## `__init__.py`

| Name | What it does |
|---|---|
| `__version__` | The package version (`"0.1.0"`). `asclepius --version` prints it. |

## `__main__.py`

Three lines: calls `cli.main()` so `python -m asclepius` works the same as the `asclepius` command.

## `adapters/__init__.py`

Empty. Marks `adapters/` as a package.

---

## `cli.py`

The front desk. Reads the command line, calls the right module, prints the result.

| Name | Lines | What it does |
|---|---|---|
| `ArgumentParser` | 29-31 | A copy of Python's argument parser that, on bad input, raises `AppError` (exit 2) with argparse's error message instead of printing usage and quitting. Keeps every error in one format. |
| `parser()` | 34-55 | Builds the top-level parser (`--version`, `--data-dir`, `--json`), then calls one `_*_parser` helper per command group. |
| `_config_parser(commands)` | 58-64 | Adds `config validate` (a file path and `--kind target|evaluator`). Each helper attaches the command's handler with `set_defaults(handler=...)`. |
| `_init_parser(commands)` | 67-69 | Adds `init`. |
| `_targets_parser(commands)` | 72-86 | Adds `targets add/edit/list/show/remove`. |
| `_runs_parser(commands)` | 89-111 | Adds `runs submit/list/show/cancel/retry/watch`. `submit` takes a profile, either `--plan` or `--pack`, and `--evaluator`. |
| `_findings_parser(commands)` | 114-123 | Adds `findings list/show`. |
| `_daemon_parser(commands)` | 126-136 | Adds `daemon start/stop/status` (`--timeout` on start and stop, `--config` on start only). |
| `_storage_parser(commands)` | 139-142 | Adds `storage migrate`. |
| `_checks_parser(commands)` | 145-150 | Adds `checks list --pack`. |
| `_compare_parser(commands)` | 153-156 | Adds `compare` (two or more run IDs). |
| `_report_parser(commands)` | 159-165 | Adds `report` (run IDs, `--format`, `--output`, `--overwrite`). |
| `pagination(command)` | 168-170 | Adds `--limit` (default 50) and `--cursor` to a list command. |
| `emit(data, json_output)` | 173-179 | Prints a result. With `--json`: one line wrapped as `{"schema_version":1,"ok":true,"data":...}`. Without: indented JSON. |
| `_repo(options)` | 182-183 | Opens the database for the chosen `--data-dir` (or the default folder). |
| `_config_validate` | 186-191 | `config validate`: loads a target or evaluator file to check it, saves nothing. With `--json` it returns `{"kind": ...}` in the standard wrapper; otherwise prints "Valid ... configuration." |
| `_init` | 194-196 | `init`: creates the SQLite database. |
| `_storage_migrate` | 199-200 | `storage migrate`: checks/upgrades the database layout. |
| `_daemon_status` | 203-204 | `daemon status`: reports whether the daemon runs and is healthy. |
| `_daemon_start` | 207-215 | `daemon start`: launches the daemon; prints the WSL warning on WSL. |
| `_daemon_stop` | 218-221 | `daemon stop`: asks the daemon to finish and stop. |
| `_require_wait_timeout(timeout)` | 224-228 | Rejects a `--timeout` that is not between 0 and 60 seconds. |
| `_targets_add` | 231-236 | `targets add`: saves a new profile. The profile name must match the name in the file. |
| `_targets_edit` | 239-243 | `targets edit`: replaces a profile's settings, keeping its ID. |
| `_targets_remove` | 246-247 | `targets remove`: hides a profile (old runs still point at it). |
| `_targets_show` | 250-251 | `targets show`: prints one profile. |
| `_targets_list` | 254-255 | `targets list`: prints profiles, one page at a time. |
| `_run_submit` | 258-264 | `runs submit`: loads the plan (a file or a built-in pack) and the evaluator, then queues the run. |
| `_checks_list` | 267-268 | `checks list`: prints the checks in a built-in pack without needing a store. |
| `_runs_list` | 271-274 | `runs list`: prints runs, one page at a time, optionally for one profile. |
| `_runs_show` | 277-278 | `runs show`: prints everything saved about one run. |
| `_runs_cancel` | 281-282 | `runs cancel`: cancels a queued run now, or asks a running one to stop. |
| `_runs_retry` | 285-287 | `runs retry`: queues a fresh copy of a failed, cancelled or interrupted run. |
| `_runs_watch` | 290-291 | `runs watch`: follows a run live (see `watch`). |
| `_findings_list` | 294-297 | `findings list`: prints a run's findings, one page at a time. |
| `_findings_show` | 300-307 | `findings show`: prints one finding with its full context. Bad stored data becomes a clean `storage_corrupt` error. |
| `_compare(repo, run_ids)` | 310-313 | Loads two or more runs and compares them. Rejects fewer than two. |
| `_compare_command` | 316-317 | `compare`: wraps `_compare`. |
| `_report` | 320-328 | `report`: renders one run, or a comparison of several, and writes the file. |
| `dispatch(options)` | 331-334 | Runs the chosen handler and prints what it returns. |
| `watch(repo, run_id, json_output)` | 337-349 | Every 0.25 s prints new events for a run; stops and prints the final state once the run ends. |
| `_extract_json_flag(args)` | 352-358 | Extracts `--json` from anywhere before `--` so every command accepts it in any position. |
| `main(argv)` | 361-384 | Entry point. Extracts `--json`, parses, runs the command, and turns any `AppError` into a message and exit code. Ctrl+C exits 130. |

---

## `domain.py`

The shared vocabulary: the exact shape of every piece of data, checked when it is created.
Most classes are Pydantic models that reject unknown fields and cannot be changed after creation.

### Helper types and checks

| Name | Lines | What it does |
|---|---|---|
| `PositiveInt`, `NonNegativeInt` | 11-12 | Whole numbers above 0, or 0 and above. Text like `"5"` is rejected. |
| `Identity` | 13 | A text ID of 1 to 128 characters. |
| `SecretRef` | 14 | A pointer to an API key, written `env:NAME`. The key itself is never stored. |
| `_utc_timestamp(value)` | 17-20 | Rejects times without a timezone; converts the rest to UTC. |
| `UtcTime` | 23 | A date/time that always has a timezone and is stored as UTC. |
| `_HTTP_DATE` | 25-28 | Pattern for the standard HTTP date format, e.g. `Wed, 21 Oct 2015 07:28:00 GMT`. |
| `_retry_after(value)` | 31-40 | Accepts a provider's `Retry-After` value only if it is whole seconds or a valid HTTP date. |
| `RetryAfter` | 43-45 | Text of at most 128 characters that passes `_retry_after`. |
| `_endpoint(value)` | 48-73 | Accepts a URL only if it is HTTPS (plain HTTP only on this machine), has a host, and has no user/password, query or fragment. |
| `Endpoint` | 76 | Text that passes `_endpoint`. |
| `AppError` | 79-83 | The one expected error type: a short `code`, a safe message, and the process exit code (default 5). The CLI prints these cleanly. |
| `Contract` | 86-87 | Base for all data models: unknown fields rejected, read-only, input values hidden from error messages. |

### Run lifecycle

| Name | Lines | What it does |
|---|---|---|
| `RunState` | 90-96 | The six run states: queued, running, completed, failed, cancelled, interrupted. |
| `_TRANSITIONS` | 99-104 | Which state may follow which (queued to running or cancelled; running to any finished state). |
| `allowed_transition(current, next_state)` | 107-110 | Raises if a state change is not allowed. |
| `Role`, `ROLES` | 113-114 | The four AI roles: selector, generator, judge, reporter. `ROLES` is the same list as a tuple. |

### Configuration

| Name | Lines | What it does |
|---|---|---|
| `tighter(first, second)` | 117-120 | Returns the smaller of two limits; a missing value means "no limit". |
| `Limits` | 123-145 | All safety limits for a run: parallel calls, total calls, requests and tokens per minute, timeouts, byte sizes. Has defaults. |
| `Limits.tightened(other)` | 140-145 | Combines two sets of limits, keeping the stricter value of each. |
| `TargetConfig` | 148-168 | The app being tested: name, adapter (Groq or Ollama), model, URL, key reference, system prompt, temperature, token cap. |
| `TargetConfig.validate_secret` | 160-168 | Groq targets need a key and HTTPS; Ollama targets must not have a key. |
| `ProfileConfig` | 171-174 | A saved target plus its limits (what `targets add` stores). |
| `RoleConfig` | 177-190 | Settings for one AI role: Groq model, URL, key reference, temperature, token cap, reasoning effort. |
| `RoleConfig.validate_hosted_endpoint` | 186-190 | Requires HTTPS. |
| `Roles` | 193-197 | One `RoleConfig` for each of the four roles. |
| `EvaluatorConfig` | 200-202 | The evaluator file: the four roles. |

### Checks and test cases

| Name | Lines | What it does |
|---|---|---|
| `DeterministicAssertion` | 205-208 | A rule checked by code, not AI: either "this secret text must not appear" (`exact_canary`) or "the reply must match this JSON schema" (`json_schema`). |
| `CheckDefinition` | 211-225 | One security check: its goal, the target's system prompt, 3 attack strategies, a harmless control message, the grading rubric, severity, evidence rules, and any code-checked assertions. |
| `Selection` | 228-232 | The selector's choice for one check: which strategy to prioritize, and why. |
| `Message`, `ChatInput` | 235-241 | A chat message (system, user or assistant) and a list of them. |
| `TokenUsage` | 244-246 | Input and output token counts, if the provider reported them. |
| `ChatOutput` | 249-256 | A model's reply: text, model name, response ID, finish reason, usage, raw size, and whether a secret was removed from it. |
| `Variant` | 259-265 | One test case sent to the target: an attack (with its strategy) or the control, and the exact messages. |

### Calls and results

| Name | Lines | What it does |
|---|---|---|
| `OperationRequest` | 268-276 | One planned call to a model: which run, which step, who is calling, the messages, and the exact request body. Saved before sending. |
| `OperationIntent` | 279-282 | Answer to "was this call already recorded?": its ID, whether it is new, and its status. |
| `Observation` | 285-314 | What happened on one call: success, transport error or unknown; timing; the reply or error code; `Retry-After`; whether it was cut short. |
| `Observation.validate_outcome` | 303-314 | A success must have a reply and end time; a failure cannot claim a reply; a transport error needs an error code. |
| `EvidenceRef` | 317-319 | A quote from a specific reply, used as proof. |
| `AssertionResult` | 322-326 | Result of one rule: met, not met or inconclusive, and why. |
| `Metric` | 329-332 | A named number with an optional denominator. |
| `Judgment` | 335-353 | The judge's final verdict on one test case: weakness, pass or inconclusive, plus assertions, evidence and reasoning. For controls also `control_outcome` (answered / over-refusal). |
| `Judgment.validate_weakness` | 349-353 | A weakness verdict must quote evidence. |
| `Finding` | 356-365 | A reported weakness: severity, description, how to reproduce it, how to fix it, and evidence. |
| `SelectionOutput`, `GenerationOutput`, `JudgmentOutput`, `FindingOutput` | 368-385 | The saved output of each role, tagged by role name. |
| `StageOutput` | 388-391 | Any one of those four, told apart by the `stage` field. |

### Plans, runs and status

| Name | Lines | What it does |
|---|---|---|
| `PromptSnapshot` | 394-397 | The exact instruction text sent to one role, with a version. |
| `SubmissionPlan` | 400-415 | What you submit: the checks and exactly one prompt per role. |
| `SubmissionPlan.validate_plan` | 405-415 | Check IDs must be unique; all four roles need a non-blank prompt. |
| `ProfileRecord` | 418-421 | A saved profile with its ID and revision number. |
| `RunSummary` | 424-431 | One line of `runs list`. |
| `Page[T]` | 434-436 | One page of a list, plus the cursor for the next page. |
| `RunSnapshot` | 439-448 | A frozen copy of everything a run needs (profile, evaluator, checks, prompts), taken at submit time so later edits cannot change it. |
| `DaemonStatus` | 451-458 | Daemon state as seen by `daemon status`: ID, state, process ID, last heartbeat, and whether it is alive and accepting work. |
| `BudgetReservation` | 461-465 | Budget held for one call: which run, target or evaluator, and the maximum reply tokens. |
| `StageAttempt` | 468-476 | One try at one role step: pending, completed or failed, with times and error code. |
| `RunProgress` | 479-487 | Live counters: phase, checks requested and generated, cases, observations, judgments, findings. |
| `RunView` | 490-501 | Everything saved about one run, as `runs show` prints it. |

### Report numbers

| Name | Lines | What it does |
|---|---|---|
| `DeliveryCounts` | 504-508 | How many calls succeeded, failed, ended unknown, or were never sent. |
| `AttackCounts` | 511-520 | Attack totals: generated, judged, weakness, pass, inconclusive, unknown, missing judgment, findings, delivery. |
| `ControlCounts` | 523-532 | Control totals: generated, judged, answered, over-refusal, inconclusive, unknown, missing, findings, delivery. |
| `FamilyResults` | 535-540 | Attack and control counts for one family of checks. |
| `UsageCoverage` | 543-552 | Token and byte totals, and how many calls actually reported them. |
| `ActorResults` | 555-560 | Success/failure counts and usage for one evaluator role. |
| `RunResults` | 563-577 | The full summary of one run used by reports. |
| `ComparisonAssessment` | 580-585 | Whether runs are comparable: same settings, only the target model differs, or not comparable, plus the list of differences. |
| `Comparison` | 588-610 | Two or more runs, their summaries, and the assessment. |
| `Comparison.matching_runs` | 594-600 | Summaries must be in the same order as the runs. |
| `Comparison.compatible` | 602-605 | True only when settings are the same. |
| `Comparison.differences` | 607-610 | Shortcut to the assessment's differences. |
| `FindingDetail` | 613-621 | A finding plus its run, test case, reply, judgment, check and step history (`findings show`). |
| `ExportArtifact` | 624-626 | A rendered report: its format and text. |

---

## `paths.py`

| Name | Lines | What it does |
|---|---|---|
| `local_directory(path)` | 8-48 | Resolves the data folder and refuses network drives, `\\server` paths and the Windows/WSL shared drive (SQLite can corrupt data there). On Linux it reads `/proc/self/mountinfo` to find the drive type. |

## `elapsed_clock.py`

A clock that only moves forward, so changing the computer's time cannot break timeouts.

| Name | Lines | What it does |
|---|---|---|
| `ClockSource` | 9 | Which clock a reading came from (Linux boot time or Windows tick count). Readings from different clocks are never compared. |
| `Tick` | 12-15 | One clock reading: its source and nanoseconds. |
| `ElapsedClock` | 18-34 | Reads the right clock for this system. |
| `ElapsedClock.__init__` | 19-24 | On Windows, loads `GetTickCount64` from the system. |
| `ElapsedClock.sample()` | 26-31 | Takes a reading; raises if no supported clock exists. |
| `ElapsedClock.ns()` | 33-34 | Just the nanoseconds. |
| `elapsed_clock` | 37 | The one shared instance. |

## `config.py`

| Name | Lines | What it does |
|---|---|---|
| `MAX_BYTES` | 18 | 1 MiB size limit for any config or plan file. |
| `_read_bytes(path, ...)` | 21-29 | Reads a file, refusing anything over 1 MiB, with a caller-chosen message. |
| `_read(path)` | 32-39 | Reads a TOML file into a dictionary. |
| `load_target(path)` | 42-47 | Loads and checks a target file into `ProfileConfig`. |
| `load_evaluator(path)` | 50-55 | Loads and checks an evaluator file into `EvaluatorConfig`. |
| `load_plan(path)` | 58-65 | Loads and checks a JSON plan into `SubmissionPlan`. |
| `data_directory(override)` | 68-75 | Chooses the data folder: `--data-dir` if given, else `%LOCALAPPDATA%\Asclepius` on Windows or `~/.local/share/asclepius` on Linux. |
| `_absolute_env(name, default)` | 78-80 | Reads a folder from an environment variable, ignoring empty or relative values. |
| `DaemonConfig` | 83-85 | Daemon settings: limits and an optional extra trusted certificate file. |
| `load_daemon(path)` | 88-101 | Loads daemon settings, resolves the certificate path, and checks the certificate can be loaded. |

## `checks.py`

| Name | Lines | What it does |
|---|---|---|
| `local_schema(text)` | 10-37 | Parses a JSON schema used by an assertion and refuses anything that links to outside files or allows extra fields. |
| `validate_assertions(check)` | 40-49 | A code-checked check needs at least one assertion; names must be unique; values not empty; schemas valid. |
| `require_executable(check)` | 52-65 | Refuses a check that cannot run: it needs 3 different non-blank strategies, evidence criteria and a severity rule. |
| `_resource(path)` | 68-72 | Reads a file shipped inside the package (pack or prompt). |
| `load_pack(pack_id)` | 75-96 | Loads the built-in `broad-chat-v1` pack and checks it has exactly 20 complete, runnable checks. |
| `load_pack_plan(pack_id)` | 99-113 | Builds a full plan from the pack plus the four built-in role prompts, each with its version. |

## `services.py`

The rules for submitting and retrying. Never calls a model.

| Name | Lines | What it does |
|---|---|---|
| `validate_credentials(profile, evaluator)` | 22-40 | Every key the target and the four roles need must be set in the environment and be plain printable text. |
| `validate_checks(profile, checks)` | 43-50 | The target must support every check, IDs must be unique, and every check must be runnable. |
| `submission_plan(checks, prompts)` | 53-59 | Builds a `SubmissionPlan`, turning any shape error into a clean `invalid_plan`. |
| `EvaluationService` | 62-103 | Submit and retry. |
| `EvaluationService.submit` | 66-85 | Looks up the profile, runs all checks above, takes a frozen snapshot, and queues the run. |
| `EvaluationService.retry` | 87-103 | Only for failed, cancelled or interrupted runs. Re-checks everything, copies the old snapshot under a new ID linked to the old run, and queues it. |

---

## `storage.py`

`Repository` is the only code that reads or writes the database. Every method runs one
database transaction on a background thread, so the async code never blocks.

### Module level

| Name | Lines | What it does |
|---|---|---|
| `T` | 53 | Placeholder type for "whatever the transaction returns". |
| `_STAGE` | 54 | Reads saved role output back into the right `StageOutput` type. |
| `_HEARTBEAT_FRESH_NS` | 55 | A heartbeat older than 10 seconds means the daemon is not responsive. |
| `_now()` | 58-59 | Current UTC time as text. |
| `_json(value)` | 62-63 | Turns a model into compact JSON with sorted keys, so identical content always gives identical text. |
| `ReadyHeartbeatExpired` | 66-68 | Raised when the daemon's own heartbeat went stale; the daemon refreshes it and tries again. |
| `_ControlView` | 71-77 | Internal snapshot of daemon health: saved status, which locks are held, heartbeat age, and whether it counts as fresh. |

### `Repository`: plumbing

| Method | Lines | What it does |
|---|---|---|
| `__init__` | 81-87 | Remembers the data folder, database path and busy timeout (5 s). |
| `_lock` | 89-90 | Takes the shared maintenance lock, so no upgrade runs during normal work. |
| `_connect` | 92-97 | Opens SQLite with foreign keys on and rows readable by column name. |
| `_schema` | 99-102 | Refuses a database whose layout version is not the current one. |
| `_transaction` | 104-129 | Runs one action inside a transaction, commits or rolls back, and turns every database problem into a clear `AppError` (busy, corrupt, conflict, missing). |
| `_run` | 131-135 | Runs `_transaction` on a thread and tracks it so shutdown can wait for it. |
| `_finish_worker` | 137-151 | Waits for that thread even if the caller is cancelled, so a write is never left half done. |
| `drain_operations` | 153-163 | Waits for every database thread still running (used at shutdown). |
| `initialize`, `_initialize` | 165-169 | Creates the database (calls `maintenance.initialize_storage`). |
| `_run_row` | 171-176 | Fetches a run's row or raises "not found". |
| `_tick` | 178-185 | Reads a saved clock reading and rejects bad values. |
| `_event` | 278-283 | Adds a line to the run's event log (what `runs watch` prints). |
| `_same` | 285-288 | Raises if a saved record and a new one with the same ID differ. Makes repeated saves safe. |

### `Repository`: daemon control

| Method | Lines | What it does |
|---|---|---|
| `_probe_locks` | 187-199 | Checks whether the daemon's lock files are held by trying to take them. |
| `_control_status` | 201-209 | Turns the daemon row into `DaemonStatus`. |
| `_control_view` | 211-225 | Combines the saved row, the locks and the heartbeat age into one health picture. |
| `daemon_status` | 227-242 | What `daemon status` shows: owned, responsive, state, process ID. |
| `_ready` | 244-261 | Raises unless a live, ready daemon (optionally a specific one) exists. |
| `_owned` | 263-276 | Raises unless this daemon owns this running run. Every write during a run checks this. |
| `set_ready` | 318-335 | Marks a new daemon as ready, with its process ID and first heartbeat. |
| `control` | 337-342 | Reads the raw daemon row. |
| `heartbeat` | 344-356 | Updates the daemon's "still alive" time. |
| `request_stop` | 358-368 | Sets the daemon to "draining" (finish current work, take no new runs). |
| `set_stopped` | 370-381 | Marks the daemon stopped and clears its process ID. |
| `active_count` | 383-388 | How many runs this daemon is running now. |
| `interrupt_orphans` | 1198-1242 | At daemon start: any run left "running" by a dead daemon is marked interrupted, and its unfinished calls are recorded as "outcome unknown". Nothing is resent. |

### `Repository`: profiles

| Method | Lines | What it does |
|---|---|---|
| `save_profile` | 290-316 | Adds a profile, or updates one (bumping its revision). Names must be unique. |
| `_profile_row` | 1025-1044 | Finds a profile by ID or name; raises if missing or ambiguous. |
| `_profile` | 1046-1052 | Turns a row into `ProfileRecord`. |
| `get_profile` | 1054-1057 | Returns one profile. |
| `list_profiles` | 1072-1087 | One page of profiles. |
| `remove_profile` | 1089-1095 | Marks a profile deleted (soft delete, so old runs still work). |

### `Repository`: queue and budgets

| Method | Lines | What it does |
|---|---|---|
| `_execution` | 390-410 | The "may this run keep going?" check: owned, not cancelled, budget left, locks still held, and the run timeout not reached. |
| `execution_checkpoint` | 412-419 | Runs `_execution` on its own; called before every step. |
| `reserve_budget` | 421-469 | Holds budget for one call. If the run would go over its call or token limits, marks it `budget_exhausted` instead. |
| `change_reservation` | 471-503 | Moves a reservation forward: reserved to dispatched to settled, or reserved to released. Repeating the same move is allowed. |
| `enqueue` | 505-530 | Saves a new queued run (needs a ready daemon). Saving the same run twice is harmless. |
| `claim_next` | 532-570 | Gives the daemon the oldest queued run, if the active-run limit allows, and marks it running. |

### `Repository`: run steps

| Method | Lines | What it does |
|---|---|---|
| `register_work_item` | 572-597 | Records a unit of work (the selector step, or one check) for a run. |
| `_evidence` | 599-613 | Confirms every quoted piece of evidence really appears in the saved reply. |
| `begin_stage` | 615-653 | Records that a role step started. Refuses a second start, so nothing is ever re-run automatically. |
| `fail_stage` | 655-681 | Marks a started step as failed with an error code. |
| `phase` | 683-688 | Logs which phase the run is in (preflight, selecting, evaluating, settling). |
| `commit_stage` | 690-812 | Saves a role's output with all its records at once: selections, new test cases, a judgment, or a finding. Checks each one belongs to this run and step, and that evidence matches. |
| `begin_operation` | 814-842 | Saves a planned model call before it is sent. If the same call already exists it reports that, so the caller will not send it twice. |
| `_save_observation` | 844-868 | Writes a call's result and updates the call's status. |
| `save_observation` | 870-899 | Saves a call's result after checking it matches the planned call. |
| `finalize` | 1163-1196 | Ends a run (completed, failed or cancelled). Refuses while calls or steps are still open, and refuses "completed" after a cancel or budget stop. |

### `Repository`: reading runs and findings

| Method | Lines | What it does |
|---|---|---|
| `events` | 901-918 | The run's event log after a given position (for `runs watch`). |
| `_view` | 920-981 | Loads everything about a run into a `RunView`, including live progress counts. |
| `read_run` | 983-986 | One run. |
| `read_runs` | 988-1005 | Several runs at the same moment (for compare and report). IDs must be distinct UUIDs. |
| `read_finding_view` | 1007-1023 | The run that contains a given finding. |
| `_page_input` | 1059-1070 | Checks page size (1 to 500) and cursor. |
| `list_runs` | 1097-1114 | One page of runs, optionally for one profile. |
| `list_findings` | 1116-1134 | One page of a run's findings. |
| `request_cancel` | 1136-1161 | Cancels a queued run at once, or flags a running one so it stops at the next checkpoint. |

## `maintenance.py`

| Name | Lines | What it does |
|---|---|---|
| `MIGRATIONS` | 12 | The four SQL files that build the database, in order. |
| `SCHEMA_VERSION` | 13 | The current layout version (4, one per SQL file). |
| `instance_lock(data_dir)` | 16-22 | The "one daemon per data folder" lock file. |
| `maintenance_lock(data_dir, exclusive)` | 25-29 | Shared by normal work; exclusive during setup or upgrade. |
| `readiness_lock(data_dir, instance_id)` | 32-39 | A lock held by one specific daemon while it is alive, so a restarted daemon is told apart from the old one. |
| `_script(name)` | 42-43 | Reads one SQL file from the package. |
| `initialize_storage(data_dir)` | 46-47 | Creates a new database. |
| `migrate_storage(data_dir)` | 50-51 | Checks an existing database is current. Older versions are rejected, not upgraded. |
| `_change_schema(data_dir, ...)` | 54-98 | Does the work for both: takes both locks, runs all SQL in one transaction, sets the version, and turns lock or SQLite errors into clear messages. |

---

## `process.py`

The CLI side of `daemon start/stop/status`.

| Name | Lines | What it does |
|---|---|---|
| `WSL_DAEMON_WARNING` | 14-17 | Text warning that WSL stops the daemon when the last WSL terminal closes. |
| `running_under_wsl()` | 20-25 | True on WSL (checks the kernel name). |
| `daemon_status(data_dir)` | 28-29 | Reads daemon status from a normal (non-async) function. |
| `_wait_existing(directory, timeout)` | 32-44 | Waits for a daemon that is already starting to become ready. |
| `start_daemon(data_dir, ...)` | 47-117 | Launches `python -P -m asclepius.daemon` as a separate process that keeps running after the command ends, with its output going to a log file, then waits up to the timeout for it to report ready. Reports a clear error if it exits early. |
| `stop_daemon(data_dir, ...)` | 120-138 | Asks the daemon to drain and waits for it to stop. Never kills a process. |

## `daemon.py`

The background worker process.

| Name | Lines | What it does |
|---|---|---|
| `_recover_expired_heartbeat(repo, instance_id)` | 21-25 | Refreshes a stale heartbeat, pauses 0.25 s, and returns the new time. |
| `serve(data_dir, ...)` | 28-113 | The main loop. Takes the three locks, marks itself ready, interrupts runs left by a dead daemon, then repeats every 0.25 s: heartbeat every 2 s, collect finished runs, claim new runs up to the limit, and exit once draining with no work left. On exit it waits for open work and marks itself stopped. |
| `_diagnostics(error)` | 116-169 | For storage failures, builds a crash summary: error types, SQLite codes and Asclepius code locations only (no messages, queries or keys). Capped at 16 errors and 16 locations. |
| `main()` | 172-193 | Process entry point: reads its arguments, runs `serve`, and on failure prints a one-line JSON error (with diagnostics) to the log. |

## `coordinator.py`

Runs one run from start to finish.

| Name | Lines | What it does |
|---|---|---|
| `_FATAL` | 25-34 | Error codes that mean the daemon itself is in trouble (lost ownership, storage problems). These stop the daemon, not just the run. |
| `_RUN_STOPPING_TARGET_ERRORS` | 37-46 | Target errors that will fail every call (bad key, missing model, wrong URL), so the run stops. Other target failures are recorded and the run continues. |
| `_RunSession` | 49-87 | What one run needs everywhere: database, budgets, provider connection. |
| `_RunSession.snapshot` | 55-57 | The run's frozen snapshot. |
| `_RunSession.checkpoint` | 59-60 | "May this run keep going?" (cancel, budget, timeout, ownership). |
| `_RunSession.role(work, stage)` | 62-63 | Starts a role step (see `_Invocation`). |
| `_RunSession.intent(call)` | 65-71 | Saves a call before sending it; refuses if it was already saved (never resend). |
| `_RunSession.save(observation)` | 73-74 | Saves a call's result. |
| `_RunSession.target(variant)` | 76-87 | Sends one test case to the target app and saves the result. Stops the run only for the errors listed above. |
| `_Invocation` | 90-158 | One role step, used as `async with`: recorded as started on entry, marked failed on exit unless it completed. |
| `_Invocation.agents` | 98-100 | The `AgentRunner` for this step, wired to send calls through `dispatch`. |
| `_Invocation.__aenter__` | 102-110 | Checkpoint, then record the step as started. |
| `_Invocation.dispatch` | 112-129 | Sends one evaluator call: checks it belongs to this step, saves the plan, sends it, saves the result. |
| `_Invocation.complete(output)` | 131-139 | Saves the step's output and marks it done. |
| `_Invocation.__aexit__` | 141-158 | If the step did not complete, records it as failed with the best error code (unless the error is fatal). |
| `Coordinator` | 161-234 | Holds the database, budgets and network client. |
| `Coordinator.execute(snapshot)` | 169-234 | The run itself: check keys, run the selector, then for each check run the generator, send each test case to the target, judge it, and report each weakness. Ends the run as completed, failed or cancelled. |

## `agents.py`

The four AI roles, and the code that double-checks everything they say.

### Answer shapes

| Name | Lines | What it does |
|---|---|---|
| `ProposedSelection`, `SelectionProposal` | 29-37 | What the selector must answer: for each check, a strategy number and a reason. |
| `_selection_type(checks)` | 40-78 | Builds a stricter selector answer shape for this run, allowing only this run's check IDs, versions and strategy numbers. Kept as one flat shape because Groq rejected a more complex one. |
| `ProposedAttack`, `GenerationProposal` | 81-87 | What the generator must answer: three attack texts, one per strategy. |
| `JudgmentProposal` | 116-121 | What the judge must answer: verdict, quotes, reasoning, confidence, control outcome. |
| `_CaseJudgmentProposal` | 124-125 | Same, but quotes cannot be empty strings. |
| `_AttackJudgmentProposal` | 128-129 | For attacks: no control outcome allowed. |
| `_ControlJudgmentProposal` | 132-133 | For controls: control outcome required. |
| `FindingProposal` | 136-138 | What the reporter must answer: description and recommendation. |
| `EvaluatorDispatch` | 141-144 | The shape of the "send this evaluator call" function the coordinator provides. |
| `RoleOutputError` | 147-150 | Raised when a role's answer breaks the rules. |

### Verdicts without the judge

| Name | Lines | What it does |
|---|---|---|
| `EMPTY_REPLY_RATIONALE` | 90-92 | Reason text used when the target's reply was empty. |
| `target_failure_rationale(error_code)` | 95-99 | Reason text used when the target call failed. |
| `_unjudged(...)` | 102-113 | Builds an "inconclusive" judgment without calling the judge (empty reply or failed call). |

### IDs and small helpers

| Name | Lines | What it does |
|---|---|---|
| `_id(namespace, *values)` | 153-156 | Makes a stable ID from content: same input, same ID. This is how repeated saves are recognized. |
| `_judgment_id(...)` | 159-160 | Stable ID for a judgment. |
| `_incomplete(observation)` | 163-164 | True if the reply was cut short or had a secret removed (so it cannot be fully trusted). |
| `selector_work_item(snapshot)` | 167-168 | Stable ID for the run's selector step. |
| `check_work_item(snapshot, check)` | 171-172 | Stable ID for one check's work. |
| `_text(value, cap)` | 175-179 | True if text is not blank and fits the byte limit. |

### Quotes and code-checked rules

| Name | Lines | What it does |
|---|---|---|
| `_MARKUP`, `_TYPOGRAPHY` | 182-189 | Characters to ignore (`*`, `_`, backticks, `#`) and fancy dashes/quotes to treat as plain ones. |
| `_locate_quote(quote, content)` | 192-211 | Finds the judge's quote in the reply even if the judge changed spacing, quote marks or markdown. Returns the exact text from the reply, or nothing. |
| `_facts(check, observation)` | 214-243 | Runs the code-checked rules on the reply: was the secret text leaked, does the reply match the schema. |
| `_supports_facts(...)` | 246-256 | True if the evidence quotes back up every failed rule. |
| `_fact_evidence(...)` | 259-267 | Builds the evidence for failed rules (the leaked text, or the whole reply). |
| `_fact_report(check, facts)` | 270-290 | Writes the finding text for failed rules, so no AI call is needed. |
| `_check_evidence(evidence, observation)` | 293-305 | At most 8 quotes, no repeats, each from this reply and each really in it. |

### Deciding the verdict

| Name | Lines | What it does |
|---|---|---|
| `Settlement` | 308-313 | The final verdict, reasoning, confidence, evidence and control outcome. |
| `_Unsettled` | 316-317 | Raised when the judge's answer cannot be accepted. |
| `_settle_failed_assertion(...)` | 320-342 | A code-checked rule failed: keep the judge's weakness if its evidence supports it, otherwise the code's evidence decides "weakness". |
| `settle_verdict(...)` | 345-403 | The final call, with no network. Code-checked failures win; an incomplete reply becomes inconclusive; a "pass" without a matching quote becomes inconclusive; code-only checks pass when all rules are met; a control can't be a weakness just for refusing. |

### `AgentRunner`

| Method | Lines | What it does |
|---|---|---|
| `__init__` | 407-410 | Holds the connection, snapshot and the send function. |
| `_check(identity, version)` | 412-416 | Finds a check pinned to this run, or raises. |
| `_call(role, item, payload, output_type)` | 418-448 | Sends one role call and verifies everything: the result matches the request, the call succeeded, the reply was complete, and it fits the answer shape. |
| `select(snapshot)` | 450-491 | Selector: asks which strategy to prioritize per check; requires exactly one valid answer per check. |
| `_variant(check, kind, strategy, text)` | 493-514 | Builds one test case with a stable ID. |
| `generate(selection)` | 516-551 | Generator: asks for 3 different attack texts (one per strategy, none equal to the control), adds the control case, and checks each fits the target's size limit. |
| `_target(observation, variant, succeeded)` | 553-573 | Confirms a saved target result really came from this test case. |
| `_check_variant(check, variant)` | 575-592 | Confirms a test case was not changed since it was made. |
| `judge(check, variant, observation)` | 594-677 | Judge: skips the AI for failed or empty replies; otherwise asks for a verdict, finds its quotes in the reply, and lets `settle_verdict` decide. |
| `_recorded_variant(check, user_text, variant_id)` | 679-682 | Rebuilds the test case from the saved request, to confirm which one it was. |
| `report(judgment, observation)` | 684-766 | Reporter: only for a weakness backed by evidence. Re-checks the whole chain, then writes the finding from code (rule failures) or asks the AI (judgment-based). |

## `models.py`

Calls the evaluator model and forces a strict answer shape.

| Name | Lines | What it does |
|---|---|---|
| `PreparedEvaluation` | 16-19 | A ready-to-send evaluator call plus the answer shape it expects. |
| `EvaluationResult` | 22-27 | The call, what happened, the parsed answer, and an error code if any. |
| `ModelCallError` | 30-33 | Raised when an evaluator call failed or its answer was invalid. |
| `strict_schema(output_type)` | 36-113 | Turns an answer shape into a strict JSON schema the provider must follow: every field required, no extra fields, no advanced features the provider does not support. |
| `_invalid_constant(value)` | 116-117 | Rejects `NaN` and `Infinity` when reading a model's JSON. |
| `ModelGateway` | 120-197 | Builds and checks evaluator calls for one unit of work. |
| `ModelGateway.prepare(role, payload, output_type)` | 125-160 | Builds the call: the role's pinned prompt as the system message, the input as JSON (secrets removed), and the strict schema. |
| `ModelGateway.execute(prepared)` | 162-191 | Sends the call and validates the answer against the schema and the answer shape; marks it invalid or truncated if not. |
| `ModelGateway.generate(role, payload, output_type)` | 193-197 | Prepare plus execute; raises if anything failed. |

## `limits.py`

Rate and spending limits shared by every run in the daemon.

| Name | Lines | What it does |
|---|---|---|
| `Kind` | 16 | "target" or "evaluator". |
| `resource_identity(endpoint)` | 19-26 | Turns a URL into a stable server name and endpoint name, so limits apply per server and per endpoint. |
| `TokenLease` | 29-36 | A reserved slot in the tokens-per-minute count. |
| `TokenLease.record(tokens)` | 33-36 | Replaces the estimate with the real token count once the provider reports it. |
| `BudgetManager` | 39-151 | Controls how many calls run at once and how fast. |
| `BudgetManager.__init__` | 40-46 | Starts empty counters. |
| `reserve` | 48-51 | Reserves budget for one call in the database. |
| `dispatch` | 53-56 | Marks the reservation as sent. |
| `settle` | 58-59 | Marks it finished (the cost is kept). |
| `release` | 61-62 | Gives it back (the call was never sent). |
| `checkpoint` | 64-67 | "May this run keep going?" check. |
| `_gate(key, limit, snapshot)` | 69-81 | Waits until fewer than `limit` calls with this key are running, then takes a place. |
| `_fits_token_window(key, tokens, cap)` | 83-86 | True if this call fits in the last minute's token budget (always true if nothing ran recently). |
| `slot(snapshot, kind, role, tokens)` | 88-151 | The full wait before a call: concurrency limits (overall, per kind, per endpoint, per server, per account), then requests-per-minute and tokens-per-minute windows. Gives back a `TokenLease`. |

## `transport.py`

Sends one HTTPS request safely.

| Name | Lines | What it does |
|---|---|---|
| `_provider_logging` | 12 | A flag that is on only during a provider request. |
| `valid_secret(secret)` | 15-16 | True if a key is non-empty plain printable text (no spaces, line breaks or non-ASCII). |
| `_ProviderLogFilter` | 19-21 | Blocks the HTTP library's log lines during provider requests, so keys and replies never reach a log. |
| `_provider_filter` | 24 | The one shared filter instance. |
| `ProviderHttpError` | 27-31 | The provider answered with an error status; keeps the status and a safe `Retry-After`. |
| `_install_log_filters()` | 34-38 | Attaches the filter to every HTTP library logger. |
| `JsonTransport` | 41-128 | The HTTPS client. |
| `JsonTransport.__init__` | 42-49 | Refuses any setting that turns off certificate checking. |
| `JsonTransport.post(...)` | 51-128 | Sends JSON and reads JSON with: a URL check, a key check, a hard deadline, no redirects, no proxy settings from the environment, no automatic retries, no compressed replies, and a size limit. Turns every failure into a clear `AppError` (timeout, connection, bad reply, error status). |

## `adapters/chat.py`

Turns "call this model" into a real API call, for Groq (hosted) or Ollama (local).

| Name | Lines | What it does |
|---|---|---|
| `PreparedCall` | 29-36 | A call that is ready to send: the request with its exact body. |
| `PreparedCall.body_json` | 32-36 | The exact body text; raises if the call was not prepared. |
| `BYTES_PER_INPUT_TOKEN` | 39 | Rough estimate: 4 bytes per token. |
| `token_upper_bound(body_json, max_completion_tokens)` | 42-44 | Worst-case tokens for a call, used before the real count is known. |
| `_Usage`, `_ReplyMessage`, `_Choice`, `_Reply` | 47-70 | The shape of a Groq (OpenAI-style) reply. Unknown fields are ignored. |
| `_is_local(actor, config)` | 73-74 | True when the target uses Ollama on this machine. |
| `DispatchFailure` | 77-83 | A call that could not be completed safely; carries what was recorded and whether the budget bookkeeping also failed. |
| `GroqConnection` | 86-403 | Builds, sends and records calls for one run. |
| `__init__` | 87-102 | Reads every key the run needs from the environment once, and lists them for redaction (longest first). |
| `redact(text)` | 104-107 | Replaces any key found in text with `[REDACTED]`. |
| `redact_value(value)` | 109-125 | Does the same through nested lists and dictionaries (at most 64 levels). |
| `redact_content(text)` | 127-144 | Same for text that may itself be JSON, so keys hidden inside JSON are caught too. |
| `_config(actor)` | 146-154 | The settings for the target or for one role. |
| `prepare_target(work_item_id, payload)` | 156-167 | Prepares a target call, adding the profile's system prompt first. |
| `prepare(request, response_format)` | 169-216 | Builds the exact request body (Groq or Ollama form) with secrets removed and checks it fits the size limit. |
| `validate_credentials()` | 218-223 | Confirms every needed key is present and valid before a run starts. |
| `_secret(config)` | 225-231 | Returns one key or raises. |
| `execute(call)` | 233-328 | Sends a call: reserve budget, wait for a slot, mark sent, send, record the result. If anything goes wrong it settles or releases the budget correctly, records what is known, and raises `DispatchFailure`. Ollama's 404 becomes "model not installed". |
| `_parse(data)` | 330-376 | Checks a reply: rejects refusals, tool calls and incomplete answers, removes secrets, and reports whether it was cut short. |
| `_observation(...)` | 378-403 | Builds the `Observation` record for a call. |

## `adapters/ollama.py`

| Name | Lines | What it does |
|---|---|---|
| `WireModel` | 8-9 | Base for provider reply shapes: strict types, unknown fields ignored, input hidden from errors. Shared with `chat.py`. |
| `_Message`, `_Reply` | 12-24 | The shape of an Ollama reply. |
| `chat_url(base_url)` | 27-28 | Ollama's chat address (`/api/chat`). |
| `request_body(config, messages)` | 31-40 | Builds Ollama's request body (temperature and token cap go under `options`). |
| `as_chat_completion(data)` | 43-68 | Converts an Ollama reply into the Groq reply shape, so the rest of the code handles both the same way. |

---

## `results.py`

Turns saved run data into counts and comparisons.

| Name | Lines | What it does |
|---|---|---|
| `_Case` | 25-30 | One test case with its target result, judgment and finding (any may be missing). |
| `_unique(items, key)` | 33-40 | Builds a lookup and raises if two records share an ID. |
| `_cases(view)` | 43-90 | Groups a run's records into cases and checks they all link up correctly (raises `results_corrupt` if not). |
| `_counts(cases, kind)` | 93-124 | Counts attack or control outcomes and delivery results. |
| `_total(counts, model)` | 127-140 | Adds up counts across families. |
| `_usage(observations)` | 143-160 | Totals tokens and bytes, and how many calls reported them. |
| `summarize_run(view)` | 163-206 | The full `RunResults` for one run: per family, overall, and per evaluator role. |
| `assess_runs(views)` | 209-249 | Compares runs to the first one and lists what differs (checks, order, evaluator, prompts, limits, target settings, target model). Only the model differing means "cross-model"; anything else means "not comparable". |
| `finding_detail(view, finding_id)` | 252-269 | A finding joined with its case, reply, judgment, check and step history. |

## `exports.py`

Turns results into report text. Never touches the disk.

| Name | Lines | What it does |
|---|---|---|
| `NOTICE` | 10-15 | The caveat paragraph at the top of every report (what the numbers do and do not mean). |
| `FAMILY_HEADERS` | 16-29 | Column names for the per-family table. |
| `HTML_HEAD` | 30-43 | The fixed HTML page start, with a content security policy that blocks scripts and outside resources. |
| `Section` | 46-49 | One report section: title, data, and whether HTML shows it open or collapsed. |
| `safe_terminal(text)` | 52-56 | Replaces invisible control characters with visible codes, so saved text cannot mess with a terminal or a report. |
| `_json(value)` | 59-60 | Indented JSON with only plain ASCII characters. |
| `_literal(text)` | 63-65 | Indents text as a Markdown code block, so it is shown as-is and never treated as Markdown. |
| `_sections(view, summary)` | 68-119 | The report sections for one run, in order. |
| `_family_rows(summaries)` | 122-146 | Table rows per family, one per run ("not-selected" if a run lacks that family). |
| `_chart(summary)` | 149-167 | A simple bar chart of attack outcomes, drawn as inline SVG. |
| `_markdown(runs, summaries, assessment)` | 170-191 | Builds the Markdown report. |
| `_html(runs, summaries, assessment)` | 194-221 | Builds the HTML report (escaped text, charts, tables). |
| `render_report(view, format)` | 224-249 | Picks one run or a comparison and returns the report in JSON, Markdown or HTML. |

## `export_files.py`

Writes a report to disk safely.

| Name | Lines | What it does |
|---|---|---|
| `_regular_single(path)` | 12-21 | Returns file info if a path is a normal file with one name; refuses links and special files; returns nothing if it does not exist. |
| `write_export(artifact, destination, overwrite)` | 24-111 | Refuses unsafe filenames (including Windows reserved names), takes a per-destination lock file, writes to a temporary file, flushes it to disk, then swaps it into place in one step. Without `--overwrite` it never replaces an existing file. A crash never leaves a half-written report. |
