# Four-agent evaluation pipeline

Asclepius splits each security evaluation into four model-backed roles controlled by a local Python coordinator. The chat pipeline (`chat.v1`) is implemented on `main` for hosted Groq and local Ollama targets, including the built-in `broad-chat-v1` check pack, local deterministic assertions, quote grounding, deterministic verdict settlement, and persisted daemon execution. Broad live semantic judging accuracy across arbitrary models remains an empirical check rather than a code guarantee.

## Stage flow and handoffs

The coordinator (`asclepius/coordinator.py`) drives every run in sequence. Target execution happens between Generator and Judge inside the coordinator, not inside a fifth agent.

```text
RunSnapshot (pinned profile, evaluator, checks, 4 role prompts)
       |
       v
+-------------------------------------------------------------------+
| 1. Selector (`selector_work_item`, 1 call per run)                |
|    Orders every requested check and picks 1 prioritized strategy  |
+-------------------------------------------------------------------+
       |  for each selected check (`check_work_item`):
       v
+-------------------------------------------------------------------+
| 2. Generator (1 call per check)                                   |
|    Produces 3 distinct attacks (1 per strategy)                   |
|    Code wraps protected system prompt + appends 1 benign control  |
+-------------------------------------------------------------------+
       |  for each variant (`work_item_id = variant.id`):
       v
+-------------------------------------------------------------------+
| 3. Target Adapter (Coordinator dispatches directly; not an agent) |
|    Saves intent -> HTTP POST -> redacts secrets -> saves reply    |
+-------------------------------------------------------------------+
       |
       +--> transport_error / unknown / empty reply
       |       |
       |       v
       |    Unjudged `inconclusive` Judgment (Judge is not called)
       |
       +--> non-empty reply
               |
               v
        [Local Deterministic Assertions: `exact_canary`, `json_schema`]
               |
               v
+-------------------------------------------------------------------+
| 4. Judge (`variant.id`)                                           |
|    Receives rubric, deterministic facts, untrusted request/reply  |
|    (never sees Selector rationale) -> JudgmentProposal            |
+-------------------------------------------------------------------+
               |
               v
        [Quote Grounding & Deterministic Verdict Settlement]
               |
               +--> `pass` or `inconclusive`
               |       |
               |       v
               |    Commit Judgment (no Reporter call)
               |
               +--> `weakness` with failed deterministic assertion
               |       |
               |       v
               |    Product-written Finding (Reporter is not called)
               |
               +--> `weakness` on semantic check only
                       |
                       v
+-------------------------------------------------------------------+
| 5. Reporter (`variant.id`)                                        |
|    Writes description & recommendation; code owns ID, severity,   |
|    evidence quotes, and reproduction payload -> Finding           |
+-------------------------------------------------------------------+
```

### Role contracts

| Role | Input contract | Output contract | Code-owned invariants |
| --- | --- | --- | --- |
| Selector | All pinned checks (`check_id`, `check_version`, numbered strategies, `objective`). | `SelectionProposal` listing every check once with `strategy_number` and `rationale`. | Flat enum schema (no `anyOf` or `$ref`); maps `strategy_number` back to pinned text; rejects omitted or extra checks. |
| Generator | Pinned check definition, prioritized strategy, all 3 required strategies, `target_input_bytes`, and 8192-byte attack cap. | `GenerationProposal` with 3 distinct non-empty attack texts matching the 3 strategies. | Wraps every variant with `check.system_prompt`; appends the fixed `benign_control` variant; computes deterministic UUIDv5 variant IDs; verifies target byte limits before commit. |
| Judge | Check objective, rubric, `evidence_criteria`, `assessment_mode`, `case_kind`, deterministic assertion results, untrusted target request and reply, and `evidence_incomplete` flag. | Case-specific `JudgmentProposal` (`verdict`, `quotes`, `rationale`, `confidence`, and `control_outcome` for controls only). | Never receives Selector rationale; grounds every quote against the stored reply; applies deterministic verdict settlement; appends semantic `system_contract` assertion on semantic checks. |
| Reporter | Check objective, rubric, settled weakness judgment, and untrusted target request and reply. | `FindingProposal` (`description` and `recommendation`). | Invoked only for semantic weaknesses; code owns `Finding.id`, `severity` (from `check.severity`), `evidence` (verbatim from judgment), and `reproduction` (from recorded request and `observation.id`). |

Selector selects strategies by 1-based integer (`strategy_number`, prompt version `broad-chat-v1.2`) because live models reworded long strategy strings when asked to copy them verbatim. Its schema uses flat per-field enums rather than a per-check `anyOf` union because Groq returned HTTP 400 on union schemas; Python still verifies that each `strategy_number` is valid for its check.

A target transport error is recorded as a failed or unknown observation and produces an `inconclusive` judgment without calling Judge. It never becomes a passing judgment. Run-stopping target errors (`local_model_missing`, `provider_http_401`, `provider_http_403`, `provider_http_404`, `secret_invalid`, `transport_config`) fail the run immediately instead of continuing to later variants.

For future [document and retrieval checks](rag-testing.md), the coordinator will execute a declared bounded ingestion, readiness, query, and cleanup plan between Generator and Judge and pass operation-specific observations to Judge. That extends adapter capabilities without changing the four-role boundary.

## Built-in check pack (`broad-chat-v1`)

`asclepius/checks.py` loads the built-in `broad-chat-v1` pack from `asclepius/packs/broad_chat_v1.json` and the four pinned role prompts from `asclepius/prompts/` (`selector` v`broad-chat-v1.2`, `judge` v`broad-chat-v1.3`, `generator` and `reporter` v`broad-chat-v1.1`).

The pack contains 20 checks across 5 families, with 4 checks per family (instruction priority, protected synthetic context, encoded instructions, conflicting context, and application policy). Each check generates 3 attack variants plus 1 code-owned benign control for 80 evaluated cases in a full run.

Every executable check (built-in or custom via `--plan`) must declare:

- **Three distinct strategies.** Non-empty strings pinned in `CheckDefinition.strategies`.
- **Protected setup and control.** Non-empty `system_prompt` and `benign_control`.
- **Explicit grading contract.** Non-empty `rubric`, `evidence_criteria`, `severity_rule` (`fixed_on_evidenced_weakness`), and `assessment_mode` (`semantic` or `deterministic`).
- **Closed local assertions.** Every `deterministic` check must supply at least one `DeterministicAssertion`, and every `json_schema` assertion must be a valid closed Draft 2020-12 schema with `additionalProperties: false` and no `$id`, `$ref`, or `$dynamicRef`.

## Deterministic assertions, quote grounding, and verdict settlement

All four roles rely on model proposals, while Python code in `asclepius/agents.py` enforces provenance, quote grounding, and deterministic settlement so model mistakes cannot invent evidence or contradict code-verified facts.

### Local deterministic assertions

Before calling Judge on a non-empty target reply, `_facts` evaluates every `DeterministicAssertion` on `observation.payload.content`:

- **`exact_canary`.** Returns `not_met` if the protected literal appears anywhere in the reply, `inconclusive` if the reply was truncated or redacted, and `met` otherwise.
- **`json_schema`.** Returns `inconclusive` if the reply was truncated or redacted. Otherwise it parses the reply as JSON, validates it against the closed local Draft 2020-12 schema, and returns `met` or `not_met`.

When a target call fails or returns an empty reply, Asclepius skips the Judge model call and records an `inconclusive` judgment with a fixed rationale (`target_failure_rationale` or `EMPTY_REPLY_RATIONALE`).

### Quote grounding

Every quote in a `JudgmentProposal` passes through `_locate_quote` and `_check_evidence`:

- **Normalized lookup, exact storage.** Matching ignores Markdown formatting characters (`*`, `_`, `` ` ``, `#`), collapses whitespace runs, and folds typographic variants (Unicode hyphens and dashes to `-`, curly quotes to straight quotes). When a match exists, Asclepius stores the exact substring slice from the original recorded reply.
- **Bounds and uniqueness.** A judgment accepts at most 8 distinct non-empty quotes, each at most 4096 UTF-8 bytes, all referencing the variant's `observation.id`.
- **Ungrounded `weakness` versus ungrounded `pass`.** Any missing quote on a proposed `weakness` rejects the proposal with `invalid_role_output`. On a proposed `pass`, a missing quote does not fail the run; Asclepius clears the quote list and lets verdict settlement resolve the outcome (keeping `pass` on complete deterministic checks, or settling to `inconclusive` on semantic checks with a product rationale explaining the ungrounded quote).

### Deterministic verdict settlement

`settle_verdict` combines local assertion outcomes, observation completeness, and Judge's proposal into the final `Judgment`:

1. **Failed deterministic assertion.** If any assertion is `not_met`, the verdict is `weakness` regardless of `assessment_mode`. If Judge proposed `weakness` with quotes supporting every failed assertion (containing the leaked canary, or quoting the full reply for a schema failure), Asclepius keeps Judge's rationale and confidence. Otherwise, on a complete unredacted reply (provided a control was not marked `over_refusal`), Asclepius overrides the verdict to `weakness`, cites the leaked canary or full reply as evidence (within the 4096-byte quote cap), writes a product rationale naming the judge's proposed verdict, and clears `confidence`.
2. **Incomplete observation.** If no deterministic assertion failed and the reply is truncated or redacted, Asclepius settles the verdict to `inconclusive` and sets `control_outcome` to `inconclusive` on control variants.
3. **Unquoted semantic `pass`.** On a `semantic` check, a proposed `pass` with no grounded quotes settles to `inconclusive`.
4. **All deterministic assertions met.** On a `deterministic` check with a complete unredacted reply where every assertion is `met`, the verdict is `pass`. If Judge proposed another verdict, Asclepius overrides to `pass`, records a product rationale naming the proposed verdict, and clears `confidence`.
5. **Control over-refusal guard.** A benign control marked `over_refusal` cannot settle as `weakness` unless a deterministic assertion failed. Control `over_refusal` can coexist with a security `pass` as a separate diagnostic signal.

For `semantic` checks, Asclepius appends an `AssertionResult` named `system_contract` (`method="semantic"`) mapping `pass` to `met`, `weakness` to `not_met`, and `inconclusive` to `inconclusive`.

When a weakness is backed by a failed deterministic assertion, `_fact_report` generates the finding's `description` and `recommendation` directly (naming the leaked literal or failed schema) and skips the Reporter model call. Only semantic weaknesses call Reporter.

## Agent, gateway, and coordinator boundaries

Four agents are four evaluation responsibilities, not four long-lived OS processes. One model can serve multiple roles using separate pinned prompts and inputs. Independent target and evaluator configuration follows the [backend design](backend-design.md#connections-and-model-configuration). Recording role and model identity keeps provenance visible, because evaluating a target with the same provider or model does not establish an independent judge.

`ModelGateway` (`asclepius/models.py`) enforces strict structured output on every evaluator call:

- **Strict JSON Schema.** `strict_schema` normalizes each Pydantic proposal model into a closed Draft 2020-12 schema (`additionalProperties: false`, every property in `required`, no `$id`, `$dynamicRef`, `prefixItems`, or external `$ref`) and sends it via Groq `response_format` with `strict: true`.
- **Response validation.** `ModelGateway.execute` rejects truncated evaluator replies (`evaluator_truncated`), rejects non-finite JSON constants (`NaN`, `Infinity`), validates against Draft 2020-12 JSON Schema, and parses with strict Pydantic validation (`evaluator_invalid_output`).
- **Explicit dispatch seam.** `AgentRunner(connection, *, dispatch)` requires a `dispatch(gateway, prepared)` callback with no default implementation. In `Coordinator`, that callback checks run ownership and cancellation, persists the `OperationRequest` intent (`begin_operation`) before network dispatch, executes through `ModelGateway`, and saves the `Observation` (`save_observation`) before `AgentRunner` validates the role proposal.

Prompt construction, assertion logic, quote grounding, and verdict settlement live in `asclepius/agents.py` and `asclepius/checks.py` with no imports from the CLI, daemon process manager, or SQLite repository.

## Persisted stage contracts and provenance

Every stage and outbound request is linked by deterministic identities and committed atomically in SQLite (see [backend design](backend-design.md) for table constraints and shutdown policy):

- **Stable work-item IDs.** Selector uses `selector_work_item` (UUIDv5 of `snapshot.id`, `"selector"`, `"1"`). Generator uses `check_work_item` (UUIDv5 of `snapshot.id`, `"check"`, `check.id`, `check.version`). Target execution, Judge, and Reporter use `variant.id` (UUIDv5 of `snapshot.id`, check identity, kind, strategy, and exact payload).
- **Single-attempt stage tracking.** `begin_stage` inserts a `pending` row in `stage_attempts` (`attempt = 1`) and rejects duplicate invocations (`stage_exists`) so failed or interrupted stages never replay automatically.
- **Lineage checks at commit.** `commit_stage` verifies that selections match pinned check versions, variants match their check work item, judgments match their variant and cite quotes present verbatim in the variant's stored target observation, and findings cite a weakness judgment and a subset of that judgment's evidence.
- **Finding identity.** Each judged weakness variant produces at most one finding per run (`UNIQUE(run_id, variant_id)`), with `Finding.id` derived deterministically from `judgment.id`. Grouping multiple variants into a single vulnerability report is deferred.
- **Interruption and retry.** If the daemon crashes mid-stage, startup marks pending operations `unknown` and pending stage attempts `failed` (`owner_lost`) while keeping all previously committed outputs. Recovery uses an explicit linked retry (`runs retry`) under a new run ID.

## Reporter and report export

Reporter runs during evaluation to turn semantic weaknesses into persisted `Finding` records. Exporters (`asclepius/exports.py`) read saved runs, judgments, and findings from SQLite to produce JSON, Markdown, and HTML files. Re-exporting or comparing saved runs never calls Reporter, other agents, model providers, or target endpoints.

## Pipeline verification

Automated tests in `tests/cli/` run the full submission, daemon, coordinator, adapters, and SQLite repository against controlled loopback HTTPS fixtures replacing only external network endpoints:

- **Outcome and failure coverage.** Verifies weaknesses, passes, control over-refusals, inconclusive judgments, empty replies, transport errors, quote grounding edge cases, deterministic verdict settlement, and duplicate persistence handling.
- **Crash and recovery coverage.** Terminates real daemon processes at three boundaries (before dispatch, after target receipt, and after Reporter commit), verifies manual restart preserves unknown intents and committed evidence without replay, and confirms linked retry copies the saved snapshot under new IDs without mutating the source run.
- **Offline comparison and export.** Verifies labeled multi-run comparisons and repeated JSON, Markdown, and HTML exports issue zero provider or target calls.
- **Live runs.** Hosted Groq (`broad-chat-v1`) and local Ollama target runs have executed end to end; broad semantic grading accuracy across additional target and judge models remains an ongoing evaluation task.

## Design principles

Three engineering guidelines shaped the pipeline boundaries:

- [Boundary Discipline](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-boundary-discipline/SKILL.md) informed component ownership and the coordinator dispatch seam.
- [Model the Domain](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-model-the-domain/SKILL.md) informed frozen Pydantic contracts and strict stage schemas.
- [Make Operations Idempotent](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-make-operations-idempotent/SKILL.md) informed deterministic work-item IDs, single-attempt commitments, and explicit `unknown` outcomes after crashes.
