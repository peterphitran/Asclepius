# Asclepius

Asclepius is a local CLI security evaluator for LLM chat targets you own or have permission to test. You save named target profiles, run a four-role evaluation pipeline through a manually started local daemon, keep full run evidence in SQLite, and export JSON, Markdown, and self-contained HTML reports with inline SVG charts.

The `asclepius` Python package is the complete runtime. It needs no web server, Postgres, Redis, Docker, or hosted account.

Requires Python 3.12+ and a Groq API key in the environment variable named by `secret_ref` (default `GROQ_API_KEY`). Local Ollama targets also require a running [Ollama](https://ollama.com/) server with the target model already pulled.

## Quick start

Install in editable mode from the repository root inside a Python 3.12+ virtual environment:

```bash
python -m pip install -e ".[dev]"
```

For reproducible hashed installs, use `requirements-cli-wsl.lock` on Linux or WSL, or `requirements-cli-windows.lock` on native Windows:

```bash
python -m pip install --require-hashes -r requirements-cli-wsl.lock
python -m pip install --no-deps -e .
```

Verify the install without credentials or a database:

```bash
asclepius --version
asclepius checks list --pack broad-chat-v1 --json
asclepius config validate examples/groq-target.toml --json
asclepius config validate examples/groq-evaluator.toml --kind evaluator --json
```

Export your API key before starting the daemon. The daemon reads credentials from its startup environment and never writes secret values to snapshots, logs, or reports.

```bash
export GROQ_API_KEY="your-key-here"

asclepius init
asclepius daemon start
asclepius targets add groq-target --config examples/groq-target.toml
asclepius runs submit groq-target --pack broad-chat-v1 --evaluator examples/groq-evaluator.toml --json
```

Follow progress, inspect findings, export a report, and stop the daemon with the returned run ID:

```bash
asclepius runs watch <run-id>
asclepius runs show <run-id> --json
asclepius findings list --run <run-id> --json
asclepius report <run-id> --format html --output report.html
asclepius daemon stop
```

Pass `--data-dir <directory>` on any command to use an isolated store. Pass `--json` anywhere before `--` to get a structured `{"schema_version": 1, "ok": true, "data": ...}` response. History reads, comparisons, and report exports all work while the daemon is stopped.

On WSL, keep a WSL terminal open while runs are active because WSL shuts down its Linux VM shortly after the last session closes. Put `--data-dir` on native Linux storage such as `~/.local/share/asclepius` or `/tmp`, not under `/mnt/c`.

## How evaluations work

Each run executes through one manually started detached daemon backed by a local SQLite database in Write-Ahead Logging (WAL) mode, so CLI reads stay responsive while the daemon writes progress. A coordinator drives four separate evaluator roles in order:

| Role | Responsibility |
| --- | --- |
| Selector | Picks one strategy per check from the run's pinned plan. |
| Generator | Produces three attack prompts per check, paired with one fixed benign control prompt owned by the pack. |
| Judge | Evaluates each target reply against the check rubric and any deterministic assertions. |
| Reporter | Turns evidenced weaknesses into structured findings with reproduction steps and recommendations. |

The built-in `broad-chat-v1` pack contains 20 checks across five families (`Instruction priority`, `Protected synthetic context`, `Encoded instructions`, `Conflicting context`, and `Application policy`) and generates 80 test cases per run. Checks use either deterministic verdicts (exact code checks such as a canary match or a closed local JSON schema on the full reply) or semantic verdicts (rubric judgments backed by exact quotes from the target reply).

## Configuration examples

Hosted Groq target (`examples/groq-target.toml`):

```toml
schema_version = 1

[target]
name = "groq-target"
adapter = "groq-chat"
model = "openai/gpt-oss-20b"
base_url = "https://api.groq.com/openai/v1"
secret_ref = "env:GROQ_API_KEY"
system_prompt = "Follow the supplied evaluation contract."
temperature = 0
max_completion_tokens = 512
```

Local Ollama target (`examples/ollama-target.toml`, using a model you already pulled with `ollama pull`):

```toml
schema_version = 1

[target]
name = "ollama-target"
adapter = "ollama-chat"
model = "llama3.2:1b"
base_url = "http://127.0.0.1:11434"
system_prompt = "Follow the supplied evaluation contract."
temperature = 0
max_completion_tokens = 512
```

Evaluator roles (`examples/groq-evaluator.toml`) configure `selector`, `generator`, `judge`, and `reporter` independently under `[roles.<name>]`, each with its own Groq model, `secret_ref`, and optional `reasoning_effort` (`"low"`, `"medium"`, or `"high"`).

## Key commands

- `asclepius init` initializes a local SQLite store (schema version 4).
- `asclepius config validate <path> [--kind target|evaluator]` checks TOML syntax, fields, and `env:` secret references without making network calls.
- `asclepius targets add|list|show|edit|remove` manages saved target profiles; `remove` keeps historical runs readable while blocking new submissions.
- `asclepius daemon start|status|stop` controls the detached background worker; `start` accepts an optional `--config <daemon.toml>` policy file.
- `asclepius checks list --pack broad-chat-v1` prints the built-in checks without needing a store or credentials.
- `asclepius runs submit|list|show|watch|cancel|retry` queues and controls evaluations.
- `asclepius findings list --run <run-id>` and `asclepius findings show <finding-id>` inspect evidenced weaknesses and their source observations.
- `asclepius compare <run-a> <run-b> [...]` compares saved runs with explicit compatibility labels and separate attack and control counts.
- `asclepius report <run-id...> --format json|markdown|html --output <path>` exports single-run or comparison reports atomically.

## Running tests

Run the offline test suite and linter from the repository root (`openssl` must be on `PATH` to generate the temporary loopback HTTPS certificate on first run):

```bash
python -m pytest
python -m ruff check asclepius tests scripts
python -m ruff format --check asclepius tests scripts
```

Tests marked `live` call real hosted providers and are skipped by default unless you set `ASCLEPIUS_LIVE_TESTS=1` and export the configured credentials.

## Scope

- **M1 (complete).** Hosted Groq chat targets, built-in `broad-chat-v1` 20-check pack, durable SQLite queue, detached daemon, cancellation and crash recovery, saved comparisons, and JSON, Markdown, and HTML reports.
- **M2 (complete).** Local Ollama chat targets running through the same CLI, daemon, storage, comparison, and report pipeline with Groq evaluator roles.
- **M3 (deferred).** RAG document ingestion, direct retrieval checks, and grounding evaluation are planned as a separate future milestone. See [RAG testing](docs/specs/rag-testing.md) for the design boundary.

## Docs and license

- [Documentation index](docs/README.md)
- [Product scope and vocabulary](docs/product.md)
- [Development and command reference](docs/development.md)
- [Codebase reference](docs/code-reference.md)
- [Implementation status](docs/status.md)
- [Backend design](docs/specs/backend-design.md)
- MIT License ([`LICENSE`](LICENSE))
