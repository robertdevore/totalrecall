# TotalRecall

> Local-first ingestion tool for importing meetings, transcripts, AI chat logs, Slack threads, GitHub activity, docs, and other work artifacts into [Strata](https://github.com/strata), your local note-taking app / second brain.
>
> Built with [Ruff](https://github.com/rufflang/ruff).

## Vision

TotalRecall ingests work artifacts from multiple sources into Strata so AI agents can work with complete local context. Everything stays on your machine — no cloud, no telemetry, no third-party services.

### Current Scope: Multi-Provider → Multi-Destination

```
Fathom meetings / chat exports / Slack threads / GitHub activity
                             ↓
                        TotalRecall
                             ↓
         Strata / markdown folder / local JSON index
```

### Available Providers

- Fathom meetings + transcripts
- Local chat export imports
- Slack thread exports
- GitHub activity exports

### Future Providers (not implemented yet)

- Claude exports
- Gmail
- Google Docs
- Linear / Jira
- Cursor / Codex logs

### Available Destinations

- Strata
- Local markdown folder
- Local JSON index for search/analytics

### Future Destinations (not implemented yet)

- Additional database/search backends

## Quick Start

### Prerequisites

1. [Ruff](https://github.com/rufflang/ruff) installed (`ruff --version`)
2. [Strata](https://github.com/strata) running locally (`http://127.0.0.1:3939`)
3. A [Fathom](https://fathom.video) account with API access

### Setup

```bash
# Clone or navigate to the TotalRecall directory
cd /path/to/totalrecall

# Create your local config (git-ignored)
cp .totalrecall.local.example .totalrecall.local

# Edit .totalrecall.local and add your Fathom API key:
#   FATHOM_API_KEY=your-key-here

# Or set it as an environment variable:
export FATHOM_API_KEY=your-key-here
```

### Usage

```bash
# Using the wrapper script (recommended)
./scripts/totalrecall fathom pull --dry-run --limit 5

# Or directly with Ruff
ruff run main.ruff -- fathom pull --dry-run --limit 5

# Import recent meetings
./scripts/totalrecall fathom pull --limit 5

# Import meetings since a date
./scripts/totalrecall fathom pull --since 2026-05-01

# Import local chat exports into a markdown folder
./scripts/totalrecall chat-export import --destination markdown-folder

# Import Slack threads into the local JSON index
./scripts/totalrecall slack import --destination local-index

# Import GitHub activity into Strata
./scripts/totalrecall github-activity import --limit 20

# Import Fathom artifacts into the local JSON index destination
./scripts/totalrecall fathom pull --destination local-index --limit 5

# Run again — duplicates are automatically skipped
./scripts/totalrecall fathom pull --limit 5

# Force re-import
./scripts/totalrecall fathom pull --limit 1 --force

# Verbose output
./scripts/totalrecall fathom pull --dry-run --limit 3 --verbose

# Validate configuration and destination reachability
./scripts/totalrecall config validate

# Full workstation diagnostic output
./scripts/totalrecall doctor --output json

# Inspect or prune sync state
./scripts/totalrecall state inspect --limit 10
./scripts/totalrecall state prune --before 2026-01-01 --dry-run
```

## Command Reference

```
totalrecall fathom pull [options]
totalrecall chat-export import [options]
totalrecall slack import [options]
totalrecall github-activity import [options]
totalrecall config validate [options]
totalrecall doctor [options]
totalrecall state inspect [options]
totalrecall state prune --before YYYY-MM-DD [options]
```

### Options

| Option | Description |
|--------|-------------|
| `--since YYYY-MM-DD` | Only import meetings after this date |
| `--before YYYY-MM-DD` | Prune sync-state entries imported before this date |
| `--limit N` | Maximum meetings to import (default: 25) |
| `--dry-run` | Preview what would be imported without creating notes |
| `--plan` | Alias for `--dry-run` with plan-first command output |
| `--force` | Re-import meetings even if previously imported |
| `--max-failures N` | Stop after `N` item failures (`0` disables cutoff) |
| `--verbose, -v` | Show detailed progress and diagnostics |
| `--include-summary` | Include meeting summary in the note body |
| `--include-action-items` | Include action items in the note body |
| `--tag TAG` | Add an extra tag (repeatable; `udc` and `transcripts` are always added) |
| `--provider ID` | Override provider selection for diagnostics (`fathom`, `chat-export`, `slack`, `github-activity`) |
| `--destination ID` | Destination backend (`strata`, `markdown-folder`, `local-index`) |
| `--log-format FORMAT` | Logging format: `text` (default) or `json` |
| `--report-json PATH` | Write a machine-readable run report JSON artifact |
| `--output FORMAT` | Final command output format: `text` (default) or `json` |
| `--config PATH` | Path to config file (default: `.totalrecall.local`) |
| `--help, -h` | Show help message |

### Network Reliability

TotalRecall automatically retries transient HTTP failures when talking to Fathom and Strata:

- Retryable statuses: `408`, `425`, `429`, and `5xx`
- Retryable transport errors: connection refused/reset, timeout, temporary DNS failures
- Backoff strategy: exponential from `100ms` up to `2s` max per retry
- Jitter: up to `25ms` added per retry by default to de-synchronize concurrent runs
- Attempts: up to `3` total attempts per request
- Optional Fathom pacing: global requests-per-second cap across meeting and transcript requests
- Optional Fathom worker pool: bounded parallel transcript fetching via `TOTALRECALL_FATHOM_TRANSCRIPT_WORKERS`
- Tunable via `TOTALRECALL_RETRY_MAX_ATTEMPTS`, `TOTALRECALL_RETRY_BACKOFF_MS`, and `TOTALRECALL_RETRY_JITTER_MS`

Endpoint-specific overrides are also available when you need tighter control over individual operations:

- `TOTALRECALL_FATHOM_MEETINGS_RETRY_MAX_ATTEMPTS`
- `TOTALRECALL_FATHOM_TRANSCRIPT_RETRY_MAX_ATTEMPTS`
- `TOTALRECALL_STRATA_HEALTH_RETRY_MAX_ATTEMPTS`
- `TOTALRECALL_STRATA_NOTE_RETRY_MAX_ATTEMPTS`
- `TOTALRECALL_FATHOM_MEETINGS_TIMEOUT_MS`
- `TOTALRECALL_FATHOM_TRANSCRIPT_TIMEOUT_MS`
- `TOTALRECALL_FATHOM_REQUESTS_PER_SECOND`
- `TOTALRECALL_FATHOM_TRANSCRIPT_WORKERS`
- `TOTALRECALL_STRATA_HEALTH_TIMEOUT_MS`
- `TOTALRECALL_STRATA_NOTE_TIMEOUT_MS`

### Exit Codes

TotalRecall exits with machine-readable status codes:

- `0`: success
- `1`: CLI usage error (unknown command)
- `2`: configuration error
- `3`: network/connectivity error
- `4`: parse/response-shape error
- `5`: write/state persistence error

### Structured Logging

Use `--log-format json` (or `TOTALRECALL_LOG_FORMAT=json`) to emit structured log events.

Each event includes:

- `run_id`
- `source_id` (empty for run-level events)
- `step`
- `duration_ms`

### Run Report Artifact

Use `--report-json PATH` to persist a machine-readable run report that includes:

- run metadata (`run_id`, `status`, `dry_run`, `duration_ms`)
- aggregate counters (`fetched_artifacts`, `imported`, `updated_in_place`, `skipped_duplicates`, `missing_transcripts`, `failed`)
- aggregate counters also include `skipped_filtered` and `reconciled_state`
- dry-run planning buckets (`would_import`, `would_update_in_place`, `would_skip_duplicates`, `would_skip_filtered`, `would_skip_no_transcript`)
- per-item errors (`source_id`, `title`, `category`, `error`) when failures occur

### Diagnostics

Use `totalrecall config validate` to lint:

- resolved config sources
- config-file permissions
- keychain availability
- encrypted-state readiness
- audit-log path writability
- destination readiness (`Strata` `/health` or writable local destination paths)

Use `totalrecall doctor` for the same checks with a workstation-oriented summary. Both commands support `--output json`.

### State Commands

- `totalrecall state inspect` prints the current sync-state contents.
- `totalrecall state prune --before YYYY-MM-DD` removes older imports from sync state.
- Both commands support encrypted state files automatically when `TOTALRECALL_STATE_ENCRYPT=1` and the matching key is available.

## Import Policies

Import policies let you normalize, filter, deduplicate, and reconcile imports across providers.

- Mapping templates:
  - `TOTALRECALL_MAPPING_TEMPLATE=default`
  - `TOTALRECALL_MAPPING_TEMPLATE=dated-title`
  - `TOTALRECALL_MAPPING_TEMPLATE=source-prefixed`
- Tag profiles:
  - `TOTALRECALL_TAG_PROFILE=default`
  - `TOTALRECALL_TAG_PROFILE=engineering|product|research|ops`
- Optional derived tags:
  - `TOTALRECALL_TAG_FROM_PROJECTS=1`
  - `TOTALRECALL_TAG_FROM_PARTICIPANTS=1`
- Selective sync filters:
  - `TOTALRECALL_FILTER_TITLE_PATTERNS=sprint,planning`
  - `TOTALRECALL_FILTER_PARTICIPANTS=robert,casey`
  - `TOTALRECALL_FILTER_PROJECTS=platform,openai/totalrecall`
  - `TOTALRECALL_FILTER_TAGS=engineering,udc`
- Dedup and reconciliation:
  - `TOTALRECALL_DEDUP_TIME_WINDOW_DAYS=1`
  - `TOTALRECALL_RECONCILE_DESTINATIONS=1`

When reconciliation is enabled, TotalRecall can rebuild sync-state mappings from destination-side artifacts after local state loss, preventing duplicate note creation where destination metadata allows recovery.

## Configuration

Configuration is resolved in this order (later overrides earlier):

1. Safe defaults
2. Config file (`.totalrecall.local` by default, or `--config PATH`)
3. Environment variables

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `FATHOM_API_KEY` | Your Fathom API key (required) | — |
| `TOTALRECALL_PROVIDER` | Default provider backend (`fathom`, `chat-export`, `slack`, or `github-activity`) | `fathom` |
| `TOTALRECALL_DESTINATION` | Default destination backend | `strata` |
| `TOTALRECALL_CHAT_EXPORT_PATH` | Path to local chat export JSON | — |
| `TOTALRECALL_SLACK_EXPORT_PATH` | Path to local Slack export JSON | — |
| `TOTALRECALL_GITHUB_ACTIVITY_PATH` | Path to local GitHub activity export JSON | — |
| `STRATA_API_BASE_URL` | Strata API base URL | `http://127.0.0.1:3939` |
| `STRATA_API_TOKEN` | Optional Strata auth token | — |
| `TOTALRECALL_MARKDOWN_OUTPUT_DIR` | Filesystem destination for markdown exports | — |
| `TOTALRECALL_LOCAL_INDEX_DIR` | Filesystem destination for JSON index documents | — |
| `TOTALRECALL_MAPPING_TEMPLATE` | Title mapping profile | `default` |
| `TOTALRECALL_TAG_PROFILE` | Profile-based tagging rules | `default` |
| `TOTALRECALL_FILTER_TITLE_PATTERNS` | Comma-separated title substring filters | — |
| `TOTALRECALL_FILTER_PARTICIPANTS` | Comma-separated participant filters | — |
| `TOTALRECALL_FILTER_PROJECTS` | Comma-separated project/team/repo filters | — |
| `TOTALRECALL_FILTER_TAGS` | Comma-separated tag filters | — |
| `TOTALRECALL_TAG_FROM_PROJECTS` | Add `project:*` tags from metadata | `false` |
| `TOTALRECALL_TAG_FROM_PARTICIPANTS` | Add `person:*` tags from metadata | `false` |
| `TOTALRECALL_DEDUP_TIME_WINDOW_DAYS` | Title/time-window dedup heuristic window | `1` |
| `TOTALRECALL_RECONCILE_DESTINATIONS` | Rebuild state from destination artifacts when possible | `true` |
| `TOTALRECALL_CONFIG` | Path to config file | `.totalrecall.local` |
| `TOTALRECALL_STATE_PATH` | Path to sync state file | `~/.totalrecall-state.json` |
| `TOTALRECALL_USE_KEYCHAIN` | Enable macOS Keychain lookups for secrets | `false` |
| `TOTALRECALL_KEYCHAIN_COMMAND` | Keychain CLI command | `security` |
| `TOTALRECALL_FATHOM_KEYCHAIN_SERVICE` | Keychain service for `FATHOM_API_KEY` | `totalrecall.fathom_api_key` |
| `TOTALRECALL_STRATA_KEYCHAIN_SERVICE` | Keychain service for `STRATA_API_TOKEN` | `totalrecall.strata_api_token` |
| `TOTALRECALL_STATE_ENCRYPT` | Encrypt sync state at rest | `false` |
| `TOTALRECALL_STATE_ENCRYPTION_KEY` | Encryption key for the sync-state envelope | — |
| `TOTALRECALL_STATE_ENCRYPTION_KEYCHAIN_SERVICE` | Keychain service for the state encryption key | `totalrecall.state_encryption_key` |
| `TOTALRECALL_AUDIT_LOG_PATH` | Append-only JSONL audit log path | — |
| `TOTALRECALL_RETRY_MAX_ATTEMPTS` | Retries per request (Fathom + Strata) | `3` |
| `TOTALRECALL_RETRY_BACKOFF_MS` | Base retry backoff in milliseconds | `100` |
| `TOTALRECALL_RETRY_JITTER_MS` | Additional retry jitter window in milliseconds | `25` |
| `TOTALRECALL_FATHOM_REQUESTS_PER_SECOND` | Global Fathom request pacing cap (`0` disables pacing) | `0` |
| `TOTALRECALL_FATHOM_TRANSCRIPT_WORKERS` | Bounded parallel transcript fetch worker count | `1` |
| `TOTALRECALL_FATHOM_MEETINGS_RETRY_MAX_ATTEMPTS` | Retry cap for Fathom meetings list requests | `3` |
| `TOTALRECALL_FATHOM_TRANSCRIPT_RETRY_MAX_ATTEMPTS` | Retry cap for Fathom transcript requests | `3` |
| `TOTALRECALL_STRATA_HEALTH_RETRY_MAX_ATTEMPTS` | Retry cap for Strata health checks | `3` |
| `TOTALRECALL_STRATA_NOTE_RETRY_MAX_ATTEMPTS` | Retry cap for Strata note create/update requests | `3` |
| `TOTALRECALL_FATHOM_MEETINGS_TIMEOUT_MS` | Timeout for Fathom meetings list requests | `30000` |
| `TOTALRECALL_FATHOM_TRANSCRIPT_TIMEOUT_MS` | Timeout for Fathom transcript requests | `30000` |
| `TOTALRECALL_STRATA_HEALTH_TIMEOUT_MS` | Timeout for Strata health checks | `5000` |
| `TOTALRECALL_STRATA_NOTE_TIMEOUT_MS` | Timeout for Strata note create/update requests | `10000` |
| `TOTALRECALL_LOG_FORMAT` | Logging format (`text` or `json`) | `text` |

### Config File (`.totalrecall.local`)

```ini
# Git-ignored local config. Copy from .totalrecall.local.example
FATHOM_API_KEY=your-fathom-api-key-here
STRATA_API_BASE_URL=http://127.0.0.1:3939
# TOTALRECALL_PROVIDER=fathom
# TOTALRECALL_DESTINATION=strata
# TOTALRECALL_CHAT_EXPORT_PATH=/path/to/chat-export.json
# TOTALRECALL_SLACK_EXPORT_PATH=/path/to/slack-export.json
# TOTALRECALL_GITHUB_ACTIVITY_PATH=/path/to/github-activity.json
# TOTALRECALL_MARKDOWN_OUTPUT_DIR=/path/to/output-notes
# TOTALRECALL_LOCAL_INDEX_DIR=/path/to/output-index
# TOTALRECALL_MAPPING_TEMPLATE=default
# TOTALRECALL_TAG_PROFILE=default
# TOTALRECALL_FILTER_TITLE_PATTERNS=sprint,planning
# TOTALRECALL_FILTER_PARTICIPANTS=robert,casey
# TOTALRECALL_FILTER_PROJECTS=platform,openai/totalrecall
# TOTALRECALL_FILTER_TAGS=engineering,udc
# TOTALRECALL_TAG_FROM_PROJECTS=0
# TOTALRECALL_TAG_FROM_PARTICIPANTS=0
# TOTALRECALL_DEDUP_TIME_WINDOW_DAYS=1
# TOTALRECALL_RECONCILE_DESTINATIONS=1
# STRATA_API_TOKEN=your-token-here
# TOTALRECALL_USE_KEYCHAIN=1
# TOTALRECALL_STATE_ENCRYPT=1
# TOTALRECALL_STATE_ENCRYPTION_KEY=32-byte-or-longer-secret
# TOTALRECALL_AUDIT_LOG_PATH=~/Library/Logs/totalrecall/audit.jsonl
# TOTALRECALL_RETRY_MAX_ATTEMPTS=3
# TOTALRECALL_RETRY_BACKOFF_MS=100
# TOTALRECALL_RETRY_JITTER_MS=25
# TOTALRECALL_FATHOM_REQUESTS_PER_SECOND=0
# TOTALRECALL_FATHOM_TRANSCRIPT_WORKERS=1
# TOTALRECALL_FATHOM_MEETINGS_RETRY_MAX_ATTEMPTS=3
# TOTALRECALL_FATHOM_TRANSCRIPT_RETRY_MAX_ATTEMPTS=3
# TOTALRECALL_STRATA_HEALTH_RETRY_MAX_ATTEMPTS=3
# TOTALRECALL_STRATA_NOTE_RETRY_MAX_ATTEMPTS=3
# TOTALRECALL_FATHOM_MEETINGS_TIMEOUT_MS=30000
# TOTALRECALL_FATHOM_TRANSCRIPT_TIMEOUT_MS=30000
# TOTALRECALL_STRATA_HEALTH_TIMEOUT_MS=5000
# TOTALRECALL_STRATA_NOTE_TIMEOUT_MS=10000
# TOTALRECALL_LOG_FORMAT=text
```

## How Notes Are Created

Each imported artifact is normalized into one provider-agnostic artifact, then written to the selected destination:

- **Strata**: one note per artifact
- **Markdown folder**: one `.md` file per artifact
- **Local index**: one `.json` document per artifact for search/analytics tooling

For markdown-like destinations:

- **Title**: the artifact title (as `# Title`)
- **Body**: normalized transcript or conversation content
- **Tags**: destination metadata plus any extra tags via `--tag`
- **Metadata**: embedded as an HTML comment block with source tracking info

### Note Format Example

```markdown
# Sprint Planning - June 1, 2026

<!-- totalrecall-meta
source: fathom
source_id: rec_abc123
artifact_type: meeting_transcript
imported_at: 2026-06-01T14:32:10Z
source_url: https://app.fathom.video/meeting/rec_abc123
fathom_url: https://app.fathom.video/meeting/rec_abc123
totalrecall_version: 0.1.0
-->

## Transcript

**Robert** [00:00:03]
Let's go over the sprint goals for this week...

**Souptik** [00:00:15]
I think we should prioritize the API work...
```

## Duplicate Prevention

TotalRecall tracks imports in a local sync state file (`~/.totalrecall-state.json`). Each import is keyed by `source:source_id` (for example, `fathom:rec_abc123` or `chat-export:conv_123`). Running the same command twice will skip already-imported artifacts.
State writes are lock-protected and atomic to prevent corruption and lost updates during concurrent runs.
State schema versions are migrated automatically on load to keep older state files compatible.
Successful imports are checkpointed incrementally, so subsequent runs resume from the last persisted item after partial failures.

Use `--force` to re-sync an artifact. If an existing destination reference is tracked in sync state, TotalRecall updates that artifact in place when the destination supports it; otherwise it creates a new destination record and updates sync state.

When `TOTALRECALL_STATE_ENCRYPT=1`, the sync-state file is written as an encrypted envelope instead of plaintext JSON.

## Security And Operability Docs

- [Secrets And Keychain](docs/SECRETS_AND_KEYCHAIN.md)
- [Release Checklist](docs/RELEASE_CHECKLIST.md)
- [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md)
- [Backward Compatibility Policy](docs/BACKWARD_COMPATIBILITY.md)
- [Performance SLOs](docs/PERFORMANCE_SLOS.md)
- [Test Strategy](docs/TEST_STRATEGY.md)

## Architecture

```
totalrecall/
├── main.ruff                    # CLI entry point
├── src/
│   ├── core/
│   │   ├── common.ruff          # Shared utilities
│   │   ├── config.ruff          # Configuration loading
│   │   ├── provider_registry.ruff
│   │   ├── destination_registry.ruff
│   │   ├── artifact.ruff        # Artifact model (provider-agnostic)
│   │   └── sync_state.ruff      # Import tracking / dedup
│   ├── providers/
│   │   ├── fathom.ruff          # Fathom API client
│   │   └── chat_export.ruff     # Local chat export importer
│   └── destinations/
│       ├── strata.ruff          # Strata note creation
│       ├── markdown_folder.ruff # Filesystem markdown export
│       └── local_index.ruff     # Filesystem JSON index export
├── tests/                       # Unit tests
├── scripts/
│   └── totalrecall              # Shell wrapper
└── README.md
```

### Design Philosophy

TotalRecall is built around a **provider → artifact → destination** pipeline:

- **Providers** fetch data from external sources (Fathom, Slack, etc.)
- **Artifacts** are a normalized internal representation (source-agnostic)
- **Destinations** write artifacts to target systems (Strata, Markdown folder, etc.)

This makes it easy to add new providers and destinations without changing the core.

## Privacy & Security

- ✅ Everything runs locally — no cloud, no telemetry, no analytics
- ✅ Transcript content never leaves your machine
- ✅ No AI APIs are called
- ✅ API keys are never printed, written into notes, or committed to git
- ✅ Sync state contains only source IDs and note references — no API keys
- ✅ `.totalrecall.local` and `.totalrecall-state.json` are git-ignored

## Getting a Fathom API Key

1. Go to [Fathom Settings → Integrations](https://app.fathom.video/settings/account/integrations)
2. Generate an API key
3. Add it to `.totalrecall.local` or set `FATHOM_API_KEY` environment variable

## Running Tests

```bash
# Run all tests
ruff test

# Run deterministic retry integration checks (status + transport scenarios)
python3 tests/retry_integration_harness.py

# Run deterministic idempotency + resume + exit-code contract checks
python3 tests/idempotency_contract_harness.py
python3 tests/resume_partial_failure_harness.py
python3 tests/exit_codes_harness.py
python3 tests/retry_failure_budget_harness.py
python3 tests/report_json_harness.py
python3 tests/endpoint_retry_timeout_harness.py

# Run full local end-to-end retry smoke (mock Fathom + mock Strata)
./scripts/smoke_retry_e2e.sh
```

## Manual QA Checklist

```bash
# 1. Confirm API key is available
echo $FATHOM_API_KEY

# 2. Dry run recent meetings
./scripts/totalrecall fathom pull --dry-run --limit 5

# 3. Import recent meetings
./scripts/totalrecall fathom pull --limit 5

# 4. Run again to confirm duplicates are skipped
./scripts/totalrecall fathom pull --limit 5

# 5. Import from a specific date
./scripts/totalrecall fathom pull --since 2026-05-01

# 6. Force behavior
./scripts/totalrecall fathom pull --limit 1 --force

# 7. Verbose diagnostics
./scripts/totalrecall fathom pull --dry-run --limit 3 --verbose
```

## Known Limitations (v1)

- Transcript fetch uses recording ID (may not match for all Fathom API versions)
- Strata must be running for imports to work

## License

MIT
