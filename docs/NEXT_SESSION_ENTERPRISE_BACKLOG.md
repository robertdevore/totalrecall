# TotalRecall Next Session Enterprise Backlog

## Purpose

This document captures the next high-value review targets after the June 2026 source-layout, CLI, metadata-safety, and documentation pass.

Legend:

- `[P0]` release-blocking correctness, security, or data-loss risk
- `[P1]` enterprise hardening and operability
- `[P2]` functionality expansion that improves broad usefulness
- `[P3]` ecosystem polish and showcase value for Ruff

## P0: Release-Readiness Checks

- [ ] [P0] Add install-layout smoke tests for source distributions and cloned checkouts.
	- Acceptance: the wrapper, `RUFF_BIN` override, `src/main.ruff`, docs examples, and fixture paths work from a fresh clone and from a packaged artifact.
- [ ] [P0] Add destination path confinement tests for all filesystem write paths.
	- Acceptance: malicious existing note IDs, output paths, and generated filenames cannot escape the configured destination directory.
- [ ] [P0] Add an explicit sensitive-output redaction pass for errors and reports.
	- Acceptance: API keys, Strata tokens, and state encryption keys are masked in stdout, JSON reports, structured logs, and audit events.

## P1: Security and Compliance Hardening

- [ ] [P1] Replace shell-based path checks in CLI diagnostics with native path helpers when the Ruff runtime exposes them.
	- Acceptance: config validation no longer shells out for `dirname`, `test -w`, or permission probing where native APIs exist.
- [ ] [P1] Add optional config-file schema diagnostics with unknown-key warnings.
	- Acceptance: misspelled `TOTALRECALL_*` settings surface as warnings in `config validate` and `doctor`.
- [ ] [P1] Add audit-log rotation guidance and maximum-record-size protection.
	- Acceptance: large provider payloads cannot accidentally create unbounded audit entries.
- [ ] [P1] Add provenance fields to local-index documents.
	- Acceptance: local-index JSON includes `totalrecall_version`, `imported_at`, `run_id` when available, and destination write metadata.

## P1: Performance and Reliability

- [ ] [P1] Add configurable state checkpoint batching for large filesystem-only runs.
	- Acceptance: default remains per-item checkpointing for resumability; advanced users can batch checkpoints with documented data-loss tradeoffs.
- [ ] [P1] Add a deterministic benchmark harness for 1k, 5k, and 10k local-export artifacts.
	- Acceptance: benchmark reports runtime, peak memory if measurable, output size, and regression thresholds.
- [ ] [P1] Add provider fetch timing to reports, not only structured logs.
	- Acceptance: `--report-json` records provider-fetch, destination-preflight, write, and state-checkpoint durations.

## P2: Functionality Expansion

- [ ] [P2] Add first-class provider SDK documentation for third-party Ruff providers.
	- Acceptance: a new provider can be built from a documented contract and fixture test template.
- [ ] [P2] Add HTML export destination for browsable local knowledge bundles.
	- Acceptance: artifacts can be exported as static HTML with a local index page and no hosted dependency.
- [ ] [P2] Add import preview diffing for `--force`.
	- Acceptance: plan mode shows whether an update changes title, tags, metadata, or body hash before writing.
- [ ] [P2] Add richer Slack and GitHub normalization fields.
	- Acceptance: threads, PRs, issues, commits, and comments preserve stable URLs, actors, repositories, projects, and timestamps in metadata.

## P3: Presentation and Ecosystem Polish

- [ ] [P3] Add a short showcase walkthrough that demonstrates Ruff language strengths through TotalRecall.
	- Acceptance: docs explain provider modules, destination modules, retry logic, local-first state, and tests as a cohesive Ruff example.
- [ ] [P3] Add generated command reference docs from the CLI help surface.
	- Acceptance: docs cannot drift from `print_usage()` without a docs check failure.
- [ ] [P3] Add example fixture packs for Fathom, Slack, GitHub activity, and chat exports.
	- Acceptance: a new user can run the full local pipeline without live provider credentials.

## First Recommended Next Step

Start with `[P0]` redaction and path-confinement tests, then use the benchmark harness work to decide whether checkpoint batching is necessary before expanding functionality.
