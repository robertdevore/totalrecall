# TotalRecall Roadmap

## Purpose

This document consolidates known and recommended future work that would take TotalRecall beyond the verified local-first showcase surface.

## Existing Future-Work Signals Already In Repo

These are explicitly called out today:

- Future providers (Slack, ChatGPT, Claude, GitHub, Gmail, Google Docs, Linear/Jira, Cursor/Codex)
- Future destinations (local markdown folder, local database/index)
- Remaining expansion areas include broader provider coverage and additional destination options.
- Current implementation already covers real ISO timestamps, update-in-place `--force` behavior, pagination, and the verified Fathom response shapes from Phase 8.
- Strata still must be running when the destination is `strata`.
- Manual QA and release-checklist docs exist; future work should keep them aligned with implementation.

## Priority Plan

Legend:

- `[P0]` critical baseline correctness and safety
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

## P1: Operability, Security, and Controls

- [x] [P1] Add structured logging mode (`--log-format json`) with run_id, source_id, step, duration_ms.
	- Delivered structured JSON log events plus deterministic validation in `tests/structured_logging_harness.py`.
- [x] [P1] Add machine-readable report output (`--report-json path`) summarizing imported/skipped/failed.
	- Delivered JSON report artifact generation plus deterministic validation in `tests/report_json_harness.py`.
- [x] [P1] Add configurable per-endpoint timeout settings and max retry caps via config/env.
	- Delivered Fathom meetings/transcript and Strata health/note retry-cap + timeout overrides with deterministic endpoint-specific coverage in `tests/endpoint_retry_timeout_harness.py`.
- [x] [P1] Add jitter to retry backoff to avoid synchronized retries in multi-run environments.
	- Delivered configurable retry jitter with focused helper coverage and regression validation through the existing retry harnesses.
- [x] [P1] Add rate-limit aware pacing controls (requests/sec, concurrent transcript fetch workers).
	- Delivered shared Fathom request pacing plus bounded parallel transcript workers with deterministic coverage in `tests/fathom_pacing_harness.py` and `tests/fathom_transcript_workers_harness.py`.
- [x] [P1] Add secure secret handling guide + optional keychain integration for API tokens.
	- Delivered keychain-backed secret resolution, security guidance in `docs/SECRETS_AND_KEYCHAIN.md`, and deterministic CLI validation in `tests/config_validate_harness.py`.
- [x] [P1] Add optional encrypted-at-rest state file mode for regulated environments.
	- Delivered encrypted sync-state envelopes with deterministic round-trip and CLI coverage in `tests/sync_state_test.ruff` and `tests/encrypted_state_audit_harness.py`.
- [x] [P1] Add audit log mode for compliance-sensitive installs.
	- Delivered append-only JSONL audit logging with module tests and end-to-end CLI coverage in `tests/audit_test.ruff` and `tests/encrypted_state_audit_harness.py`.
- [x] [P1] Add destination health preflight with actionable diagnostics.
	- Delivered classified Strata preflight diagnostics surfaced via `fathom pull`, `config validate`, and `doctor`, with contract coverage in `tests/strata_contract_harness.py`.
- [x] [P1] Add config lint command (validate env + file + permissions + endpoint reachability).
	- Delivered `totalrecall config validate` and `totalrecall doctor` with permission, keychain, encrypted-state, audit-path, and reachability checks.
- [x] [P1] Add CI pipeline with required checks:
	- unit tests
	- integration harness
	- e2e smoke
	- docs check
	- Delivered cross-platform GitHub Actions quality gates plus `scripts/quality_gate.sh`, harness coverage enforcement, smoke, and docs checks.
- [x] [P1] Add release checklist and quality gate script consumed by CI.
	- Delivered `docs/RELEASE_CHECKLIST.md`, `scripts/quality_gate.sh`, release artifact/provenance workflow, and changelog draft generation.

## P1: Test and QA Maturity

- [x] [P1] Set target line/branch coverage threshold and enforce in CI.
	- Delivered enforced Python harness coverage floors (`80%` line / `55%` branch) via `scripts/check_python_harness_coverage.sh` and CI workflows, alongside the full Ruff fixture and integration matrix.
- [x] [P1] Add contract tests for Fathom response shape variants.
	- Delivered transcript and pagination shape coverage in `tests/fathom_provider_test.ruff`, `tests/fathom_pagination_harness.py`, and the broader CLI contract suite.
- [x] [P1] Add contract tests for Strata response shape variants and error envelopes.
	- Delivered Strata note-envelope and health-diagnostic contract coverage in `tests/strata_contract_harness.py`.
- [x] [P1] Add golden-file tests for generated note markdown.
	- Delivered exact markdown fixture coverage in `tests/artifact_test.ruff` with `tests/fixtures/golden_meeting_note.md`.
- [x] [P1] Add soak test (high-volume meetings + transcripts) for memory and latency regression tracking.
	- Delivered deterministic high-volume dry-run budgets in `tests/soak_harness.py` and `docs/PERFORMANCE_SLOS.md`.
- [x] [P1] Add chaos test profile (random 429/500/connection-reset during long runs).
	- Delivered deterministic mixed-failure cutoff coverage in `tests/chaos_profile_harness.py`.
- [x] [P1] Add cross-platform smoke tests for wrapper script behavior.
	- Delivered Linux/macOS CI execution of `scripts/quality_gate.sh`, which includes wrapper-help and e2e smoke coverage.

## P2: Product Functionality Expansion (Expected From This Tool)

- [x] [P2] Implement provider plugin interface and registration model.
	- Delivered registry-backed provider selection with `src/core/provider_registry.ruff` and shared pipeline dispatch in `src/main.ruff`.
- [x] [P2] Add first additional providers after Fathom:
	- Slack threads
	- GitHub activity
	- Chat export imports
	- Delivered `chat-export`, `slack`, and `github-activity` provider flows with deterministic coverage in `tests/chat_export_markdown_harness.py`, `tests/slack_policy_harness.py`, and `tests/github_activity_local_index_harness.py`.
- [x] [P2] Add destination plugin interface and registration model.
	- Delivered registry-backed destination selection with `src/core/destination_registry.ruff` plus shared write/preflight dispatch in `src/main.ruff`.
- [x] [P2] Add local markdown-folder destination (filesystem export).
	- Delivered `markdown-folder` destination with update-in-place behavior and end-to-end coverage in `tests/filesystem_destinations_test.ruff` and `tests/chat_export_markdown_harness.py`.
- [x] [P2] Add local database/index destination optimized for search/analytics.
	- Delivered `local-index`, a filesystem-backed JSON document index with deterministic end-to-end coverage in `tests/local_index_harness.py`.
- [x] [P2] Add bidirectional reconciliation options where feasible.
	- Delivered destination-aware reconciliation that can rebuild sync-state mappings after state loss, with deterministic coverage in `tests/reconciliation_harness.py`.
- [x] [P2] Add field mapping templates and profile-based tagging rules.
	- Delivered title mapping templates plus profile-based and metadata-derived tagging rules, covered by `tests/import_policy_test.ruff`, `tests/slack_policy_harness.py`, and `tests/github_activity_local_index_harness.py`.
- [x] [P2] Add content dedup heuristics beyond source_id (hash/title/time-window).
	- Delivered in-run heuristic duplicate detection and state-backed title/time-window matching with coverage in `tests/import_policy_test.ruff` and `tests/slack_policy_harness.py`.
- [x] [P2] Add selective sync filters:
	- participants
	- meeting title patterns
	- teams/projects
	- tag policies
	- Delivered configurable title/participant/project/tag filters with deterministic CLI validation in `tests/slack_policy_harness.py`.
- [x] [P2] Add batch mode with parallel transcript fetching and bounded worker pools.
	- Delivered `TOTALRECALL_FATHOM_TRANSCRIPT_WORKERS` plus a bounded transcript worker helper validated by `tests/fathom_transcript_workers_harness.py`.

## P2: CLI and UX Improvements

- [x] [P2] Add richer command surface:
	- `totalrecall config validate`
	- `totalrecall state inspect`
	- `totalrecall state prune`
	- `totalrecall doctor`
	- Delivered command coverage through the CLI refactor plus dedicated harness validation.
- [x] [P2] Add `--output json` for machine consumption in automation pipelines.
	- Delivered JSON stdout surfaces across pull, diagnostics, and state commands.
- [x] [P2] Add `--plan` mode to show planned create/update/skip operations before execution.
	- Delivered `--plan` as a dry-run alias with deterministic JSON validation in `tests/cli_surface_harness.py`.
- [x] [P2] Add `--max-failures N` safety cutoff for large runs.
	- Delivered deterministic early-stop behavior validated by `tests/chaos_profile_harness.py`.
- [x] [P2] Add run summary artifact with per-item error categorization.
	- Extended `--report-json` and stdout JSON payloads to include per-item failure categories and stop-reason metadata.

## P3: Platform and Governance

- [x] [P3] Add signed release artifacts and supply-chain provenance metadata.
	- Delivered source-artifact checksuming and GitHub provenance attestations in `.github/workflows/release.yml`.
- [x] [P3] Add automated changelog generation from categorized commits.
	- Delivered `scripts/generate_changelog.py` and release workflow integration.
- [x] [P3] Add compatibility matrix docs (Ruff runtime versions, Strata API versions, provider API versions).
	- Delivered `docs/COMPATIBILITY_MATRIX.md`.
- [x] [P3] Add backward-compatibility policy and deprecation lifecycle.
	- Delivered `docs/BACKWARD_COMPATIBILITY.md`.
- [x] [P3] Add CODEOWNERS, contribution standards, and security disclosure policy.
	- Delivered `.github/CODEOWNERS`, `CONTRIBUTING.md`, and `SECURITY.md`.
- [x] [P3] Add architecture decision records for major design choices.
	- Delivered `docs/adr/ADR-0001-local-first-ingestion.md`.
- [x] [P3] Add performance SLOs and regression budget enforcement in CI.
	- Delivered `docs/PERFORMANCE_SLOS.md`, `tests/soak_harness.py`, `tests/chaos_profile_harness.py`, and CI enforcement via `scripts/quality_gate.sh`.

## Suggested Milestones

### Milestone A: Baseline (P0)

- Idempotent upsert semantics
- Pagination support
- Atomic locked state writes
- Real timestamps
- Strong exit-code contract

### Milestone B: Operational Maturity (P1)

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

## Definition Of Roadmap Done

- [x] Deterministic, idempotent import behavior at scale
- [x] Full automated validation gate before release
- [x] Observable, debuggable, and machine-operable runtime behavior
- [x] Secure handling of credentials and compliance/audit requirements
- [x] Multi-provider + multi-destination architecture with stable contracts
- [x] Clear compatibility policy, release process, and ownership model
