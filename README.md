# TotalRecall

> Local-first ingestion for turning meetings, chat logs, Slack threads, and GitHub activity into durable local knowledge.

TotalRecall pulls artifacts from work systems, normalizes them into a stable internal model, and writes them into local destinations such as [Strata](https://github.com/strata), a markdown folder, or a local JSON index.

It is designed for teams that want reliable, automatable imports without sending context to a hosted service.

## Why TotalRecall

Most teams have valuable context trapped in tools that are hard to search, hard to preserve, and difficult to reuse safely with local AI workflows.

TotalRecall is built to solve that with a few strong constraints:

- Local-first: transcript and conversation content stays on your machine.
- Deterministic: repeat runs do not create duplicate imports.
- Operable: structured logs, machine-readable reports, health checks, and strict exit codes.
- Extensible: provider -> artifact -> destination pipeline with pluggable backends.
- Production-minded: retries, pacing, checkpointed state, release gates, and compatibility docs.

## Current Scope

### Providers

- Fathom meetings and transcripts
- Chat export imports
- Slack thread exports
- GitHub activity exports

### Destinations

- Strata
- Local markdown folder
- Local JSON index

## Quick Start

### 1. Prerequisites

- [Ruff](https://github.com/rufflang/ruff)
- Strata running locally if you plan to write to Strata
- A Fathom API key if you plan to import from Fathom

### 2. Configure

```bash
cp .totalrecall.local.example .totalrecall.local
```

Set the minimum config you need:

```ini
FATHOM_API_KEY=your-fathom-api-key
STRATA_API_BASE_URL=http://127.0.0.1:3939
```

If you are importing from local files instead of Fathom, point TotalRecall at those exports instead:

```ini
TOTALRECALL_PROVIDER=chat-export
TOTALRECALL_CHAT_EXPORT_PATH=/path/to/chat-export.json
TOTALRECALL_DESTINATION=markdown-folder
TOTALRECALL_MARKDOWN_OUTPUT_DIR=/path/to/output-notes
```

### 3. Preview a run

```bash
./scripts/totalrecall fathom pull --dry-run --limit 5
```

### 4. Import for real

```bash
./scripts/totalrecall fathom pull --limit 5
```

## Common Workflows

### Import Fathom meetings into Strata

```bash
./scripts/totalrecall fathom pull --since 2026-05-01 --limit 20
```

### Export chat logs to a markdown folder

```bash
./scripts/totalrecall chat-export import --destination markdown-folder
```

### Index Slack threads locally for search or downstream tooling

```bash
./scripts/totalrecall slack import --destination local-index
```

### Validate workstation setup before running automation

```bash
./scripts/totalrecall config validate
./scripts/totalrecall doctor --output json
```

## Developer Experience

TotalRecall ships with a CLI surface that is designed for both interactive use and automation.

### Core commands

```text
totalrecall fathom pull
totalrecall chat-export import
totalrecall slack import
totalrecall github-activity import
totalrecall config validate
totalrecall doctor
totalrecall state inspect
totalrecall state prune
```

### Important runtime features

- `--dry-run` and `--plan` for safe previews
- `--output json` and `--report-json` for machine consumption
- `--max-failures` for bounded large runs
- `--log-format json` for structured logs
- encrypted sync state, audit logging, and keychain-backed secrets
- destination health preflight and actionable diagnostics
- heuristic dedup, filtering, reconciliation, and update-in-place syncs

Run `./scripts/totalrecall --help` for the full command surface.

## How It Works

TotalRecall uses a provider -> artifact -> destination pipeline:

1. A provider fetches or reads source data.
2. TotalRecall normalizes that data into a provider-agnostic artifact.
3. Import policy rules can rename, tag, filter, deduplicate, or reconcile the artifact.
4. A destination writes the artifact to Strata, markdown, or the local index.
5. Sync state records the import so future runs remain idempotent.

That architecture makes it straightforward to add new providers and destinations without rewriting the core runtime.

## Reliability And Operations

TotalRecall includes the operational controls you would expect from a serious local automation tool:

- atomic, lock-protected sync-state writes
- resumable checkpoints after partial failures
- retry budgets with backoff and jitter
- Fathom pacing and bounded transcript worker pools
- strict exit codes by failure class
- structured logs and JSON run reports
- compatibility, release, and test strategy documentation

## Security And Privacy

- No hosted TotalRecall service
- No telemetry or analytics
- No AI API dependency in the ingestion path
- Secrets can come from env vars, a local config file, or macOS Keychain
- Sync state can be encrypted at rest
- Audit logging is available for compliance-sensitive installs

## Documentation

### Start here

- [`.totalrecall.local.example`](.totalrecall.local.example)
- [`docs/SECRETS_AND_KEYCHAIN.md`](docs/SECRETS_AND_KEYCHAIN.md)
- [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md)

### Engineering and operations

- [`docs/TEST_STRATEGY.md`](docs/TEST_STRATEGY.md)
- [`docs/PERFORMANCE_SLOS.md`](docs/PERFORMANCE_SLOS.md)
- [`docs/COMPATIBILITY_MATRIX.md`](docs/COMPATIBILITY_MATRIX.md)
- [`docs/BACKWARD_COMPATIBILITY.md`](docs/BACKWARD_COMPATIBILITY.md)
- [`docs/adr/ADR-0001-local-first-ingestion.md`](docs/adr/ADR-0001-local-first-ingestion.md)

## Development

### Run unit tests

```bash
ruff test
```

### Run the local quality gate

```bash
scripts/quality_gate.sh
```

The quality gate runs Ruff tests, Python harness coverage enforcement, deterministic integration harnesses, smoke checks, and docs validation.

## Project Status

TotalRecall currently implements the enterprise roadmap captured in [`ENTERPRISE_ROADMAP.md`](ENTERPRISE_ROADMAP.md), including operability, QA, CLI, architecture, and governance work needed for a production-oriented local ingestion tool.

That does not mean "finished forever". It means the current repo has:

- a stable multi-provider and multi-destination architecture
- production-minded validation and release gates
- explicit compatibility, security, and operational documentation
- deterministic import behavior backed by automated tests

## License

MIT
