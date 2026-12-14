# Implementation status

M1 (hosted Groq chat evaluation) and M2 (local Ollama chat targets) are complete on `main`, and the legacy web runtime has been retired. M3 (RAG ingestion, direct retrieval, and grounding evaluation) is deferred as a separate future milestone.

## Completed milestones

- **M1 hosted Groq CLI evaluator (Tasks 1 through 10).** Implemented CLI profile and run management, SQLite schema v4 history in Write-Ahead Logging (WAL) mode, manual detached daemon control, Groq HTTPS transport and shared rate and token budgets, the 20-check `broad-chat-v1` pack, the four-role evaluation coordinator, cancellation and crash recovery, saved comparisons, and JSON, Markdown, and HTML exports with inline SVG charts. Offline proof runs real CLI subprocesses, detached daemons, and SQLite against deterministic loopback HTTPS servers. Live acceptance against hosted Groq ran the full 80-case pack on 2026-11-16 and survived a console window close on native Windows.
- **M2 local Ollama chat targets (Task 11).** Added the `ollama-chat` adapter for local loopback Ollama servers alongside Groq evaluator roles. It reuses the same CLI, daemon, queue, storage, comparison, and report export code.
- **Legacy web retirement (Task 12).** Removed the old FastAPI application, Postgres models, Alembic migrations, Docker Compose configuration, web frontend, legacy API tests, and legacy dependencies. That code remains in git history.

## Implemented modules

| Area | Location | Current behavior |
| --- | --- | --- |
| CLI | `asclepius/cli.py` | Argument parsing, `--json` envelope, config validation, store initialization, profile management, run submission, history and finding reads, watch, cancellation, retry, comparisons, and report exports. |
| Submission service | `asclepius/services.py` | Validates complete plans, checks required environment credentials in the invoking shell, pins immutable run snapshots, and creates linked retries. Never makes provider calls or starts a daemon implicitly. |
| Local storage | `asclepius/storage.py` | SQLite WAL persistence, paginated reads, profile tombstones (soft removal that keeps history intact), fenced writes tied to the active daemon instance, atomic stage and evidence commits, and startup interruption of orphaned runs. |
| Daemon control | `asclepius/process.py`, `asclepius/daemon.py`, `asclepius/elapsed_clock.py` | Manual detached start, per-generation readiness locks, elapsed-clock heartbeats (monotonic OS clocks that advance across sleep), duplicate-owner detection, bounded run claiming, and graceful draining on stop. |
| Limits and budgets | `asclepius/limits.py` | Shared concurrency gates, request-per-minute limits, optional per-model token-per-minute windows, and durable call and completion-token reservations. Cancelling before dispatch releases reserved allowance; uncertain dispatch keeps it. |
| Providers and transport | `asclepius/transport.py`, `asclepius/adapters/chat.py`, `asclepius/adapters/ollama.py`, `asclepius/models.py` | Bounded HTTPS transport (plain HTTP allowed only on loopback for local Ollama), independent role credentials, redacted immutable requests, strict evaluator JSON schemas, typed errors, and `Retry-After` validation. Also records provider-reported `provider_model` separately from the requested model. No automatic retries. |
| Checks, agents, and coordinator | `asclepius/checks.py`, `asclepius/agents.py`, `asclepius/coordinator.py`, `asclepius/packs/`, `asclepius/prompts/` | Twenty pinned checks that produce three generated attacks and one fixed benign control per check (80 cases). Four role contracts commit prepared-request intents before every external call and preserve partial findings if a later stage fails. |
| Results and exports | `asclepius/results.py`, `asclepius/exports.py`, `asclepius/export_files.py` | Coherent multi-run comparison summaries, separate attack and control counts, escaped JSON, Markdown, and HTML rendering with inline SVG charts, and atomic local file publication with sibling locks. |
| Maintenance and paths | `asclepius/maintenance.py`, `asclepius/paths.py`, `asclepius/migrations/` | SQLite schema v4 initialization, strict rejection of older schema versions without modifying files, exclusive OS maintenance locks, and local-only storage checks that block network shares and WSL `/mnt/c` paths. |
| Test suite | `tests/cli/`, `scripts/` | Offline unit, SQLite, process, and loopback HTTPS integration tests plus installed-wheel verification scripts. Native Windows skips the WSL mount test. |

## Known limits and unverified areas

- **Live model judgment accuracy.** Deterministic loopback fixtures verify CLI, daemon, storage, comparison, and export mechanics. They do not establish semantic judgment accuracy for live models beyond manually reviewed live runs.
- **Physical terminal closure and host sleep.** A software-sent console close survived with a completed live run on native Windows, and elapsed clocks use `CLOCK_BOOTTIME` on Linux and `GetTickCount64` on Windows. Physical human terminal closure, host shutdown, and whether Windows host sleep advances WSL's guest clock remain unmeasured.
- **WSL daemon lifetime.** WSL shuts down its Linux VM shortly after the last WSL terminal session closes and stops the daemon with it. Keep a WSL session open while runs are active.
- **Open investigation items.** One native Windows creator-exit test failed once during review before passing reruns and ten additional probes; its cause is unresolved. An earlier controlled verification run also lost its daemon with a logged `storage_busy` error; that root cause remains open.
- **Submission and execution boundaries.** Submission requires a live daemon with an elapsed-clock heartbeat at most 10 seconds old and active instance and generation readiness locks, so a crashed daemon blocks new submissions until manual restart. Every queued check must define three distinct strategies, evidence criteria, and a severity rule. JSON-schema violation findings require the full reply to fit within the 4096-byte evidence quote cap. Startup interrupts previously owned runs without replaying uncertain external requests.
- **Unbuilt M3 capabilities.** Document fixtures, ingestion readiness, direct retrieval inspection, and RAG cleanup are not implemented. See [RAG testing](specs/rag-testing.md).
