# TotalRecall CLI Reference

> Generated from `./scripts/totalrecall --help`. Run `python3 scripts/generate_cli_reference.py` after CLI changes.

```text
TotalRecall — local-first ingestion tool for importing meetings into Strata.

Usage:
  totalrecall fathom pull [options]
  totalrecall chat-export import [options]
  totalrecall slack import [options]
  totalrecall github-activity import [options]
  totalrecall config validate [options]
  totalrecall doctor [options]
  totalrecall state inspect [options]
  totalrecall state prune --before YYYY-MM-DD [options]

Options:
  --since YYYY-MM-DD     Only import meetings after this date
  --before YYYY-MM-DD    Prune state entries imported before this date
  --limit N              Maximum meetings or state entries to show (default: 25)
  --dry-run              Preview actions without mutating Strata or sync state
  --plan                 Alias for --dry-run with plan-oriented output
  --force                Re-import meetings even if previously imported
  --max-failures N       Stop a run after N item failures (0 disables cutoff)
  --verbose, -v          Show detailed progress and diagnostics
  --include-summary      Include meeting summary in the note body
  --include-action-items Include action items in the note body
  --tag TAG              Add an extra tag (repeatable; udc and transcripts are always added)
  --provider ID          Override provider selection for diagnostics
  --destination ID       Destination backend: strata, markdown-folder, local-index, html-export
  --log-format FORMAT    Log format: text (default) or json
  --report-json PATH     Write machine-readable run report JSON to PATH
  --output FORMAT        Final command output: text (default) or json
  --config PATH          Path to config file (default: .totalrecall.local)
  --version, -V          Show TotalRecall version
  --help, -h             Show this help message

Examples:
  totalrecall fathom pull --since 2026-05-01 --limit 5
  totalrecall chat-export import --destination markdown-folder
  totalrecall slack import --destination markdown-folder
  totalrecall github-activity import --destination local-index
  totalrecall config validate --config .totalrecall.local
  totalrecall doctor --output json
  totalrecall state inspect --limit 10
  totalrecall state prune --before 2026-01-01 --dry-run
```
