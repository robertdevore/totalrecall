# TotalRecall Enterprise-Grade Roadmap

## Purpose

This document consolidates all known and recommended future work required to take TotalRecall from a strong v1 into enterprise-grade quality.

## Existing Future-Work Signals Already In Repo

These are explicitly called out today:

- Future providers (Slack, ChatGPT, Claude, GitHub, Gmail, Google Docs, Linear/Jira, Cursor/Codex)
- Future destinations (local markdown folder, local database/index)
- Known limitations in v1:
	- No real ISO timestamp in sync state
	- `--force` creates new notes instead of updating existing notes
	- No pagination for large meeting histories
	- Transcript fetch may vary across Fathom API versions
	- Strata must be running for imports
- Manual QA checklist exists, but no formal release gate checklist yet

## Priority Plan

Legend:

- `[P0]` critical for enterprise readiness baseline
- `[P1]` high value hardening and operability
- `[P2]` major product/functionality expansion
- `[P3]` strategic scale and ecosystem investments

## P0: Correctness, Idempotency, and Safety

- [x] [P0] Implement pagination/cursor support for Fathom meeting retrieval.
	- Delivered cursor-based page walking with loop guards and a deterministic integration harness (`tests/fathom_pagination_harness.py`).
- [x] [P0] Add robust upsert mode for destination writes:
	- `--force` should support update-in-place by source key, not only create-new.
	- Delivered `--force` update-in-place using existing `note_id` sync-state mappings, with retrying `PUT /notes/{id}` writes and an end-to-end harness (`tests/force_upsert_harness.py`).
- [x] [P0] Add atomic state writes with lock protection for concurrent runs.
	- Delivered lock-file guarded state saves (`.lock`), atomic temp-file rename writes, and merge-on-save conflict protection verified by `tests/state_concurrency_harness.py`.
- [x] [P0] Replace placeholder `imported_at` with a real ISO 8601 UTC timestamp.
	- Delivered runtime UTC formatter from epoch seconds plus sync-state and note metadata population with deterministic timestamp tests.
- [x] [P0] Add schema versioning + migrations for sync state format changes.
	- Delivered sync-state schema v2 with load-time migration of legacy imports and timestamp normalization coverage in `tests/sync_state_test.ruff`.
- [x] [P0] Add strict non-zero exit codes for all failure classes (config/network/parse/write).
	- Delivered explicit exit-code contract and deterministic class validation in `tests/exit_codes_harness.py`.
- [x] [P0] Add resumable run behavior for partial failures (resume where prior run stopped).
	- Delivered per-item state checkpointing after successful writes and deterministic resume validation in `tests/resume_partial_failure_harness.py`.
- [x] [P0] Add deterministic idempotency contract tests:
	- Same source input should not duplicate writes across repeated runs.
	- Delivered repeat-run duplicate-prevention contract validation in `tests/idempotency_contract_harness.py`.
- [x] [P0] Add failure budget tests for network retry behavior (timeouts, connection refused, 429/5xx).
	- Delivered retry-cap assertions for persistent 429/5xx responses plus connection-refused failure-path coverage in `tests/retry_failure_budget_harness.py`.
- [x] [P0] Align README known-limitations section with current implementation status each release.
	- Removed stale limitations resolved by P0 work and documented new contracts (pagination, upsert, state locking, schema migration, exit codes, resume checkpoints, and retry budget tests).

## P1: Operability, Security, and Enterprise Controls

- [x] [P1] Add structured logging mode (`--log-format json`) with run_id, source_id, step, duration_ms.
	- Delivered structured JSON log events plus deterministic validation in `tests/structured_logging_harness.py`.
- [x] [P1] Add machine-readable report output (`--report-json path`) summarizing imported/skipped/failed.
	- Delivered JSON report artifact generation plus deterministic validation in `tests/report_json_harness.py`.
- [x] [P1] Add configurable per-endpoint timeout settings and max retry caps via config/env.
	- Delivered Fathom meetings/transcript and Strata health/note retry-cap + timeout overrides with deterministic endpoint-specific coverage in `tests/endpoint_retry_timeout_harness.py`.
- [x] [P1] Add jitter to retry backoff to avoid synchronized retries in multi-run environments.
	- Delivered configurable retry jitter with focused helper coverage and regression validation through the existing retry harnesses.
- [ ] [P1] Add rate-limit aware pacing controls (requests/sec, concurrent transcript fetch workers).
	- Partial: shared Fathom request pacing shipped with deterministic coverage in `tests/fathom_pacing_harness.py`; concurrent transcript workers remain deferred pending runtime-safe concurrency support.
- [ ] [P1] Add secure secret handling guide + optional keychain integration for API tokens.
- [ ] [P1] Add optional encrypted-at-rest state file mode for regulated environments.
- [ ] [P1] Add audit log mode for compliance-sensitive installs.
- [ ] [P1] Add destination health preflight with actionable diagnostics.
- [ ] [P1] Add config lint command (validate env + file + permissions + endpoint reachability).
- [ ] [P1] Add CI pipeline with required checks:
	- unit tests
	- integration harness
	- e2e smoke
	- docs check
- [ ] [P1] Add release checklist and quality gate script consumed by CI.

## P1: Test and QA Maturity

- [ ] [P1] Set target line/branch coverage threshold and enforce in CI.
- [ ] [P1] Add contract tests for Fathom response shape variants.
- [ ] [P1] Add contract tests for Strata response shape variants and error envelopes.
- [ ] [P1] Add golden-file tests for generated note markdown.
- [ ] [P1] Add soak test (high-volume meetings + transcripts) for memory and latency regression tracking.
- [ ] [P1] Add chaos test profile (random 429/500/connection-reset during long runs).
- [ ] [P1] Add cross-platform smoke tests for wrapper script behavior.

## P2: Product Functionality Expansion (Expected From This Tool)

- [ ] [P2] Implement provider plugin interface and registration model.
- [ ] [P2] Add first additional providers after Fathom:
	- Slack threads
	- GitHub activity
	- Chat export imports
- [ ] [P2] Add destination plugin interface and registration model.
- [ ] [P2] Add local markdown-folder destination (filesystem export).
- [ ] [P2] Add local database/index destination optimized for search/analytics.
- [ ] [P2] Add bidirectional reconciliation options where feasible.
- [ ] [P2] Add field mapping templates and profile-based tagging rules.
- [ ] [P2] Add content dedup heuristics beyond source_id (hash/title/time-window).
- [ ] [P2] Add selective sync filters:
	- participants
	- meeting title patterns
	- teams/projects
	- tag policies
- [ ] [P2] Add batch mode with parallel transcript fetching and bounded worker pools.

## P2: CLI and UX Improvements

- [ ] [P2] Add richer command surface:
	- `totalrecall config validate`
	- `totalrecall state inspect`
	- `totalrecall state prune`
	- `totalrecall doctor`
- [ ] [P2] Add `--output json` for machine consumption in automation pipelines.
- [ ] [P2] Add `--plan` mode to show planned create/update/skip operations before execution.
- [ ] [P2] Add `--max-failures N` safety cutoff for large runs.
- [ ] [P2] Add run summary artifact with per-item error categorization.

## P3: Enterprise Platform and Governance

- [ ] [P3] Add signed release artifacts and supply-chain provenance metadata.
- [ ] [P3] Add automated changelog generation from categorized commits.
- [ ] [P3] Add compatibility matrix docs (Ruff runtime versions, Strata API versions, provider API versions).
- [ ] [P3] Add backward-compatibility policy and deprecation lifecycle.
- [ ] [P3] Add CODEOWNERS, contribution standards, and security disclosure policy.
- [ ] [P3] Add architecture decision records for major design choices.
- [ ] [P3] Add performance SLOs and regression budget enforcement in CI.

## Suggested Milestones

### Milestone A: Enterprise Baseline (P0)

- Idempotent upsert semantics
- Pagination support
- Atomic locked state writes
- Real timestamps
- Strong exit-code contract

### Milestone B: Production Operability (P1)

- Structured logs + machine-readable reports
- CI release gates and coverage policy
- Hardened retry/rate controls
- Security/compliance controls for secrets and auditability

### Milestone C: Product Breadth (P2)

- Pluginized providers/destinations
- At least two additional providers
- At least one additional destination
- Robust filtering/rules and batch throughput controls

### Milestone D: Platform Maturity (P3)

- Governance, release engineering, compatibility guarantees, and SLO-backed quality management

## Definition Of Enterprise-Grade Done

- [ ] Deterministic, idempotent import behavior at scale
- [ ] Full automated validation gate before release
- [ ] Observable, debuggable, and machine-operable runtime behavior
- [ ] Secure handling of credentials and compliance/audit requirements
- [ ] Multi-provider + multi-destination architecture with stable contracts
- [ ] Clear compatibility policy, release process, and ownership model
