# Reports and charts

Reports export one saved run or a multi-run comparison to a local file in JSON, Markdown, or self-contained HTML. HTML reports include inline SVG bar charts of attack outcomes and collapsible sections for raw saved evidence.

Single-run and multi-run exports in all three formats, inline SVG outcome charts, and atomic locked file publication are implemented on `main` and work while the daemon is stopped.

## Capabilities

- **Single-run export (`report <run-id>`).** Writes full metadata, pinned configuration, attack and control denominators, token usage coverage, stage attempts, generated cases, observations, judgments, findings, and per-family counts.
- **Comparison export (`report <run-a> <run-b> ...`).** Includes the full `ComparisonAssessment` (relation, `checks_compatible`, and named differences), per-run summaries and charts, and aligned per-family comparison tables.
- **Safe overwrite protection.** Refuses to overwrite an existing file unless you pass `--overwrite`.

| `--format` | Output contents |
| --- | --- |
| `json` | Structured JSON (`report_schema_version = 1`) with `runs`, `summaries`, and `assessment` (`null` for a single run). |
| `markdown` | CommonMark document with per-family tables and untrusted JSON payloads wrapped in indented literal code blocks with control characters escaped. |
| `html` | Standalone HTML file with a strict Content-Security-Policy (`default-src 'none'`, inline styles only, no external scripts or requests), inline SVG attack outcome bar charts, headline summary blocks, collapsible `<details>` evidence sections, and HTML-escaped text. |

## How to use it

Choose an existing local output directory and the same `--data-dir` where the runs live. Repeated exports read SQLite only and make zero provider calls.

```bash
asclepius --data-dir ./data report <run-id> --format html --output reports/run.html --json
asclepius --data-dir ./data report <run-a> <run-b> --format markdown --output reports/comparison.md --json
asclepius --data-dir ./data report <run-id> --format json --output reports/run.json --json
```

To replace an existing regular report file, add `--overwrite`:

```bash
asclepius --data-dir ./data report <run-id> --format html --output reports/run.html --overwrite --json
```

See [comparing and exporting saved evidence](../development.md#compare-and-export-saved-evidence) for verification scripts and additional notes.

## What every report records

Every report includes a standard notice explaining how to read the numbers:

- Counts describe saved evidence at capture time (`captured_at`).
- `generated` counts are actual persisted cases; `planned_cases` is always `null` (unknown).
- Missing judgments are counted separately and are never treated as passes.
- Target delivery outcomes and security judgments are reported independently.
- Token totals (`input_tokens`, `output_tokens`) and `raw_content_bytes` cover measured observations only (`input_measured`, `output_measured`, `raw_bytes_measured`). Missing provider counters stay `null` rather than zero.
- Exporting a `queued` or `running` run produces a labeled point-in-time snapshot with `partial: true`, not a final report.

## Limits and edge cases

- **Parent directory must exist.** `report` does not create missing parent directories. Create the output directory first.
- **Existing files fail by default.** Without `--overwrite`, an existing destination fails with `export_exists` (exit 2).
- **Atomic locked writes leave a sibling lock file.** Asclepius serializes concurrent writers using a persistent hidden lock file (`.asclepius-export-<sha256>.lock`) in the output directory, writes to a temporary file, calls `fsync`, and publishes atomically (`os.link` without `--overwrite`, `os.replace` with `--overwrite`). Persistent lock files are intentional; do not delete them while exports run.
- **Unsafe destinations are rejected.** Symlinks, hardlinked files (`st_nlink != 1`), non-regular files, and reserved or malformed filenames fail with `export_unsafe`.
- **Failure visibility.** A failure before commit leaves any prior file intact. A post-commit durability or temp-cleanup error returns `export_committed` to warn you that the new file may already be visible on disk. Atomic replacement does not guarantee power-loss durability on Windows.
- **Reports are sensitive local artifacts.** HTML escaping, strict CSP headers, and terminal control-character sanitization keep prompts and target replies inert in browsers and editors, but reports still contain raw saved prompts and replies. Review them before sharing externally.

## Planned work

When M3 RAG testing is implemented, reports will also display corpus and query fixture versions, retrieval coverage denominators, and remote cleanup warnings while keeping retrieval relevance, grounding, and security pass rates separate. See [RAG testing](../specs/rag-testing.md).
