# Getting Started

This guide covers the two most common local setups:

- Fathom -> Strata
- local export files -> filesystem destinations

## Prerequisites

- Kujo available locally
- a checked-out copy of this repository
- Strata running locally if you plan to write to the `strata` destination
- a Fathom API key if you plan to use the live `fathom` provider path

## Path 1: Fathom -> Strata

### 1. Create the local config

```bash
cp .totalrecall.local.example .totalrecall.local
chmod 600 .totalrecall.local
```

### 2. Add the minimum settings

```ini
FATHOM_API_KEY=your-fathom-api-key
STRATA_API_BASE_URL=http://127.0.0.1:3939
```

### 3. Validate local setup

```bash
./scripts/totalrecall config validate
```

You want to see:

- config file resolved
- config permissions acceptable
- required settings present
- sync state readable
- destination ready

### 4. Preview a run

```bash
./scripts/totalrecall fathom pull --dry-run --limit 5 --verbose
```

### 5. Import for real

```bash
./scripts/totalrecall fathom pull --limit 5
```

### 6. Confirm duplicate protection

```bash
./scripts/totalrecall fathom pull --limit 5
```

If a note mapping exists but the corresponding Strata note has been deleted, `--force` now recreates the missing note and repairs sync state automatically.

```bash
./scripts/totalrecall fathom pull --limit 5 --force
```

## Path 2: Local files -> filesystem destinations

### Chat export -> markdown folder

```ini
TOTALRECALL_PROVIDER=chat-export
TOTALRECALL_CHAT_EXPORT_PATH=/path/to/chat-export.json
TOTALRECALL_DESTINATION=markdown-folder
TOTALRECALL_MARKDOWN_OUTPUT_DIR=/path/to/output-notes
```

```bash
./scripts/totalrecall chat-export import --dry-run
./scripts/totalrecall chat-export import
```

### Slack export -> local JSON index

```ini
TOTALRECALL_PROVIDER=slack
TOTALRECALL_SLACK_EXPORT_PATH=/path/to/slack-export.json
TOTALRECALL_DESTINATION=local-index
TOTALRECALL_LOCAL_INDEX_DIR=/path/to/output-index
```

```bash
./scripts/totalrecall slack import --dry-run
./scripts/totalrecall slack import
```

## Command Notes

- `./scripts/totalrecall --help` prints usage text.
- `./scripts/totalrecall --version` prints the installed TotalRecall version and exits `0`.

## Troubleshooting

### `config validate` reports open permissions

```bash
chmod 600 .totalrecall.local
```

### `No meetings found`

This usually means one of the following:

- the Fathom API key does not have access to recent meetings
- the account has no meetings in the requested range
- the provider is configured correctly, but the source system returned an empty result set

Try:

```bash
./scripts/totalrecall fathom pull --dry-run --limit 20 --verbose
./scripts/totalrecall fathom pull --dry-run --since 2026-01-01 --limit 20 --verbose
```

### `--force` fails on an old Strata note ID

That stale-reference path should now self-heal by creating a replacement note and updating sync state. If it does not, inspect the sync state and rerun with verbose output:

```bash
./scripts/totalrecall state inspect --limit 10
./scripts/totalrecall fathom pull --limit 1 --force --verbose
```

## Next Docs

- [Operations Guide](OPERATIONS.md)
- [Secrets And Keychain](SECRETS_AND_KEYCHAIN.md)
- [Release Checklist](RELEASE_CHECKLIST.md)
