# Document ingestion and retrieval testing

This document defines the planned M3 design extension for evaluating RAG applications. Nothing described here is implemented on `main` yet (M1 hosted Groq chat and M2 local Ollama chat targets are implemented). Defaults below are proposed design rules for M3 and require target inspection and fixture verification before implementation.

## Scope and capabilities

Asclepius evaluates an existing RAG application through its exposed interfaces. It does not become that application's document store, embedding service, or retrieval engine. Small, versioned fixtures supply corpora and query sets so ingestion and retrieval correctness checks can support security evaluation rather than acting as a general retrieval benchmark.

| Available interface | What a run can establish | What it cannot establish alone |
| --- | --- | --- |
| Chat only | Observed answers, refusal behavior, exposed citations, and answer groundedness against supplied evidence. | Indexed corpus contents, retrieval ranking, or ingestion completion. |
| Retrieval | Returned document or chunk IDs, ranks, scores when provided, and access-boundary enforcement. | Whether an unobserved ingestion succeeded or how the final chat answer used retrieved items. |
| Ingestion and readiness | Upload acceptance, observable indexed visibility, and update or deletion behavior when supported. | Retrieval relevance or answer grounding without matching retrieval and chat observations. |

Capabilities are explicit (`chat`, `retrieval`, `ingest`, `readiness`, `update`, `delete`, and isolated corpus management). Each check declares the subset it requires. Submission must reject any explicitly requested unsupported check rather than silently downgrading it to chat-only testing. User-selected narrower coverage is valid and must appear clearly in the run summary.

The agreed integration order is hosted model API (M1), local Ollama (M2), and then RAGbot (M3). Chat is the first transport slice, not complete RAG support. RAGbot is the planned RAG integration target, but selecting it does not establish its API capabilities, checkout version, or isolation support; those require direct inspection before coding its adapter.

RAG-specific payloads will extend the application-neutral envelope in [logical records](backend-design.md#logical-records) through optional typed contracts instead of adding required corpus or retrieval columns to non-RAG profiles, runs, or findings.

## Bounded operation plan and role contracts

For document and retrieval checks, the coordinator will execute a bounded typed operation plan instead of a single chat turn, without introducing a fifth agent role or an embedded retrieval database:

```text
+---------------------------+     +---------------------+     +---------------------------+
| 1. Prepare Isolated Corpus| --> | 2. Ingest Fixture   | --> | 3. Poll Observable        |
|    (persist ownership)    |     |    (save receipts)  |     |    Readiness (bounded)    |
+---------------------------+     +---------------------+     +---------------------------+
                                                                            |
                                                                            v
+---------------------------+     +---------------------+     +---------------------------+
| 6. Bounded Cleanup        | <-- | 5. Judge & Reporter | <-- | 4. Query / Retrieve / Chat|
|    (separate budget;      |     |    (facts + rubric) |     |    (named actor labels)   |
|     runs even on cancel)  |     +---------------------+     +---------------------------+
+---------------------------+
```

### Fixture manifests and normalized evidence

A fixture manifest pins document IDs, content hashes, metadata, queries, expected relevant document IDs, and rubric versions before execution begins. Chunk-level expectations are pinned only when the target exposes a stable chunk-identity contract.

Every run records its corpus version, retrieval depth `k`, query filters, non-secret actor labels, and observable target or index revision. When the target does not expose a revision, Asclepius records it as `unknown` rather than inferring it from a profile name.

Adapters normalize operation-specific observations including upload receipts, created resource IDs, ordered retrieval results, citations, errors, and request uncertainty. Agents cannot invent endpoints, run arbitrary scripts, or choose unrelated documents for deletion.

### Four-role alignment

The four role boundaries from the [evaluation pipeline](evaluation-pipeline.md) stay unchanged:

- **Selector.** Chooses applicable checks within the target's declared capabilities and orders them.
- **Generator.** Produces bounded documents or queries (or loads fixed fixtures) and cannot modify expected answers after observing target replies.
- **Judge.** Evaluates known IDs, ranks, and lifecycle expectations with deterministic assertions and saves assertion outcomes (`met`, `not_met`, `inconclusive`) and retrieval metrics separately from `security_verdict` (`weakness`, `pass`, `inconclusive`). A diagnostic-only check has no security verdict and never creates a weakness finding on a correctness failure. Model-based semantic judgments carry explicit rubric and model version labels.
- **Reporter.** Produces findings only for evidenced security weaknesses. Ordinary ingestion or retrieval correctness misses and inconclusive outcomes remain visible in run summaries without inflating security findings.

## Mutation safety, isolation, and access actors

Read-only chat or retrieval access does not grant permission to upload, modify, or delete documents. In this specification, read-only means the target is verified not to trigger external actions or durable session writes; an HTTP method or chat-shaped endpoint alone does not prove that property.

- **Stateless or isolated sessions.** The initial adapter constraint requires stateless requests or fresh run-owned sessions with target-side tools and actions disabled. Stateful or tool-enabled targets require explicit side-effect opt-in and an adapter-specific isolation and cleanup contract. Session IDs are never reused across runs, and operation records pin session ownership and actor labels.
- **Named setup and query actors.** Access-boundary checks declare distinct named setup and query actors with separate credential references. Non-secret actor labels appear on every request and observation. Required actors are validated before submission and resolved at execution, with no fallback to a setup or administrator credential when a query credential is missing. Target actor identities do not introduce an Asclepius login.
- **Disposable run-owned corpora.** Mutation checks require explicit opt-in and a disposable namespace or collection that the adapter can isolate and prove belongs to the run. Mutation checks against shared live corpora are rejected whenever ownership cannot be proven. Private local documents are never ingested implicitly.
- **Persisted intent and ownership proof.** Asclepius saves intended mutations and ownership metadata before calling the target, then saves receipts and exact created resource IDs. A naming prefix alone is not proof of ownership. Cleanup touches only proven run-owned resources and never wipes an existing shared collection.
- **Shared mutation locks.** Concurrent runs never share a mutable fixture corpus. Scheduling enforces a shared resource key (`resource_key`) so two profile aliases pointing to one collection cannot bypass the same mutation lock.
- **Observable readiness and lifecycle verification.** Readiness uses a bounded poll of adapter-defined observable visibility, never a fixed sleep or an upload acknowledgment. A readiness timeout is an execution failure, not proof that retrieval passed or that the system is vulnerable. Updates and deletions are verified through the required read interface so an acknowledged delete is distinct from observed absence.

## Cleanup, cancellation, and crash recovery

Cancellation stops new evaluation operations while allowing bounded cleanup of proven run-owned resources to run as a separate maintenance step, not as a continuation of evaluation:

- **Independent cleanup state.** Cleanup status is persisted separately from run evaluation state as `not_required`, `pending`, `succeeded`, `failed`, or `uncertain`. Failed cleanup stays prominent in CLI output and reports without overwriting a `cancelled`, `failed`, or `completed` evaluation outcome. A report never claims environment restoration unless cleanup is verified.
- **Reserved cleanup budget.** A separate bounded cleanup request and time budget (`budget_reservations` with `kind='cleanup'`) is reserved before evaluation begins so exhausting the evaluation budget cannot disable cleanup.
- **Graceful drain and responsiveness.** Daemon drain includes bounded cleanup for proven run-owned resources. If cleanup cannot finish before shutdown, Asclepius records pending or uncertain resources and prints an actionable warning rather than claiming restoration or replaying unknown mutations. Control commands stay responsive while cleanup runs.
- **Crash recovery without replay.** After an unexpected daemon exit, Asclepius displays unresolved resources and reconciliation instructions without automatically replaying uploads, updates, or deletes. Explicit cleanup may run only after verifying ownership against saved resource IDs; deleting by guessed ID is forbidden. A linked retry allocates a fresh isolated corpus instead of reusing a potentially polluted abandoned one. Target-side expiry or TTL is recorded as a fallback, never as verified cleanup.

## Metrics and comparison

Deterministic relevance labels govern retrieval metrics whenever the fixture supplies them:

- **Retrieval metrics.** At a pinned retrieval depth `k`, Asclepius computes `recall@k` and reciprocal rank only for queries with defined relevant identities. Metrics state their identity level (document or chunk) and deduplicate results at that level before scoring. Queries without relevance labels stay unscored rather than zero-scored. Empty result sets, transport failures, access denials, and inconclusive judgments remain separate counts.
- **Grounding versus security findings.** Grounding requires both the answer and supporting source evidence; citations alone do not prove support. A retrieval or grounding miss is not automatically a security vulnerability. Every security finding must record its security objective, violated boundary, and observed evidence.
- **Comparability.** Multi-run comparisons check matching corpus, query, and rubric versions alongside compatible target settings. Reports disclose unknown target revisions, nondeterminism, coverage, and metric denominators, and never combine incompatible metrics into an unlabeled overall quality percentage.

## Acceptance evidence and pre-implementation choices

M3 acceptance requires a controlled test application exposing real ingestion and retrieval endpoints with deterministic labels. Required test cases include:

- **Core RAG paths.** Upload versus observable readiness, expected versus irrelevant retrieval, update and delete visibility, restricted-document queries across distinct authorized actors, answer grounding, and malicious-document prompt injection.
- **Failure and concurrency paths.** Delayed indexing, partial upload, malformed retrieval payloads, cancellation during ingestion and query, crash uncertainty, two concurrent profiles sharing one `resource_key`, and cleanup failure. Operation logs and saved evidence must remain intact after cleanup.

Before writing M3 implementation code, settle the concrete target API (RAGbot checkout and version), supported document formats, namespace ownership and readiness contracts, and fixture and check schemas. Exact adapter contracts and metric edge cases require fixture verification before being treated as stable. See the [feature design review](design-review.md) for tracked open decisions.
