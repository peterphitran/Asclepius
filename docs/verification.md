# Verification

The [feature map](features/README.md) defines which user behaviors need coverage. This document defines the shared proof standards; individual feature files list only their specific actions, commands, and gotchas.

## Before running a check

Record the repository checkout state and note any uncommitted local edits before starting. Always use an isolated fixture target, a disposable `--data-dir`, and daemon instances created solely for the check. Follow [Development](development.md) for current CLI syntax and setup rules.

Keep different levels of proof clearly separated:

- **Offline fixture proof.** Verifies configuration validation, profile management, daemon lifecycle, four-role pipeline mechanics, cancellation, crash recovery, comparisons, and report exports through real CLI subprocesses, SQLite, and deterministic loopback HTTPS servers.
- **Live model acceptance.** Verifies real provider compatibility and produces sample transcripts for manual semantic review. Offline fixture verdicts never prove live model accuracy.
- **Host lifecycle acceptance.** Verifies physical human terminal closure, system sleep, and host shutdown. Software-sent signals and automated creator-exit checks do not substitute for physical host tests.
- **Capability-specific proof.** The [backend design](specs/backend-design.md) defines runtime acceptance criteria and the [evaluation pipeline](specs/evaluation-pipeline.md) defines role-level checks. When deferred M3 RAG testing is built, chat-only proof cannot stand in for the fixture, indexing, retrieval, isolation, and cleanup checks defined in [RAG testing](specs/rag-testing.md).

## Proof standards

- **Pair every action with observed evidence.** Record the exact command and exit code alongside the resulting HTTP exchange, fixture request log, SQLite state, or exported report.
- **Cover non-happy paths.** Exercise invalid input, empty states, transport errors, interruption, cancellation, and persistence across restarts in addition to the success path.
- **Mock only the external boundary.** Replace only the remote target or model provider with a controlled loopback server so submission, daemon scheduling, SQLite persistence, and report generation run unmodified.
- **Report gaps and missing prerequisites plainly.** State every skipped check, missing credential, or unimplemented path rather than implying full coverage.
- **Write clean, credential-free records.** Log the source checkpoint, setup steps, concrete observations, remaining gaps, and cleanup results. Never include API keys or secrets.
- **Clean up safely.** Stop only daemon or server processes you started for the check, remove scratch data directories, and keep exported evidence artifacts needed for review.

A passing unit test does not prove a working detached daemon. A healthy status response does not prove database readiness. Pre-seeded database rows do not prove end-to-end target execution.

## Feature-map convention

Each file under `docs/features/` uses four sections: sub-features, user entry point, terminal driving, and gotchas. Stable feature IDs support focused verification, while [user journeys](features/user-journeys.md) cover workflows that span multiple features.

This format is adapted from [poteto's example](https://github.com/poteto/verification-skill-example/blob/main/.cursor/skills/verify-atlas/references/features/README.md) and [verification guidance](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md). The linked [article](https://x.com/poteto/article/2094457600259842065?lang=en) was reviewed through its [readable mirror](https://threadnavigator.com/thread/2094457600259842065/).
