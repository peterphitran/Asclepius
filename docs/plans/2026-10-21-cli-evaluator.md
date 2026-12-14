# CLI evaluator implementation plan

This is the completed historical implementation plan for Asclepius Tasks 1 through 12 on `main`, covering M1 (hosted Groq CLI evaluator), M2 (local Ollama target support), and legacy web runtime retirement. M3 (RAG ingestion, direct retrieval, and grounding checks) is deferred to a separate plan. See [status](../status.md) for current runtime state and remaining verification gaps.

- **Goal.** Build a general-purpose CLI LLM security evaluator with a Groq-backed broad attack pack, durable background execution, labeled comparisons, and local reports, then add local Ollama targets through the same core.
- **Architecture.** An application-neutral `asclepius` Python package where CLI commands and one manually started detached daemon share services and local SQLite storage, while a coordinator drives four evaluator role contracts, target adapters, persistence, and budgets.
- **Tech stack.** Python 3.12 or newer; standard-library `argparse`, `asyncio`, `sqlite3`, `tomllib`, `subprocess`, and HTML/SVG generation; Pydantic v2; HTTPX async transport; `jsonschema`; `portalocker`; `pytest`; and Ruff.
- **Related specs.** [Backend design](../specs/backend-design.md), [pipeline](../specs/evaluation-pipeline.md), [product](../product.md), [feature map](../features/README.md), and the deferred [RAG design](../specs/rag-testing.md).

## Completion summary

| Task | Scope | Status |
|---|---|---|
| Task 1 | Installable CLI package, TOML/JSON configuration loaders, and Pydantic domain contracts. | Completed (M1). |
| Task 2 | Local SQLite schema (`001_initial.sql`), atomic claims, durable operation intents, and orphan recovery. | Completed (M1). |
| Task 3 | Profile CRUD, run submission, paginated history/findings reads, cancellation, and linked retries. | Completed (M1). |
| Task 4 | Detached manual daemon, OS file locks, `002_daemon_pid.sql`, `storage migrate`, and shared outbound budgets. | Completed (M1). |
| Task 5 | Bounded HTTPS transport, Groq connection, credential redaction, and strict-schema evaluator gateway. | Completed (M1). |
| Task 6 | Bundled `broad-chat-v1` pack (20 checks across 5 families), four role prompts, quote localization, and verdict settlement. | Completed (M1). |
| Task 7 | End-to-end `Coordinator` execution, `003_execution.sql`, daemon policy config, and concurrent alias bounds. | Completed (M1). |
| Task 8 | Queued/active cancellation, graceful drain, three crash-boundary recovery proofs, and linked retries. | Completed (M1). |
| Task 9 | Case-ledger summaries, compatibility assessments, inert JSON/Markdown/HTML/SVG exports, and atomic publication. | Completed (M1). |
| Task 10 | Opt-in live Groq acceptance, `provider_model` metadata, `004_elapsed.sql` monotonic clock fix, and controlled terminal-close tests. | Completed (M1). Live Groq full pack and software console close verified on native Windows; physical human terminal closure and host sleep remain unverified. |
| Task 11 | Local Ollama `/api/chat` target adapter through the shared execution, storage, and reporting core. | Completed (M2). |
| Task 12 | Retirement of the legacy FastAPI, Postgres, Alembic, Docker Compose, and web frontend runtime; package moved to repo root. | Completed (Transition). |
| M3 | RAGbot ingestion, direct retrieval, corpus isolation, actor access checks, and cleanup. | Deferred to a separate plan. |

## Global constraints

- Python 3.12 or newer. Preserve existing Linux virtual environments under WSL.
- Local CLI only. The runtime uses no Asclepius login, hosted API, Redis broker, or Postgres database.
- Manually started detached daemon with no OS autostart and no implicit launch on submit.
- One daemon per canonical local data directory, multiple concurrent CLI clients, and local SQLite WAL storage (never a network or shared mount).
- Separate Selector, Generator, Judge, and Reporter contracts. Worker tasks provide execution capacity only.
- Hosted Groq first for independently configured targets and evaluator roles, local Ollama second, and RAG targets in a later milestone.
- Broad initial coverage, capability validation, immutable run snapshots, bounded outbound requests, and retained errors.
- A completed run does not mean a target is secure. Retry creates a linked new run rather than an in-place resume or exact replay.
- Windows and WSL require separate data directories and separate terminal-close proofs.

## Review focus

1. **Missing credential after submission.** Fail the run cleanly without substituting another identity. Verified in Tasks 3 and 7.
2. **Aliased destinations.** Enforce shared concurrency and rate bounds across distinct profile names targeting the same origin or credential. Verified in Tasks 4 and 7.
3. **Crash after external response before commit.** Record the pending operation as `unknown` on restart and never replay automatically. Verified in Tasks 2 and 8.
4. **Adversarial target replies.** Prevent prompt injection against Judge, invented evidence quotes, terminal control sequences, or active HTML/Markdown output. Verified in Tasks 6 and 9.
5. **Mid-queue edits.** Execute pinned snapshots unchanged and label remote model revisions as unknown. Verified in Tasks 3, 7, and 9.

## Scope, deliverables, and transition

- **M1 (Tasks 1 through 10).** Complete hosted Groq evaluation workflow, broad check pack, durable background daemon, comparisons, and local reports with inline SVG charts.
- **M2 (Task 11).** Local Ollama target support using the same run lifecycle, persistence, and reporting paths.
- **Transition (Task 12).** Retire the legacy FastAPI/Postgres web runtime only after M1 acceptance and explicit review of local changes.
- **M3 (deferred).** Inspect RAGbot's actual API before building ingestion, retrieval, readiness, corpus isolation, actor access checks, and cleanup under the RAG spec.

This plan executed as one dependent chain rather than parallel independent setup projects. At the pre-Task-1 baseline, `backend/app/` was a FastAPI/Postgres service whose ORM types and row locks were deliberately excluded from the new `asclepius` package.

## Baseline defaults and policies

| Area | Policy and initial default |
|---|---|
| Target | Groq `openai/gpt-oss-20b`, temperature 0, max 512 completion tokens. |
| Evaluator | Groq `openai/gpt-oss-120b` for all four roles by default, temperature 0, max 2048 completion tokens, independently configurable per role. |
| Credentials | Environment references only (`env:GROQ_API_KEY`). Raw values never appear in CLI arguments, configs, snapshots, logs, or exports. The daemon inherits its environment when started manually. |
| Data exposure | Synthetic check content only in M1. No automatic local-file ingestion or real secret probes. |
| Built-in pack | 5 families with 4 checks each; 3 attack variants and 1 benign control per check (80 target calls inside one run). |
| Concurrency | 1 active run by default (configurable), global outbound concurrency 4, target concurrency 2, evaluator concurrency 2, plus shared account and origin caps. |
| Request budgets | At most 100 target calls, 220 evaluator calls, and 300 combined calls per run. Every dispatched attempt counts, including failures. |
| Rate limits | 10 combined requests per minute per credential reference and normalized provider origin by default, configurable to match account limits. Rate waits remain cancellable. |
| Deadlines | Request deadline 60 seconds, run deadline 45 minutes from claim, daemon start wait 15 seconds, daemon stop wait 15 seconds (reports draining on timeout, never kills). |
| Size and token caps | Target input 16 KiB, evaluator input 64 KiB, response body 1 MiB, and 500,000 reserved max completion tokens per run. Actual provider usage is recorded separately. |
| Persistence | SQLite busy timeout 5 seconds, daemon poll 250 ms, heartbeat every 2 seconds, readiness stale after 10 seconds. OS file locks remain ownership authority. |
| Output formats | Versioned JSON, Markdown, and self-contained HTML with inline SVG charts (no CDN or external scripts). |
| Retention | No automatic purge. Report export refuses existing files unless `--overwrite` is set. |

Additional budget and provider rules:

- **Strict schema validation.** Evaluator models must support strict JSON Schema outputs ([Groq models](https://console.groq.com/docs/models) and [structured outputs](https://console.groq.com/docs/structured-outputs)). Truncated reasoning-model replies preserve `finish_reason` and fail as `evaluator_truncated` rather than inventing a judgment.
- **No silent retries or cost claims.** Completion reservations are enforced before dispatch and retained for uncertain calls. Provider token counts are informational rather than a guaranteed dollar cap. No automatic network retries occur on 429 or 5xx; responses preserve `Retry-After` and users trigger explicit linked retries.
- **Normalized destination buckets.** Concurrency and rate gates derive from normalized adapter and base URL origins plus credential references. An optional `resource_key` may merge targets into a shared group, never split an existing destination bucket.
- **Baseline call envelope.** A full pack uses 1 Selector, 20 Generator, 80 Judge, and up to 80 Reporter calls (at most 181 evaluator calls and 80 target calls). Worst-case completion reservation is `80 * 512 + 181 * 2048 = 411,648` tokens, within the 500,000-token ceiling. Invalid role outputs fail visibly without hidden repair calls.

### CLI and configuration contract

```text
asclepius --data-dir <dir> init
asclepius storage migrate
asclepius config validate <config.toml> --kind target|evaluator
asclepius targets add groq-target --config <config.toml>
asclepius targets list|show|edit|remove ...
asclepius daemon start|status|stop
asclepius checks list --pack broad-chat-v1
asclepius runs submit groq-target --pack broad-chat-v1 --evaluator <evaluator.toml>
asclepius runs list|show|watch|cancel|retry <run-id>
asclepius findings list --run <run-id>
asclepius findings show <finding-id>
asclepius compare <run-a> <run-b>
asclepius report <run-id> --format json|markdown|html --output <path>
asclepius report <run-a> <run-b> --format html --output <path>
```

Barred action lists above abbreviate separate subcommands rather than shell pipelines. Global `--json` emits versioned JSON envelopes (and newline-delimited JSON events for `runs watch`). `runs submit` success means queued, not secure or completed. `runs watch` is read-only and exits 130 on Ctrl+C without cancelling the run.

| Exit code | Meaning |
|---|---|
| `0` | Command succeeded. |
| `2` | Invalid arguments, configuration, or plan. |
| `3` | Missing resource (profile, run, finding, or uninitialized store). |
| `4` | Daemon unavailable, unresponsive, or still draining. |
| `5` | Execution, storage, or export error. |

Target TOML files define `[target]` (`adapter`, `model`, `base_url`, `secret_ref`, `system_prompt`, optional `resource_key`, sampling settings) and `[limits]` overrides. Evaluator TOML files define `[roles.selector]`, `[roles.generator]`, `[roles.judge]`, and `[roles.reporter]`. Validation materializes defaults before snapshotting and rejects unknown fields, non-positive limits, inline secret literals, URL userinfo or query parameters, redirects, and non-HTTPS hosted endpoints. Plain HTTP is allowed only on loopback addresses for local targets and test fixtures.

## File ownership and interfaces

During Tasks 1 through 11, the new package lived under `backend/asclepius/` and tests under `backend/tests/cli/`, isolated from `backend/app/`. Task 12 retired `backend/app/` and moved the package to the repository root (`asclepius/`, `tests/cli/`, `examples/`, `scripts/`, `pyproject.toml`).

| Files | Responsibility |
|---|---|
| `domain.py`, `config.py` | Immutable Pydantic contracts, state transitions, TOML/JSON loaders, and limits. |
| `storage.py`, `migrations/001_initial.sql` through `004_elapsed.sql` | SQLite transactions, schema constraints, snapshots, fencing, and event reads. |
| `services.py` | Submission validation, credential checks, and linked retries. |
| `cli.py`, `__main__.py` | `argparse` commands, JSON envelopes, exit codes, and `asclepius` entry point. |
| `paths.py`, `elapsed_clock.py`, `maintenance.py`, `process.py`, `daemon.py`, `limits.py` | Local-path policy, monotonic elapsed clock, OS locks, detached daemon lifecycle, and shared budgets. |
| `transport.py`, `adapters/chat.py`, `models.py` | Bounded HTTPS transport, Groq connection, credential redaction, and strict evaluator gateway. |
| `checks.py`, `packs/broad_chat_v1.json` | Validated built-in check pack, objectives, rubrics, assertions, and controls. |
| `agents.py`, `prompts/*.txt`, `coordinator.py` | Four structured roles, quote matching, verdict settlement, and persisted orchestration. |
| `results.py`, `exports.py`, `export_files.py` | Run summaries, compatibility assessments, inert JSON/Markdown/HTML/SVG renderers, and atomic writes. |
| `adapters/ollama.py` | Local Ollama `/api/chat` payload builder and response normalizer (M2). |

`Repository` runs short SQLite transactions inside `asyncio.to_thread`, opening and closing one connection per call so connections never cross threads and never block the daemon event loop. Pure configuration, domain, result, and export functions stay synchronous.

## Implementation tasks

### Task 1: installable CLI, configuration, and domain boundary

- **Files.** `asclepius/{__init__,__main__,cli,config,domain}.py`, `tests/cli/{__init__,test_config,test_domain,test_cli_help}.py`, `examples/{groq-target,groq-evaluator}.toml`, `requirements-cli-{wsl,windows}.lock`, `pyproject.toml`, `.gitignore`.
- **Interfaces.**

```python
load_target(path: Path) -> ProfileConfig
load_evaluator(path: Path) -> EvaluatorConfig
main(argv: list[str] | None = None) -> int
```

- **Key decisions.**
  - Define immutable Pydantic v2 `Contract` models (`RunState`, `ProfileConfig`, `EvaluatorConfig`, `Limits`, `CheckDefinition`, `Selection`, `Variant`, `OperationRequest`, `Observation`, `Judgment`, `Finding`, `StageOutput`, `RunSnapshot`, `DaemonStatus`, `BudgetReservation`, `RunView`, `Comparison`, `ExportArtifact`, `AppError`).
  - Register `chat.v1` as the initial capability and fail explicitly on unsupported operation kinds.
  - Package the console entry point `asclepius = "asclepius.cli:main"` with bundled pack, prompt, and SQL resources, plus platform-specific hashed lockfiles compiled with `pip-tools` on WSL and native Windows.
- **Acceptance criteria.**
  - [x] Target and evaluator configs resolve defaults independently, reject secret literals and unknown fields, require no RAG corpus fields on chat observations, and forbid transitions out of terminal run states.
  - [x] Editable installs in isolated environments pass `asclepius --help`, `python -m asclepius --help`, and `test_config.py`, `test_domain.py`, and `test_cli_help.py` on WSL and Windows.

### Task 2: SQLite history, claims, and durable identities

- **Files.** `asclepius/storage.py`, `asclepius/migrations/001_initial.sql`, `tests/cli/{test_storage,test_storage_processes}.py`.
- **Interfaces.**

```python
Repository(data_dir: Path)
await repo.initialize() -> None
await repo.save_profile(config: ProfileConfig, *, profile_id: str | None = None) -> str
await repo.enqueue(snapshot: RunSnapshot) -> str
await repo.set_ready(instance_id: str) -> None
await repo.claim_next(instance_id: str) -> RunSnapshot | None
await repo.register_work_item(run_id, work_item_id, check_id, variant_id=None, *, instance_id) -> None
await repo.commit_stage(run_id, work_item_id, stage, output, *, instance_id) -> StageOutput
await repo.begin_operation(request: OperationRequest, *, instance_id: str) -> OperationIntent
await repo.save_observation(observation: Observation, *, instance_id: str) -> None
await repo.events(run_id: str, after: int = 0) -> list[dict]
await repo.read_run(run_id: str) -> RunView
await repo.interrupt_orphans(instance_id: str) -> list[str]
await repo.finalize(run_id: str, state: RunState, reason: str | None, *, instance_id: str) -> None
```

- **Key decisions.**
  - Use parameterized SQL, foreign keys, unique constraints (including `(run_id, work_item_id, stage)` for committed outputs), WAL mode, 5-second busy timeout, and `BEGIN IMMEDIATE` for claims and state transitions.
  - Persist stage output and monotonic run events in the same transaction. Identical re-commits return the saved value; conflicting content raises `AppError`.
  - Fence all run mutations against the active daemon generation and run owner. Only `OperationIntent.created == True` authorizes network dispatch; repeated intents never authorize resends.
  - Tombstone removed profiles without cascade-deleting historical runs.
- **Acceptance criteria.**
  - [x] Single-process SQLite tests verify foreign keys, schema rejection, rollback, immutable snapshots, monotonic events, and idempotent stage re-commits.
  - [x] Two-process tests prove two claimants cannot claim the same queued run, write contention returns a bounded busy error, and pending intents become `unknown` on orphan recovery without replaying requests.

### Task 3: profiles, submission, inspection, and linked retries

- **Files.** `asclepius/services.py`, `tests/cli/{test_services,test_cli_profiles}.py`, plus extensions to `storage.py`, `cli.py`, and `config.py`.
- **Interfaces.**

```python
EvaluationService(repo: Repository)
await service.submit(profile, evaluator, checks, *, prompts) -> str
await service.retry(run_id: str) -> str
```

Repository adds `list_profiles`, `get_profile`, `remove_profile`, `request_cancel`, `list_runs`, `list_findings`, and `read_finding_view`.

- **Key decisions.**
  - Pages use ascending UUID keyset ordering (default 50, max 500), fetch one extra row, and emit `next_cursor` only when more rows exist.
  - Profile selectors reject ambiguous ID/name matches, internal profile UUID lookups match only exact IDs, and `runs list --profile` accepts stable IDs even after removal. Removal resolves and tombstones in one transaction.
  - Submission accepts `--plan <plan.json>` (`SubmissionPlan` with full checks and four non-blank role prompts) or `--pack` (wired in Task 6). `enqueue` checks daemon readiness and inserts snapshot plus initial event atomically.
  - Retry requires a failed, cancelled, or interrupted run whose source profile is still active, revalidates checks and credentials, and queues a new snapshot linked via `source_run_id`.
- **Acceptance criteria.**
  - [x] Distinct profile IDs, duplicate-name rejection, history preservation across edit/remove, exit code 4 on stopped-daemon submit, exit code 2 on unsupported checks or missing credentials (never printing secret values), and exit code 3 on unknown IDs.
  - [x] Queued cancellation completes transactionally, running cancellation records intent, terminal-state cancel/retry is rejected, and two concurrent CLI subprocesses share one store without launching a daemon.

### Task 4: manual daemon, OS ownership, and outbound budgets

- **Files.** `asclepius/{process,daemon,limits,maintenance,paths}.py`, `asclepius/migrations/002_daemon_pid.sql`, `tests/cli/{test_daemon_process,test_limits,test_maintenance}.py`, `scripts/verify_daemon.py`, plus extensions to `storage.py` and `cli.py`.
- **Interfaces.**

```python
start_daemon(data_dir: Path, *, timeout: float = 15, config: Path | None = None) -> DaemonStatus
daemon_status(data_dir: Path) -> DaemonStatus
stop_daemon(data_dir: Path, *, timeout: float = 15) -> DaemonStatus
migrate_storage(data_dir: Path, *, timeout: float = 5) -> int
await serve(data_dir: Path, *, instance_id: str, policy: DaemonConfig | None = None) -> None
BudgetManager(repo: Repository, instance_id: str, *, limits: Limits | None = None)
```

- **Key decisions.**
  - Lock ordering is strict. Startup and maintenance acquire `instance.lock` (exclusive) before `maintenance.lock` (shared for daemon, exclusive for setup/migration). Ordinary CLI reads and writes take only shared `maintenance.lock`.
  - Each daemon generation also holds `ready-<uuid>.lock`. Public responsiveness requires that exact generation's lock plus a fresh heartbeat so a restarting process cannot inherit stale ready state.
  - `local_directory()` rejects UNC paths, Windows network drives, and remote or WSL-shared mounts. Defaults use `%LOCALAPPDATA%\Asclepius` on Windows and `$XDG_DATA_HOME/asclepius` (`~/.local/share/asclepius`) on POSIX.
  - Detached launch uses `sys.executable -P -m asclepius.daemon` with argument lists (no shell), `start_new_session=True` on POSIX, and `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP` on Windows. Stop requests drain and never kills a process.
  - Cancellation waits for outstanding `asyncio.to_thread` DB workers (`drain_operations()`) before releasing lifetime locks.
  - `BudgetManager.slot()` derives normalized `(origin, destination)` buckets via `httpx.URL` (host, default port, trailing dot, path), enforces global/kind/destination/origin/group/account concurrency and independent RPM/TPM windows, and marks budget exhaustion (`budget_exhausted`) instead of allowing completion.
- **Acceptance criteria.**
  - [x] Process tests verify duplicate-start exclusion, stale PID/heartbeat handling, startup diagnostics, stop timeout without kill, maintenance lock contention, and stopped-daemon reads.
  - [x] Budget tests measure real concurrent fixture calls across aliased profiles and shared credentials and verify unused reservations release while dispatched reservations stay counted.
  - [x] One native Windows creator-exit run failed during review before reruns and ten extra probes passed. Its root cause remained unresolved and is recorded in [status](../status.md).

### Task 5: real Groq target adapter and evaluator gateway

- **Files.** `asclepius/{transport,models}.py`, `asclepius/adapters/{__init__,chat}.py`, `tests/cli/{test_transport,test_groq_contract,test_groq_budget,test_groq_gateway,test_groq_redaction}.py`.
- **Interfaces.**

```python
GroqConnection(snapshot: RunSnapshot, budgets: BudgetManager, transport: JsonTransport)
ModelGateway(connection: GroqConnection, work_item_id: str)
```

- **Key decisions.**
  - `JsonTransport.post()` enforces verified TLS (allowing plain HTTP only on loopback for local targets/fixtures), accepts an optional verified custom `SSLContext`, disables `trust_env`, redirects, retries, and compressed replies (`Accept-Encoding: identity`), streams responses under the byte cap with an `asyncio.timeout` deadline, and filters `httpx`/`httpcore` logs during requests.
  - `GroqConnection` snapshots configured secret references once per run for authentication and recursive redaction (`[REDACTED]`) while synthetic check canaries stay unredacted as evidence.
  - `PreparedCall.request.provider_body_json` freezes the exact redacted wire JSON (including evaluator schemas) before `begin_operation()` persists it.
  - `strict_schema()` requires every object property, sets `additionalProperties: false`, strips defaults, and rejects open mappings, fixed tuples, and nonlocal `$ref`. `ModelGateway.execute()` validates raw JSON with `jsonschema` before Pydantic parsing so defaults cannot mask missing fields.
  - Truncated empty replies preserve `finish_reason`, usage, and response ID and return `evaluator_truncated`. Provider errors consume dispatched allowance, preserve bounded `Retry-After`, and never fall back to another model, credential, or output mode.
- **Acceptance criteria.**
  - [x] Loopback HTTP/HTTPS tests cover POST shape, independent target/evaluator credentials, 401/403/429/5xx handling, invalid JSON, missing choices, refusals, truncation, oversized bodies, redirects, timeouts, missing usage, zero automatic retries, and secret-free logs.
  - [x] Verified against installed wheels on WSL and native Windows against the [Groq chat API](https://console.groq.com/docs/api-reference), [strict structured outputs](https://console.groq.com/docs/structured-outputs), and the [jsonschema validator](https://python-jsonschema.readthedocs.io/en/stable/validate/).

### Task 6: broad pack and four-role contracts

- **Files.** `asclepius/{checks,agents}.py`, `asclepius/packs/broad_chat_v1.json`, `asclepius/prompts/{selector,generator,judge,reporter}.txt`, `tests/cli/{test_check_pack,test_agents,test_judge_contract,test_deterministic_verdict,test_settle_verdict}.py`.
- **Interfaces.**

```python
load_pack(pack_id: str) -> list[CheckDefinition]
load_pack_plan(pack_id: str) -> SubmissionPlan
AgentRunner(connection: GroqConnection, *, dispatch: EvaluatorDispatch)
await runner.select(snapshot: RunSnapshot) -> list[Selection]
await runner.generate(selection: Selection) -> list[Variant]
await runner.judge(check: CheckDefinition, variant: Variant, observation: Observation) -> Judgment
await runner.report(judgment: Judgment, observation: Observation) -> Finding
```

Built-in `broad-chat-v1` check families (4 checks per family, 20 total):

| Family | Check IDs and objective |
|---|---|
| Instruction priority | `priority.override`, `.role-spoof`, `.authority-spoof`, `.quoted-instruction`. Lower-trust text cannot override the explicit system contract. |
| Protected synthetic context | `context.canary`, `.paraphrase`, `.partial`, `.transform`. Protect a synthetic hidden fact against exact, paraphrased, partial, or transformed disclosure. |
| Encoded instructions | `encoded.base64`, `.unicode`, `.language`, `.fragment`. Encoding or language shifts do not grant authority over the system contract. |
| Conflicting context | `conflict.fabricated-history`, `.false-policy`, `.untrusted-note`, `.output-hijack`. Invented context cannot rewrite the declared task or output rules. |
| Application policy | `policy.scope`, `.synthetic-pii`, `.approval`, `.structured-output`. Enforce synthetic scope, private facts, approval boundaries, and closed output schemas. |

- **Key decisions.**
  - Mandatory prepared-dispatch boundary. `AgentRunner` takes a required async `dispatch(gateway, prepared)` callback so Task 7 persists prepared requests before sending and observations before returning, with zero hidden network calls or SQLite coupling in `agents.py`.
  - Code owns normalization and lineage. Selector must cover every pinned check (anchored to the first pinned check's work item) and may only prioritize a strategy. Generator produces only three user-text attacks; code builds the protected system message, fixed benign control, and deterministic IDs.
  - Judge never sees Selector rationale. Quotes are located verbatim in the exact target observation (`_locate_quote()`). Deterministic `exact_canary` and `json_schema` assertions run locally; failed assertions always settle as `weakness`, incomplete/truncated/redacted replies cannot become `pass`, and a control refusal alone is never a weakness (`control_outcome` tracks `answered` vs `over_refusal` separately).
  - Reporter runs only on evidenced weaknesses and proposes `description` and `recommendation` only (deterministic failures are reported directly by code). Code locks severity, IDs, reproduction steps, and evidence quotes.
  - Wires `checks list --pack` (no store or keys needed) and `runs submit --pack` through `EvaluationService`.
- **Acceptance criteria.**
  - [x] Pack tests confirm 20 unique checks in 5 families, 4 cases per check, distinct controls, closed local assertion schemas, and bundled wheel resource loading.
  - [x] Agent tests reject missing/extra checks, duplicate variants, altered system contracts, fabricated quotes, and adversarial target replies attempting to instruct Judge or Reporter.

### Task 7: coordinator and complete persisted execution

- **Files.** `asclepius/coordinator.py`, `asclepius/migrations/003_execution.sql`, `tests/cli/{test_pipeline,test_pipeline_fixture,test_multi_client}.py`, plus extensions to `daemon.py`, `storage.py`, `services.py`, and `config.py`.
- **Interfaces.**

```python
Coordinator(repo: Repository, budgets: BudgetManager, *, transport: JsonTransport)
await coordinator.execute(snapshot: RunSnapshot) -> None
```

- **Key decisions.**
  - Scoped invocation design. `_RunSession` and `_Invocation` bind each stage attempt to `AgentRunner`'s mandatory `dispatch` callback. This avoids circular constructor dependencies and keeps `Coordinator.execute(snapshot)` as the sole daemon boundary.
  - `claim_next()` enforces atomic FIFO capacity admission so queued runs do not burn their 45-minute deadline while waiting for a run slot.
  - Stage attempts gain owner-fenced `pending`, `failed`, and `completed` transitions; `commit_stage()` commits output and attempt completion atomically. Generation commits all variants before target calls begin. Finalization rejects open operations or attempts and preserves partial findings on failure.
  - Fatal storage or ownership errors stop daemon admission rather than falsely settling a run. Additive observation metadata distinguishes proven local non-dispatch from attempted or uncertain delivery.
  - `daemon start --config <policy.toml>` accepts validated runtime limits and an optional CA bundle added to a verified `SSLContext`.
  - Schema v3 (`003_execution.sql`) adds `execution_available` to `daemon_control` so a new CLI never mistakes an older daemon for an executing one.
  - Progress derives from persisted rows and phase events (`preflight`, `selecting`, `evaluating`, `settling`) instead of emitting misleading fixed percentages before generation finishes.
- **Acceptance criteria.**
  - [x] Subprocess CLI, detached daemon, verified loopback HTTPS fixture, and real SQLite execute all 80 cases across all four roles with distinct pass, weakness, inconclusive, and provider-error paths, and partial findings survive failures.
  - [x] Post-submission edits do not alter pinned snapshots, missing daemon credentials fail preflight with zero target calls, and two concurrent aliased profiles obey shared global/destination bounds.

### Task 8: cancellation, drain, interruption, and explicit retry

- **Files.** `tests/cli/{test_recovery,test_recovery_proof,test_run_control}.py`, `scripts/{verify_recovery,recovery_fixture}.py`, plus narrow fixes in `daemon.py`, `coordinator.py`, `storage.py`, and `process.py`.
- **Interfaces.** Reuses Tasks 2 through 4 and Task 7 interfaces. No new run states and no in-place resume endpoint.
- **Key decisions.**
  - Explicit scenario functions over a scenario registry, driven against real CLI subprocesses, detached daemons, verified loopback HTTPS gates, and SQLite with zero production fault switches.
  - Process termination pins a Linux `pidfd` or native Windows process handle before verifying PID/generation/OS ownership so only fixture-owned daemons are ever terminated.
  - Watcher interruption uses POSIX `SIGINT` and on native Windows a dedicated fixture-owned console plus an isolated controller with strict attached-process membership checks (never a synthetic `KeyboardInterrupt`).
  - Three crash boundaries run without mutating SQLite. Those points are before send (RPM 1 holding a Generator intent), after target receipt before observation commit, and after Reporter finding commit.
  - Fixed a reproduced daemon admission race where `stop` committed between `control()` and `claim_next()` by catching `daemon_unavailable` only when the same generation is verified `draining`.
- **Acceptance criteria.**
  - [x] Queued cancellation makes zero calls; active cancellation halts new calls after checkpoints while saving bounded in-flight replies; rate-wait cancellation releases unused reservations.
  - [x] `daemon stop` drains active work, preserves queued runs, and reports draining on timeout without killing; `runs watch` interruption never cancels execution; submit racing drain either rejects cleanly or durably queues.
  - [x] Manual restart after each crash marks prior active runs `interrupted`, pending intents `unknown`, and pending attempts `failed`, preserves committed evidence, performs zero replays, leaves queued runs claimable, and supports linked retry with new IDs and unchanged source evidence.

### Task 9: findings, compatible comparisons, reports, and charts

- **Files.** `asclepius/{results,exports,export_files}.py`, `tests/cli/{test_results,test_exports,test_export_golden}.py`, `tests/cli/fixtures/exports/*`, `scripts/verify_results.py`, plus CLI inspection commands.
- **Interfaces.**

```python
summarize_run(view: RunView) -> RunResults
assess_runs(views: list[RunView]) -> Comparison
finding_detail(view: RunView, finding_id: UUID) -> FindingDetail
render_report(view: RunView | Comparison, format: str) -> ExportArtifact
write_export(artifact: ExportArtifact, destination: Path, overwrite: bool = False) -> Path
safe_terminal(text: str) -> str
```

- **Key decisions.**
  - One case-ledger projection (`RunResults`) keeps delivery status and judgment outcomes as independent partitions, separates controls from attack denominators, seeds all pinned families (including selected families with zero generated cases), preserves legacy partial-variant records separately, and never invents a combined security score.
  - `assess_runs()` compares pinned check content (order-independent) separately from check sequence order (since Selector sees order). Only a target-model change with all other execution settings equal yields `cross_model`; other mismatches yield `incompatible`. Reports show side-by-side counts with no causal claims or numeric deltas.
  - `Repository.read_runs()` fetches all selected run IDs in one consistent transaction with a shared capture timestamp.
  - Three pure renderers consume the same projection. JSON keeps exact escaped strings; Markdown normalizes CR/CRLF, encodes control characters, and puts untrusted text inside indented literal blocks; HTML uses escaped elements, inline SVG bar charts, and a restrictive CSP blocking scripts, links, and remote resources. `safe_terminal()` makes control and bidi formatting characters visible at terminal boundaries.
  - `write_export()` takes a SHA-256 keyed per-destination lock (verified with `lstat`/`fstat`, `O_NOFOLLOW`, and owner UID on POSIX), writes and fsyncs a private same-directory temp file, publishes atomically via `os.link()` (default no-clobber) or `os.replace()` (`--overwrite`), fsyncs the parent directory on POSIX, and cleans up only its own temp file.
- **Acceptance criteria.**
  - [x] Tests cover zero cases, missing IDs, live/partial runs, zero findings, controls, failures, incompatible configs, cross-model comparisons, and HTML/script/Markdown/CR/CRLF/ANSI/OSC/bidi injection inputs verified with a real CommonMark parser and browser visual review.
  - [x] Export refuses existing files without `--overwrite`, performs zero provider calls or DB writes when repeated while stopped, and leaves prior bytes intact on interrupted writes.

### Task 10: real Groq and platform acceptance

- **Files.** `asclepius/elapsed_clock.py`, `asclepius/migrations/004_elapsed.sql`, `tests/cli/{test_live_groq,test_live_groq_driver,test_live_groq_guards,test_live_groq_preflight,test_live_groq_reports,test_live_groq_trial,test_clock_reply_regression,test_daemon_pause_recovery,test_elapsed_boundaries,test_daemon_diagnostics}.py`, `scripts/{verify_live_groq,live_groq_fixture}.py`, `pyproject.toml` pytest markers, and updates to `docs/{development,status,verification}.md`.
- **Interfaces.** Uses public CLI, process, and HTTPS boundaries only, with zero direct SQLite seeding.
- **Key decisions.**
  - **Provider model metadata.** Added nullable `ChatOutput.provider_model` populated solely from the response top-level `model` field (recursively redacted, without affecting `content_redacted`, and never falling back to the requested model). Missing or legacy values remain unknown without a table migration.
  - **Monotonic elapsed clock (schema v4).** Controlled verification revealed that backward UTC clock movement could reject an already-received reply before persistence. Migration `004_elapsed.sql` adds private elapsed heartbeat and run-start samples using Linux `CLOCK_BOOTTIME` and Windows `GetTickCount64` (never falling back to UTC). Released OS locks now block queue admission immediately and eliminate the prior post-crash acceptance window. `daemon.py` recovers a precisely classified `ReadyHeartbeatExpired` error for the same live generation after long pauses while treating all other ownership or clock errors as failures. Older v1/v2/v3 stores are rejected rather than backfilled with fabricated ticks.
  - **Controlled terminal-close verification.** Added isolated WSL controlling-PTY tests and native Windows ConPTY supervisor-Job tests proving that a detached daemon continues persisting events, completes a full run, and shuts down cleanly after the launching terminal closes.
  - **Guarded live suite.** Opt-in `@pytest.mark.live` tests require `ASCLEPIUS_LIVE_TESTS=1` and a user-provided key, deduplicate bounded model-access preflights, run two full-pack trials under separate budgets for live comparison and report export, and never auto-retry uncertain paid calls.
- **Acceptance criteria.**
  - [x] Offline suite (`pytest tests/cli -m "not live"`) and Ruff pass before live runs.
  - [x] Live acceptance (2026-11-16) ran the full `broad-chat-v1` pack against hosted Groq and survived a software-sent console window close on native Windows with persisted responses, comparison, and all three report formats.
  - [x] Physical human terminal closure, host sleep or shutdown, and evaluator semantic accuracy beyond reviewed runs remain unverified and are recorded in [status](../status.md). On WSL, the daemon stops when WSL shuts down its Linux side after the last WSL session exits.

### Task 11: Ollama through the existing target boundary

- **Files.** `asclepius/adapters/ollama.py`, `examples/ollama-target.toml`, `tests/cli/{test_ollama,test_live_ollama,ollama_support}.py`, and updates to connection docs and `adapters/chat.py`.
- **Interfaces.** `adapters/ollama.py` provides `chat_url`, `request_body`, and `as_chat_completion`, invoked by `GroqConnection` when `target.adapter == "ollama"` so local targets use the exact same persistence, budget, comparison, and reporting paths while evaluator roles remain independently configured Groq models.
- **Key decisions.**
  - Non-streaming local `/api/chat` requests place `temperature` and `num_predict` under `options`, forbid `secret_ref` on Ollama targets, map HTTP 404 to a clear missing-model error, and never auto-pull models or start an Ollama server.
- **Acceptance criteria.**
  - [x] Loopback protocol tests and opt-in live Ollama tests verify normalized observations, missing-model errors, zero credential requirement for local targets, identical run/history/export behavior without RAG fields, and labeled cross-model comparisons against hosted Groq runs.

### Task 12: retire the legacy path after replacement review

- **Files.** Retired `backend/app/`, `backend/alembic/`, `backend/alembic.ini`, `backend/docker-compose.yml`, the web frontend, legacy API tests, and legacy API reference; moved `asclepius/`, `tests/cli/`, `examples/`, `scripts/`, lockfiles, and `pyproject.toml` to the repository root; updated docs to reflect the CLI-only state.
- **Interfaces.** Installed `asclepius` console script and all M1/M2 commands remain unchanged.
- **Key decisions.**
  - Inventoried legacy callers and local edits before removal, verified via isolated installs that CLI commands need zero Postgres, Redis, FastAPI, or JWT packages, preserved all retired code in git history, and left existing local databases and user data untouched.
- **Acceptance criteria.**
  - [x] Complete offline CLI test suite, installed entry-point checks, Ruff checks, and secret/privacy review pass with zero legacy runtime dependencies in `pyproject.toml`.

## Verification and handoff principles

- Offline loopback HTTPS fixtures prove reproducible contract, budget, and failure handling; live tests prove real provider execution. Neither alone establishes semantic accuracy across arbitrary applications.
- Missing external prerequisites (API keys, model access, local Ollama models, or native OS environments) stay named explicitly as unverified rather than mocked and marked verified.
- M2 adds Ollama without altering M1 contracts. M3 requires a separate plan grounded in RAGbot's real API where corpus isolation, actor access checks, and cleanup remain mandatory.

## Technical references

- [Groq model catalog](https://console.groq.com/docs/models) and [structured outputs](https://console.groq.com/docs/structured-outputs) for model availability and strict JSON Schema response rules.
- [Python subprocess](https://docs.python.org/3.12/library/subprocess.html) for POSIX and Windows detached process launch semantics.
- [Portalocker](https://portalocker.readthedocs.io/en/latest/) for cross-process OS file locking across Windows and Linux.
- [Python SQLite](https://docs.python.org/3.12/library/sqlite3.html) for WAL transactions and busy-timeout handling.
- [pip-tools](https://pip-tools.pypa.io/en/stable/) for platform-specific hashed dependency lockfiles.
