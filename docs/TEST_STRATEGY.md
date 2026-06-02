# Test Strategy

TotalRecall uses a layered validation strategy so behavior is covered at the helper, CLI, and release-gate levels.

## Test Layers

1. Ruff unit tests for pure helpers, state transitions, parsing, and formatting
2. Python integration harnesses for end-to-end CLI behavior against deterministic mock servers
3. Shell smoke tests for wrapper/runtime behavior
4. Soak and chaos profiles for regression budgets

## Coverage Policy

Ruff's native test runner does not currently emit line or branch coverage for Ruff source files. Until the runtime exposes that, CI enforces:

- `80%` minimum line coverage across Python harnesses
- `55%` minimum branch coverage across Python harnesses
- full pass status for Ruff unit tests
- full pass status for deterministic integration, soak, chaos, and smoke suites

The thresholds are enforced by `scripts/check_python_harness_coverage.sh` and consumed by `scripts/quality_gate.sh`.

## Release-Oriented Validation Path

```bash
ruff test
scripts/check_python_harness_coverage.sh
scripts/quality_gate.sh
```

## What The Gate Covers

The local and CI quality gate exercises:

- pagination and live-shape provider contracts
- pacing and transcript worker pool behavior
- idempotency and resume behavior
- update-in-place and stale-reference recovery
- destination reconciliation
- report and logging surfaces
- soak and chaos budgets
- docs presence and changelog generation sanity checks
