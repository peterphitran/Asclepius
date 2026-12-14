# Asclepius

Asclepius is a local CLI security evaluator for LLM chat targets you own or have permission to test. It saves named application profiles, runs a four-role evaluation pipeline (Selector, Generator, Judge, and Reporter) through a manually started local daemon, stores full run evidence in SQLite, and exports JSON, Markdown, and self-contained HTML reports with inline SVG charts.

The `asclepius` package is the complete runtime. It needs no web server, Postgres, Redis, Docker, or hosted account.

## Prerequisites

- Python 3.12 or newer.
- A Groq API key exported in the environment variable named by `secret_ref` (default `GROQ_API_KEY`) for Groq targets and evaluator roles.
- Optional: a local [Ollama](https://ollama.com/) server with an already pulled model when evaluating local targets. Asclepius never pulls models or starts Ollama for you.

## Install

From the repository root in a Python 3.12+ virtual environment:

```bash
python -m pip install -e ".[dev]"
```

For reproducible pinned installs, use the platform lock file (`requirements-cli-wsl.lock` on Linux/WSL or `requirements-cli-windows.lock` on native Windows):

```bash
python -m pip install --require-hashes -r requirements-cli-wsl.lock
python -m pip install --no-deps -e .
```

Verify the install without credentials or a database:

```bash
asclepius --version
asclepius --help
asclepius checks list --pack broad-chat-v1 --json
asclepius config validate examples/groq-target.toml --json
asclepius config validate examples/groq-evaluator.toml --kind evaluator --json
```

## Quickstart

Export the credential referenced by your configuration before starting the daemon. The daemon inherits credentials from its own startup environment; values are never written to snapshots, logs, or exports.

```bash
export GROQ_API_KEY="your-key-here"

asclepius init
asclepius daemon start
asclepius targets add groq-target --config examples/groq-target.toml
asclepius runs submit groq-target --pack broad-chat-v1 --evaluator examples/groq-evaluator.toml --json
```

Inspect progress, findings, comparisons, and reports using the returned run ID:

```bash
asclepius runs watch <run-id>
asclepius runs show <run-id> --json
asclepius findings list --run <run-id> --json
asclepius report <run-id> --format html --output report.html
asclepius daemon stop
```

Pass `--data-dir <local-directory>` on any command to isolate a store, and `--json` anywhere on the command line for a machine-readable `{"schema_version": 1, "ok": true, "data": ...}` envelope. History inspection, comparisons, and report export work while the daemon is stopped.

On WSL, keep a WSL session open while runs are active and put `--data-dir` on native Linux storage (such as `/tmp` or `~/.local/share/asclepius`), not on `/mnt/c`.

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

Local Ollama target (`examples/ollama-target.toml`):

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

Evaluator roles (`examples/groq-evaluator.toml`) configure `selector`, `generator`, `judge`, and `reporter` independently under `[roles.<name>]`, each with its own Groq model and `secret_ref`.

## Running tests

Run the offline test suite and linter from the repository root:

```bash
python -m pytest
python -m ruff check asclepius tests scripts
python -m ruff format --check asclepius tests scripts
```

Tests marked `live` make real provider calls and are skipped unless you opt in with `ASCLEPIUS_LIVE_TESTS=1` and supply the referenced credentials.

## Scope

- M1 (hosted Groq chat evaluation, built-in `broad-chat-v1` 20-check pack, durable SQLite queue, detached daemon, comparisons, and JSON/Markdown/HTML reports): complete.
- M2 (local Ollama chat targets through the same CLI, daemon, history, and export pipeline): complete.
- M3 (RAG ingestion, direct retrieval, and grounding evaluation): deferred as a separate future milestone. See [RAG testing](docs/specs/rag-testing.md) for the design boundary.

## Documentation

- [Documentation index](docs/README.md)
- [Development and command reference](docs/development.md)
- [Codebase reference](docs/code-reference.md)
- [Implementation status](docs/status.md)
- [Backend design](docs/specs/backend-design.md)
