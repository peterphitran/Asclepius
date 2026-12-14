# Application profiles

An application profile stores the connection settings, system prompt, and execution limits for one target model or application. You register a profile once from a TOML file and refer to it by name or UUID whenever you submit a run.

Profile creation, editing, listing, inspection, and removal are implemented on `main` and stored in local SQLite.

## Capabilities

- **Validate (`config validate`).** Checks a target TOML file for syntax and schema errors without touching the database or calling a provider.
- **Add (`targets add`).** Saves a new profile with a unique name and generates a stable UUID.
- **List (`targets list`).** Pages through active saved profiles in ascending UUID order.
- **Show (`targets show`).** Prints the current revision and configuration of one profile by name or UUID.
- **Edit (`targets edit`).** Replaces a profile's configuration, increments its revision, and optionally renames it while keeping the same UUID.
- **Remove (`targets remove`).** Tombstones a profile so it cannot accept new runs or retries while preserving its historical identity and past runs.

## How to use it

Initialize a local data directory once, validate your target TOML file, and register the profile. See [managing local profiles](../development.md#manage-local-profiles-and-inspect-history) for more examples.

```bash
asclepius --data-dir ./data init
asclepius config validate examples/groq-target.toml --json
asclepius --data-dir ./data targets add groq-target --config examples/groq-target.toml --json
asclepius --data-dir ./data targets list --limit 50 --json
asclepius --data-dir ./data targets show groq-target --json
asclepius --data-dir ./data targets edit groq-target --config updated-target.toml --json
asclepius --data-dir ./data targets remove groq-target --json
```

A target TOML file defines `schema_version = 1`, a `[target]` section, and an optional `[limits]` section. The name passed to `targets add` must match `[target].name` in the file. Valid names start with an alphanumeric character and use up to 64 letters, digits, underscores, dots, or hyphens.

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

## Limits and edge cases

- **Profiles do not start targets.** Saving a profile does not launch a local server, discover a source folder, or test network reachability.
- **Existing runs keep immutable snapshots.** Editing or removing a profile never alters queued or completed runs. Every run stores a frozen copy of the profile configuration that was active when it was submitted.
- **Removed names stay reserved.** Removing a profile creates a tombstone. You cannot reuse a removed profile's name, and you cannot submit new runs or retry old runs against a removed profile. You can still filter history for it with `runs list --profile <profile-id>`.
- **Ambiguous selectors fail.** If a selector could match both a name and a UUID, the CLI rejects it instead of picking one silently.
- **Credentials stay out of storage.** Target files hold an environment variable reference such as `env:GROQ_API_KEY`, never a raw key. Asclepius resolves the environment variable at submission and again in the daemon when a run executes.
- **Shared endpoints can share limits.** Two profiles that point at the same underlying deployment can set the same optional `resource_key` in `[target]` so the daemon enforces concurrency caps across both profiles together.
- **Pagination uses ascending UUID order.** `targets list` defaults to `--limit 50`, accepts values from 1 to 500, and returns `items` plus `next_cursor`.

## Planned work

The profile schema is shared across hosted APIs, local Ollama targets, and future RAG targets (M3). Non-RAG profiles do not require corpus or retrieval fields. See [logical records](../specs/backend-design.md#logical-records) for the planned schema boundary.
