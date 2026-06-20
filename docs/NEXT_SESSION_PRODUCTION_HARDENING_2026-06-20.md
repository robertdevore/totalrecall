# Next Session Production Hardening Backlog · 2026-06-20

This backlog starts after the 2026-06-20 enterprise-hardening pass that added redaction, audit-size controls, path-confinement tests, unknown config warnings, report timings, local-index provenance, HTML export, install smoke tests, benchmark tooling, CLI reference generation, and provider SDK docs.

## P0 · Performance

- [ ] Add configurable state checkpoint batching for large local exports.
  - Acceptance: imports can checkpoint every N artifacts while preserving crash-recovery semantics and final state correctness.
  - Why: the benchmark harness exposed that per-artifact checkpointing and Kujo-side parsing make large local runs expensive.

- [ ] Add benchmark baselines for 1k / 5k / 10k dry-run and write modes.
  - Acceptance: `scripts/benchmark_local_export.py --sizes 1000,5000,10000 --json` has documented expected ranges in `docs/PERFORMANCE_SLOS.md`.
  - Include: elapsed time, reported timings, max RSS, imported/skipped counts, and environment metadata.

## P1 · Security And Robustness

- [ ] Expand redaction regression coverage to structured logs, report files, audit JSONL, and JSON error payloads in one end-to-end harness.
  - Acceptance: a fixture secret never appears in stdout, stderr, report JSON, or audit logs.

- [ ] Replace shell-backed path permission probes with native Kujo helpers when available.
  - Acceptance: `config validate` and `doctor` keep the same output contract without shelling out for `dirname`, `test -w`, or `stat` where native equivalents exist.

- [ ] Add filesystem-destination E2E coverage for `html-export`.
  - Acceptance: CLI import creates escaped HTML files plus `index.html`, and `--force` updates the tracked HTML file in place.

## P2 · Product Polish

- [ ] Improve HTML export index generation.
  - Acceptance: the index is deterministic, sorted, and can be rebuilt from existing exported files without duplicate links.

- [ ] Add import preview diffs for `--force`.
  - Acceptance: dry-run force mode shows whether an artifact would update, recreate, or remain unchanged.

- [ ] Expand provider normalization fields for Slack and GitHub activity.
  - Acceptance: local-index documents include stable workspace/repository/channel/user provenance fields when source exports provide them.

## P3 · Showcase

- [ ] Add an example fixture pack under `examples/`.
  - Acceptance: a new user can run chat, Slack, GitHub, markdown, HTML, and local-index examples without external services.

- [ ] Add a polished walkthrough doc for “Kujo as a production CLI language.”
  - Acceptance: the doc points to provider modules, destination modules, tests, security controls, generated CLI docs, and release gates as a cohesive showcase.
