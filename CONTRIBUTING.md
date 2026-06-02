# Contributing

## Workflow

1. Start from a clean branch.
2. Run `scripts/quality_gate.sh` before opening a PR.
3. Update docs when behavior, flags, contracts, or known limitations change.
4. Keep commits intentionally categorized (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`) so changelog generation stays useful.

## Standards

- Prefer deterministic tests over live-network dependencies.
- Add migrations for sync-state shape changes.
- Treat security- and compliance-related changes as release-note worthy.
