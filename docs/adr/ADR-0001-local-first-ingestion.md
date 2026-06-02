# ADR-0001: Local-First Ingestion And State Tracking

## Status

Accepted

## Context

TotalRecall needs deterministic imports into local destinations without depending on external cloud infrastructure or shared state.

## Decision

- Keep ingestion local-first.
- Track import identity in a local sync-state file.
- Use schema-versioned migrations for compatibility.
- Support optional encrypted state and audit logging for regulated environments.
- Prefer deterministic mock-server harnesses over flaky live-service tests.

## Consequences

- Local state becomes a compatibility surface and requires migrations.
- Operability features such as `doctor`, `config validate`, and audit logging are first-class product features.
- Runtime-specific limits, such as unsafe concurrency primitives, should be documented honestly instead of hidden behind brittle implementations.
