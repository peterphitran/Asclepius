# Feature guides

These guides explain what each part of Asclepius does today, how to run it from the terminal, and what limits apply. They match the scope in [product scope](../product.md) and the runtime boundaries in [implementation status](../status.md).

Hosted Groq chat evaluations (M1) and local Ollama chat targets (M2) are implemented on `main`, along with saved history, run comparisons, and local report exports. RAG ingestion and retrieval testing (M3) is planned for a future milestone and is separated from current behavior on each page.

| Feature | What it does |
| --- | --- |
| [Application profiles](profiles.md) | Save, update, list, and remove named target configurations. |
| [Target connections](connections.md) | Send bounded chat requests to hosted Groq endpoints or a local Ollama server. |
| [Evaluation checks](evaluations.md) | Run the built-in 20-check pack or a custom JSON plan through four evaluator roles. |
| [Background daemon](daemon.md) | Start, inspect, and gracefully stop the detached worker process. |
| [Runs](runs.md) | Submit, watch, cancel, and retry queued evaluations. |
| [History and comparisons](history.md) | Browse saved runs across restarts and compare outcomes side by side. |
| [Findings](findings.md) | Inspect evidence, requests, replies, and judgments for recorded weaknesses. |
| [Reports and charts](reports.md) | Export single runs or comparisons as JSON, Markdown, or self-contained HTML. |
| [User journeys](user-journeys.md) | Walk through complete workflows across all features. |

## Related references

- [Development guide](../development.md) documents environment setup, full CLI syntax, and verification scripts.
- [Verification guide](../verification.md) defines how fixture runs and live checks are validated.
- [Backend design](../specs/backend-design.md) covers local storage, daemon ownership, and lifecycle rules.
- [Evaluation pipeline](../specs/evaluation-pipeline.md) describes the four-role contract and evidence handoffs.
- [RAG testing](../specs/rag-testing.md) outlines the planned M3 ingestion, retrieval, and grounding contract.
- [Design review](../specs/design-review.md) tracks open decisions and defaults.
