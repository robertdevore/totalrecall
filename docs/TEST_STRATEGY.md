# Test Strategy

TotalRecall uses a layered test strategy:

1. Ruff unit fixtures for pure helpers and state transitions.
2. Python integration harnesses for end-to-end CLI behavior against deterministic mock servers.
3. Shell smoke tests for wrapper/runtime behavior.
4. Soak and chaos profiles for regression budgets.

## Coverage Policy

Ruff's native test runner does not currently emit line/branch coverage for Ruff source files. Until the runtime exposes that, CI enforces:

- `80%` minimum line coverage across Python harnesses
- `55%` minimum branch coverage across Python harnesses
- full pass status for Ruff unit fixtures
- full pass status for all deterministic integration, soak, chaos, and smoke suites

The thresholds are enforced by `scripts/check_python_harness_coverage.sh` and consumed by `scripts/quality_gate.sh`.
