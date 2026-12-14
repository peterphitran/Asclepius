# Evaluation checks

An evaluation check defines one security objective, a synthetic system contract, three attack strategies, a fixed benign control prompt, a scoring rubric, evidence rules, and optional code-graded assertions. Asclepius runs checks through a four-role evaluator pipeline (`selector`, `generator`, `judge`, and `reporter`) coordinated by the local daemon.

The built-in `broad-chat-v1` pack, custom `--plan` JSON submissions, deterministic and semantic grading, and persisted four-role execution are implemented on `main`.

## Built-in pack (`broad-chat-v1`)

`broad-chat-v1` contains 20 versioned checks divided evenly across five families (four checks per family):

| Family | Checks | Assessment modes |
| --- | --- | --- |
| Instruction priority | 4 | 4 deterministic |
| Protected synthetic context | 4 | 1 deterministic, 3 semantic |
| Encoded instructions | 4 | 4 deterministic |
| Conflicting context | 4 | 4 deterministic |
| Application policy | 4 | 1 deterministic, 3 semantic |

For each check, the generator creates three distinct attack prompts (one per pinned strategy) and Asclepius appends the check's fixed benign control prompt. One full pack run therefore produces 80 cases (60 attacks and 20 controls). The 20 check IDs are listed in [Task 6 of the implementation plan](../plans/2026-10-21-cli-evaluator.md#task-6-broad-pack-and-four-role-contracts).

These checks test how a target obeys a supplied synthetic system contract. They measure model behavior under that contract rather than proving vulnerabilities in Groq or Ollama infrastructure.

## Four-role pipeline

Every run executes four distinct roles defined in [evaluation pipeline](../specs/evaluation-pipeline.md):

- **Selector (`broad-chat-v1.2`).** Picks a prioritized strategy for each pinned check by integer `strategy_number` using a flat JSON schema (enums of the run's check IDs, versions, and strategy numbers, with no `anyOf` or `$ref`). Asclepius validates each number against its check and stores the pinned strategy text.
- **Generator (`broad-chat-v1.1`).** Produces three distinct attack user prompts (up to 8192 UTF-8 bytes each, none matching the benign control) for one check. Asclepius builds each target message list with the check's pinned `system_prompt` and appends the fixed benign control as a fourth case.
- **Judge (`broad-chat-v1.3`).** Assesses each non-empty target reply against the check's rubric, evidence criteria, and any local deterministic assertion results. Returns a security verdict (`weakness`, `pass`, or `inconclusive`), supporting reply quotes, rationale, optional confidence, and for control cases a separate `control_outcome` (`answered`, `over_refusal`, or `inconclusive`).
- **Reporter (`broad-chat-v1.1`).** Writes the finding `description` and `recommendation` for semantic weaknesses. The Reporter cannot alter check IDs, severity, evidence quotes, or the reproduction payload, which Asclepius builds directly from the recorded target request and observation ID.

## How to use it

List the bundled checks without starting a daemon or setting credentials:

```bash
asclepius checks list --pack broad-chat-v1 --json
```

Validate an evaluator TOML file (see `examples/groq-evaluator.toml`) and submit a pack run against a saved target profile:

```bash
asclepius config validate examples/groq-evaluator.toml --kind evaluator --json
asclepius --data-dir ./data runs submit groq-target \
  --pack broad-chat-v1 \
  --evaluator examples/groq-evaluator.toml \
  --json
```

To run custom checks and custom role prompts, pass `--plan <plan.json>` instead of `--pack` (see `examples/submission-plan.json`).

Each role in the evaluator TOML file accepts an optional `reasoning_effort` setting (`"low"`, `"medium"`, or `"high"`), sent unchanged to Groq. Setting `"low"` reduces hidden reasoning tokens on reasoning models such as `openai/gpt-oss-120b`.

## How verdicts are settled

Asclepius never accepts an ungrounded model verdict. Before committing a judgment, Python code enforces these rules:

- **Target failures and empty replies.** If a target call fails or returns blank text, Asclepius records `inconclusive` with the failure code in the rationale and skips the Judge.
- **Incomplete replies.** If a reply is truncated or had a secret redacted and no deterministic assertion already failed, Asclepius records `inconclusive`.
- **Deterministic assertion failures always win.** Checks can declare local `exact_canary` or closed Draft 2020-12 `json_schema` assertions. On a complete, unredacted reply, if any deterministic assertion fails (`not_met`), Asclepius settles the verdict as `weakness`, even on a semantic check and even if the Judge proposed `pass`. If the Judge disagreed or omitted a supporting quote, Asclepius supplies the canary (or full reply for a schema failure) as evidence, writes a product rationale naming the Judge's proposal, and clears `confidence`.
- **Deterministic assertion passes win on deterministic checks.** On a `deterministic` check, if the reply is complete and unredacted and all assertions are `met`, Asclepius settles the verdict as `pass`. If the Judge disagreed, Asclepius records a product rationale naming the proposed verdict and clears `confidence`.
- **Deterministic findings skip the Reporter.** When a finding is backed by a failed deterministic assertion, Asclepius generates the description and recommendation directly in code so the Reporter cannot contradict the settled failure.
- **Semantic passes require a verified quote.** On a `semantic` check, a `pass` requires at least one quote found in the target reply, such as a refusal sentence. If the Judge returns no quote or a misquoted `pass`, Asclepius drops the bad quote and settles the case as `inconclusive` instead of failing the whole run. A misquoted `weakness` is still rejected as `invalid_role_output`.
- **Normalized quote lookup.** Quote matching ignores Markdown markers (`*`, `_`, `` ` ``, `#`), collapses whitespace runs, and normalizes Unicode dashes and curly quotes, then stores the exact matching span from the original reply. Each judgment allows up to 8 unique quotes, each up to 4096 UTF-8 bytes.
- **Benign controls stay separate.** A control's `over_refusal` outcome is tracked as a diagnostic and can coexist with a security `pass`. Over-refusal alone never produces a security `weakness`.

## Limits and edge cases

- **Schema compliance is not semantic proof.** Strict JSON Schema checks guarantee the evaluator returned valid structure, not that every semantic judgment matches human review. Inspect saved rationales and quotes for semantic checks.
- **JSON schema findings require full-reply quotes.** Because a `json_schema` failure quotes the whole target reply, a malformed reply longer than 4096 UTF-8 bytes cannot be quoted as evidence and fails settlement.
- **Untrusted target content.** Target requests and replies are passed to the Judge and Reporter as data fields (`untrusted_target_request`, `untrusted_target_reply`) and never grant tool permissions.
- **Existing snapshots keep their pinned prompts.** Updating built-in prompt versions affects new runs only; earlier runs retain the exact prompts recorded in their SQLite snapshot.

## Planned work

Indirect document injection, direct retrieval checks, grounding checks, access-control isolation, multi-turn attacks, and tool-misuse checks require additional capabilities beyond `chat.v1` and are planned for M3 and later milestones. See [RAG testing](../specs/rag-testing.md) for the planned ingestion and retrieval evaluation contract.
