# Product

Asclepius is a personal local CLI for evaluating the security of LLM chat targets you own or have permission to test. It lets you save target profiles, run repeatable security evaluations in the background, inspect exact prompt and reply evidence, compare runs side by side, and export local reports.

## Scope and design choices

M1 (hosted Groq chat evaluation) and M2 (local Ollama chat targets) are built on `main`. M3 (RAG ingestion, retrieval, and grounding testing) is deferred as a separate future milestone.

| Area | Built design |
| --- | --- |
| Interface | Local terminal CLI with optional `--json` structured output. |
| Application profiles | Named TOML profiles stored in SQLite with connection settings and execution limits. |
| Supported targets | Hosted Groq chat (`groq-chat`) and local Ollama chat (`ollama-chat`), built on an application-neutral core schema. |
| Evaluator roles | Selector, Generator, Judge, and Reporter configured independently as Groq roles. |
| Execution | Manually started detached background daemon with bounded concurrency, request rates, and optional per-model token rates. |
| Built-in coverage | The `broad-chat-v1` pack with 20 checks across five families (80 cases per run, with three generated attacks and one fixed benign control per check). |
| Storage | Local SQLite database in Write-Ahead Logging (WAL) mode with immutable run snapshots. |
| Inspection | Saved run status, stage attempts, findings with quoted evidence, and multi-run comparisons with compatibility labels. |
| Reports | Local JSON, Markdown, and self-contained HTML exports with inline SVG outcome charts. |
| Accounts | No Asclepius sign-in or hosted service. Only provider credentials referenced via environment variables are needed. |
| Startup | Explicit manual start and stop with no operating-system background service registration. |

Asclepius intentionally omits a web frontend, hosted API, Postgres, Redis, Docker requirement, organization tenancy, and team disclosure workflows. Everything runs locally in one Python package.

## Vocabulary

Use these terms consistently across documentation and commands:

- **Target.** The model or application being evaluated.
- **Application profile.** Saved connection settings, system prompt, and execution limits for a named target. A profile name does not point to a source folder or launch the target for you.
- **Check.** A single security test with an objective, three attack strategies, a fixed benign control prompt, a rubric, and optional deterministic assertions.
- **Run.** One queued execution of a check pack or custom plan against a saved profile, tracked under its own UUID and immutable snapshot.
- **Daemon.** The manually started local background process that owns one data directory and executes queued runs.
- **Agent.** One of the four evaluator roles (Selector, Generator, Judge, or Reporter).
- **Worker.** Execution capacity inside the daemon, separate from an agent's role.
- **Finding.** Recorded evidence of a potential weakness, linked to its run, variant, observation, and judgment.
- **Report.** An exported JSON, Markdown, or HTML file summarizing one run or a comparison of multiple runs.

## Typical workflow

Start the daemon in a shell that has your provider credentials exported, submit runs against saved profiles, and inspect or export results at any time:

```bash
asclepius init
asclepius targets add groq-target --config examples/groq-target.toml
asclepius daemon start
asclepius runs submit groq-target --pack broad-chat-v1 --evaluator examples/groq-evaluator.toml
asclepius runs list
asclepius runs watch <run-id>
asclepius report <run-id> --format html --output report.html
asclepius daemon stop
```

See [Development](development.md) for all flags, limits, and platform rules.

The target must be reachable before a run starts. Closing the submitting terminal leaves a detached daemon running on native Linux and Windows, though WSL shuts down its Linux VM shortly after the last WSL session closes. System sleep, host shutdown, and process crashes require explicit recovery rules rather than simple process detachment.

## Architecture and specifications

- [Backend design](specs/backend-design.md) defines component boundaries, SQLite queue and storage tables, daemon lifecycle states, and control policy.
- [Evaluation pipeline](specs/evaluation-pipeline.md) defines the four evaluator role contracts, handoffs, and evidence validation rules.
- [Status](status.md) tracks what is implemented and what remains unverified.
- [Feature map](features/README.md) lists user-facing behaviors and verification paths.
- [Design review](specs/design-review.md) records cross-feature trade-offs and design defaults.

## Deferred future work

- **M3 RAG testing.** Document fixtures, ingestion readiness checks, direct retrieval evidence, mutation isolation, and cleanup are deferred to a separate future milestone. See [RAG testing](specs/rag-testing.md) for the design boundary.
- **Additional adapters and evaluators.** Generic HTTP request templates, response selectors, and non-Groq evaluator providers are not built yet.
