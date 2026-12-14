# Background daemon

The daemon is a local background process that claims queued runs from SQLite, enforces concurrency and rate limits, and drives the four-agent evaluation coordinator. You start and stop it explicitly; Asclepius never installs a system service or starts the daemon automatically.

Detached startup, OS lock ownership, heartbeats, concurrency and token-rate enforcement, graceful draining, and crash recovery are implemented on `main`.

## Capabilities

- **Start (`daemon start`).** Launches one detached daemon process for the selected `--data-dir` and waits until it reports `ready`. Repeating `daemon start` while an owner is running returns the existing owner's status instead of starting a second copy.
- **Status (`daemon status`).** Reports the persisted instance UUID, PID, state (`stopped`, `starting`, `ready`, or `draining`), heartbeat timestamp, OS lock ownership (`owned`), heartbeat freshness (`responsive`), and whether it can execute runs (`execution_available`).
- **Stop (`daemon stop`).** Marks the running instance as `draining`, blocks new submissions and claims, waits for active runs to finish within `--timeout`, and exits cleanly.
- **Shared bounds.** Enforces global, per-kind, per-endpoint, per-origin, per-account, and per-`resource_key` concurrency limits, plus requests-per-minute and optional per-model tokens-per-minute windows across all active runs.
- **Restart recovery.** On startup, a new daemon marks any runs left in `running` state by a lost previous owner as `interrupted` while leaving `queued` runs ready to be claimed.

## How to use it

Export your provider credentials in the shell before starting the daemon. Wait timeouts (`--timeout`) default to 15 seconds and accept positive values up to 60 seconds. See [controlling the local daemon](../development.md#control-the-local-daemon) for full policy details.

```bash
export GROQ_API_KEY="your-key"
asclepius --data-dir ./data daemon start --json
asclepius --data-dir ./data daemon status --json
asclepius --data-dir ./data daemon stop --timeout 30 --json
```

To override runtime limits or trust a private TLS certificate authority, pass a TOML policy file at startup:

```bash
asclepius --data-dir ./data daemon start --config daemon.toml --json
```

```toml
ca_bundle = "/path/to/private-ca.pem"

[limits]
active_runs = 2
outbound_concurrency = 4
requests_per_minute = 60
tokens_per_minute = 6000
```

Daemon policy is frozen at startup. To change limits or the CA bundle, stop the daemon and start it again. Relative `ca_bundle` paths resolve next to the policy file.

## Default limits

When a run starts, Asclepius takes the stricter value between the daemon policy and the run's pinned profile `[limits]`.

| Limit | Default | Scope |
| --- | --- | --- |
| `active_runs` | `1` | Concurrent active runs |
| `outbound_concurrency` | `4` | Total in-flight provider requests |
| `target_concurrency` | `2` | In-flight target requests |
| `evaluator_concurrency` | `2` | In-flight evaluator requests |
| `target_calls` | `100` | Target calls per run |
| `evaluator_calls` | `220` | Evaluator calls per run |
| `total_calls` | `300` | Combined calls per run |
| `requests_per_minute` | `10` | Requests per 60-second window |
| `tokens_per_minute` | Unset | Optional per-model token window |
| `request_timeout_seconds` | `60` | Per-request HTTP deadline |
| `run_timeout_seconds` | `2700` | Total run deadline (45 minutes) |
| `completion_tokens` | `500000` | Reserved output tokens per run |
| `target_input_bytes` | `16384` | Max serialized target request body |
| `evaluator_input_bytes` | `65536` | Max serialized evaluator request body |
| `response_bytes` | `1048576` | Max response body (1 MiB) |

When `tokens_per_minute` is set, each request reserves an upper-bound estimate of its UTF-8 body bytes divided by 4 plus `max_completion_tokens`. When the provider returns measured token usage, that actual total replaces the estimate in the 60-second per-model window. A single request larger than the whole window still runs once the window is idle instead of stalling forever.

## Limits and edge cases

- **WSL shuts down when its last session closes.** On Windows Subsystem for Linux, WSL stops its Linux VM shortly after the last WSL terminal closes and kills the detached daemon mid-run. Keep at least one WSL terminal open while runs are active. `daemon start` prints a warning to stderr on WSL without changing JSON stdout.
- **Stop timeout does not kill the process.** If active work does not finish before `daemon stop --timeout <seconds>` expires, the CLI returns `daemon_draining` (exit 4) and leaves the daemon draining until active work finishes. Queued runs wait for a future manual start.
- **Startup timeout does not kill the child.** If `daemon start` times out, check `daemon status` and the instance log under `<data-dir>/logs/daemon-<instance-id>.log` before trying again.
- **Never delete lock files.** Readiness relies on both OS-held instance locks and a generation-specific readiness lock, plus a monotonic heartbeat updated every 2 seconds and treated as fresh for up to 10 seconds. Removing lock files does not transfer ownership safely.
- **Local storage only.** Asclepius rejects UNC paths, mapped network drives, remote filesystems, and Windows-mounted paths accessed from WSL (`/mnt/...`). Use a native local directory for each OS.
- **Sleep and shutdown interrupt work.** Heartbeat and run deadlines use monotonic elapsed clocks (`CLOCK_BOOTTIME` on Linux, `GetTickCount64` on Windows). When a machine sleeps past a deadline or shuts down, active calls fail as uncertain or the run is marked `interrupted` after restart. Detachment survives terminal close on native OSes, not host sleep or power loss.
- **Storage diagnostics stay redacted.** If the daemon hits a SQLite error, it logs bounded native SQLite error codes and `asclepius.*` stack frames to its instance log without raw SQL queries or credentials. Keep the log and database intact when investigating storage errors.

## Planned work

Dedicated cleanup budget reservations for remote RAG fixtures (M3) currently return `unsupported_operation`. Evaluation budgets are not reused for cleanup. See [RAG testing](../specs/rag-testing.md) for the planned shutdown cleanup contract.
