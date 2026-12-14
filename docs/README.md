# Documentation

Start with [Product](product.md) and [Status](status.md) for scope and current capabilities, then read the guide or specification that matches your task.

| Document | Owns |
| --- | --- |
| [Product](product.md) | Purpose, built scope, shared vocabulary, CLI workflow, and deferred milestones. |
| [Status](status.md) | Completed milestones, implemented modules, known limits, and unverified areas. |
| [Development](development.md) | Python setup, CLI commands, daemon control, storage maintenance, and test commands. |
| [Code reference](code-reference.md) | Plain-English reference for every module, class, function, and constant in `asclepius`. |
| [Verification](verification.md) | Shared proof standards and feature-map conventions. |
| [Feature map](features/README.md) | User-visible behaviors and per-feature verification paths. |
| [Backend design](specs/backend-design.md) | Component boundaries, SQLite queue and storage design, and daemon lifecycle rules. |
| [Evaluation pipeline](specs/evaluation-pipeline.md) | Four evaluator role contracts, handoffs, and evidence provenance. |
| [RAG testing](specs/rag-testing.md) | Deferred M3 design for document fixtures, ingestion readiness, retrieval evidence, isolation, and cleanup. |
| [Design review](specs/design-review.md) | Cross-feature trade-offs, defaults, and open product questions. |
| [Implementation plan](plans/2026-10-21-cli-evaluator.md) | Completed M1 and M2 task breakdown, file ownership, and acceptance gates. |

## Documentation rules

- **Single source of truth.** Define each fact in its owning document and link to it from other pages.
- **Consistent vocabulary.** Use the product terms defined in [Product](product.md) across docs and CLI help.
- **Separate built work from proposals.** Describe implemented behavior in present tense and mark unbuilt ideas as deferred or proposed.
- **Keep status and proof separate.** Record code changes in [Status](status.md) and observed test evidence in verification reports.
- **Organize specs and plans cleanly.** Keep technical designs under `docs/specs/` and execution plans under `docs/plans/`. Plan checkboxes track execution progress, not design approval or runtime proof.
- **Prune obsolete drafts.** Keep superseded proposals and old task logs out of the documentation tree.
