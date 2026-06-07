# Performance SLOs

These budgets define the current performance floor for the validated behavior. They are enforced by CI-facing harnesses and may be tightened over time.

## Current Budgets

- High-volume dry-run soak: `120` meetings in `<= 15s`
- High-volume dry-run memory ceiling: `<= 512000KB` resident set size
- Retry chaos profile: deterministic cutoff after the configured `--max-failures` threshold

## Enforcement

- `tests/soak_harness.py` enforces latency and RSS ceilings.
- `tests/chaos_profile_harness.py` enforces retry-chaos and early-stop behavior.
- `scripts/quality_gate.sh` runs both as part of CI.

## Interpretation

- These are safety budgets, not benchmarks for every workstation profile.
- A change that materially increases runtime or memory pressure should update this document and the harnesses together.
