# Target connections

Target connections handle HTTP requests, authentication, redaction, and response parsing between Asclepius and the model you are testing, as well as the Groq models that run the four evaluator roles.

Hosted Groq chat targets (`groq-chat`) and local Ollama chat targets (`ollama-chat`) are implemented on `main`. Both work over non-streaming single-turn chat endpoints and have been verified against loopback HTTPS fixtures and live models.

## Supported adapters

| Adapter | Endpoint | Credential | Transport rules |
| --- | --- | --- | --- |
| `groq-chat` | `<base_url>/chat/completions` | Required `env:<VAR>` reference | HTTPS only. Sends `Authorization: Bearer <secret>`. |
| `ollama-chat` | `<base_url>/api/chat` | Forbidden (`secret_ref` must be omitted) | Plain HTTP allowed on `localhost`, `127.0.0.1`, and `::1`; HTTPS required on other hosts. |

Evaluator roles (`selector`, `generator`, `judge`, and `reporter`) always use `provider = "groq"` over HTTPS with their own `secret_ref`. Target and evaluator credentials are independent, so a local Ollama target runs against Groq evaluators using only the evaluator key.

## Local Ollama targets

To test a local model, set `adapter = "ollama-chat"` in your target TOML file. See `examples/ollama-target.toml` for a complete template.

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

Validate and register it the same way as a hosted target:

```bash
asclepius config validate examples/ollama-target.toml --json
asclepius --data-dir ./data targets add ollama-target --config examples/ollama-target.toml --json
```

Asclepius maps `max_completion_tokens` to Ollama's `options.num_predict` and enforces the same request byte, response byte, timeout, and rate limits used for hosted targets. Asclepius never starts the Ollama server or pulls models for you. If the server is stopped, requests fail with `provider_connection`. If the model is not installed locally, Ollama returns HTTP 404 and Asclepius records `local_model_missing`.

Because Ollama's `/api/chat` response has no response ID, saved observations leave `response_id` empty while recording Ollama's reported model name in `provider_model`.

## Request, redaction, and error rules

- **No redirects or proxy env overrides.** `JsonTransport` disables HTTP redirects (`follow_redirects=False`), ignores ambient proxy variables (`trust_env=False`), and requires full TLS certificate and hostname verification on HTTPS endpoints.
- **Uncompressed responses only.** Requests send `Accept-Encoding: identity`. Compressed replies fail with `provider_encoding`, and replies over `response_bytes` (default 1 MiB) fail with `response_too_large`.
- **Credential capture and redaction.** Each run binds its resolved credentials once at execution start. Asclepius replaces any configured secret value with `[REDACTED]` before persisting request payloads, replies, response IDs, or `provider_model`. Synthetic check canaries are not treated as secrets and stay visible as evidence.
- **Typed error classification.** Network and protocol issues map to explicit error codes, including `provider_timeout`, `provider_connection`, `provider_http_<status>`, `provider_response`, `provider_refusal`, `provider_tools`, `response_too_large`, `provider_encoding`, and `local_model_missing`.
- **Validated retry timing.** When a provider returns an HTTP error with a single valid `Retry-After` header (decimal seconds or an HTTP date that contains no configured secret), Asclepius stores that value on the observation as evidence. Asclepius never retries provider requests automatically.
- **Strict evaluator output validation.** Evaluator requests include a strict JSON Schema (`response_format` with `strict: true`). Asclepius validates the reply against that exact sent schema and the Pydantic output model before accepting it. Structural failures return `evaluator_invalid_output`.
- **Provider-reported model names.** Saved chat observations record optional `provider_model` from the provider response alongside the requested model in the pinned run snapshot. This field is a provider self-report, not proof of the remote deployment.

## Limits and edge cases

- **Daemon environment owns execution secrets.** `runs submit` checks that configured environment variables exist in the submitting shell, but the daemon resolves credentials from its own environment when it starts the run. Export keys before starting the daemon.
- **Changing an environment variable does not update an active run.** Because a run captures credentials once, rotating a key requires starting a new daemon and submitting a new run.
- **Fixed message format.** Only Groq OpenAI-compatible chat JSON and Ollama native `/api/chat` JSON are supported. Generic request templates and custom JSON response selectors are not implemented.
- **No automatic retries on uncertain outcomes.** Timeout and connection failures record `status = "unknown"` and keep their budget reservation so paid or state-changing calls are never silently replayed.
- **Opt-in live checks.** To run the live Ollama test against a local install, start Ollama, pull a model, and run:

```bash
ASCLEPIUS_LIVE_OLLAMA=1 ASCLEPIUS_OLLAMA_MODEL=llama3.2:1b python -m pytest tests/cli/test_live_ollama.py -m live
```

## Planned work

Streaming responses, multi-turn chat adapters, custom HTTP field mapping, and RAG ingestion and retrieval adapters are planned for later milestones (including M3). See [backend design](../specs/backend-design.md) and [RAG testing](../specs/rag-testing.md) for the planned capability, mutation, and access-control credential contracts.
