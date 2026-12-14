# Feature design review

This document records the cross-feature design decisions made during pre-implementation review and tracks how each one landed. The M1 hosted Groq runtime and M2 local Ollama target support from the [implementation plan](../plans/2026-10-21-cli-evaluator.md) are implemented on `main`, and the legacy web API is retired. See [current status](../status.md) for verification details. RAG ingestion, direct retrieval, and mutation isolation decisions remain planned M3 scope in [RAG testing](rag-testing.md).

## Resolved decisions implemented in M1 and M2

The table below maps each core architectural concern to its implemented behavior and owning specification.

| Concern | Implemented behavior | Owner |
| --- | --- | --- |
| No frontend or login | Local CLI commands and local SQLite history with no user accounts or hosted dashboard. Credentials apply only to target endpoints and model providers. | [Product](../product.md) |
| Four agents versus workers | Four typed role contracts (`selector`, `generator`, `judge`, `reporter`) orchestrated by `Coordinator` inside bounded daemon asyncio tasks. | [Pipeline](evaluation-pipeline.md) |
| Background execution | Manual `daemon start` and `daemon stop`, one daemon per local data directory enforced by OS locks and a monotonic elapsed clock. Terminal closure is distinct from host sleep or a crash, and WSL prints an explicit session-shutdown warning. | [Backend](backend-design.md) |
| Integration order and generality | Hosted Groq chat (`groq-chat`) shipped first, local Ollama chat (`ollama-chat`) shipped second, and RAGbot is deferred to M3. Core SQLite tables and domain envelopes remain application-neutral. | [Backend](backend-design.md#logical-records) |
| Independent target and evaluator config | Target profiles and four-role Groq evaluator files validate and pin separately in each `RunSnapshot`. Credentials never inherit implicitly, though both configs may reference the same `env:` variable. | [Backend](backend-design.md#connections-and-model-configuration) |
| Broad initial attack coverage | Built-in `broad-chat-v1` pack ships 20 checks across 5 families (3 attacks and 1 fixed benign control per check, 80 cases total) under explicit capability gates and execution budgets. | [Evaluation checks](../features/evaluations.md) |
| Coverage gates | Submission rejects any requested check whose required capabilities are missing from the target profile, never silently skipping checks or inventing passes. | [Backend](backend-design.md) |
| Retry versus reproduction | `runs retry` creates a linked new run ID (`source_run_id`) from the source run's immutable snapshot while preserving source evidence untouched. It is not exact-input replay or in-place resume. | [Backend](backend-design.md) |
| Shared destinations | Concurrency gates and sliding-window request and token limits apply by canonical origin, destination, `resource_key`, and `secret_ref` so profile aliases for one endpoint cannot evade bounds. | [Backend](backend-design.md) |
| Deterministic assertions and semantic judgments | Local `exact_canary` and `json_schema` assertions run separately from model semantic judgments. On complete unredacted replies, code owns deterministic `pass` and `weakness` settlement, quote grounding, and deterministic finding text. | [Pipeline](evaluation-pipeline.md) |
| Profile edits and removal | Editing a profile bumps its revision without changing queued or past run snapshots. Removing a profile sets a soft-delete tombstone (`deleted_at`) so historical profile identities remain valid. | [Backend](backend-design.md) |
| Secrets and safe local output | Daemon resolves `env:NAME` credentials at runtime, recursively redacts configured secret values before storing requests or replies, blocks cross-origin redirects, escapes terminal control characters, and renders inert Markdown and CSP-locked HTML exports. | [Backend](backend-design.md) |
| Comparisons and denominators | `compare` checks pinned checks, check order, prompts, evaluator, limits, and target settings and classifies runs as `same_pinned_settings`, `cross_model`, or `incompatible`. Summaries report attack, control, and delivery denominators separately and label remote revisions unknown. | [Backend](backend-design.md) |
| Retention and export safety | No automatic history purge. Exports write via temporary files, `fsync`, and atomic publication, and refuse existing paths unless `--overwrite` is supplied. | [Backend](backend-design.md) |

## Planned defaults deferred to M3 (RAG testing)

The review established five safety defaults for stateful, retrieval, and document-ingestion targets. None of these is implemented yet; each belongs to the [RAG testing](rag-testing.md) milestone.

| Concern | Planned M3 rule | Acceptance consequence |
| --- | --- | --- |
| Mutation safety | Require explicit opt-in and a disposable run-owned corpus or namespace. Reject mutations against shared live corpora when ownership cannot be proven. | Unsafe configs fail before any outbound mutation, and unresolved resources remain logged. |
| Corpus readiness | Poll observable adapter-defined visibility within a bounded timeout instead of relying on upload acknowledgments or fixed sleeps. | Readiness timeouts record execution failures, not passing checks or proven weaknesses. |
| Separate cleanup state and budget | Persist cleanup status independently of run evaluation state and reserve a separate bounded maintenance budget (`kind='cleanup'`) before evaluation starts. | Evaluation budget exhaustion cannot disable cleanup, cancellation stays cancelled, and reports disclose leftover resources. |
| Separate setup and query actors | Declare named setup and query credential roles with zero fallback to setup or admin credentials when a query credential is missing. | Access-boundary tests cannot accidentally run as an administrator. |
| Chat side-effect isolation | Require stateless requests or fresh run-owned sessions with target-side tools disabled by default; require explicit opt-in and cleanup contracts for stateful or tool-enabled targets. | Stateful targets cannot leak session state across runs. |

## Open decisions for future work

Three product and engineering questions remain open beyond M1 and M2:

1. **Data exposure and cross-model judging.** M1 and M2 restrict built-in checks to synthetic test contracts without private documents or real secrets, because local SQLite history does not mean local evaluator execution when evaluator roles call hosted Groq APIs. Before testing applications that return sensitive replies or private document excerpts, users and future milestones must decide on data-exposure policies and optionally support local or independent cross-provider evaluator models.
2. **RAGbot interface inspection before M3.** RAGbot is the planned third integration target. Its concrete checkout version, HTTP endpoints, document formats, namespace isolation mechanics, ownership proofs, and readiness probes must be inspected against a real checkout before writing the M3 implementation plan.
3. **Optional post-M2 ergonomics.** Exact-input replay of saved variants, grouping multiple weakness variants into one vulnerability record, additional hosted or local provider adapters, optional history retention commands, and legacy Postgres import remain unscheduled options rather than committed scope.
