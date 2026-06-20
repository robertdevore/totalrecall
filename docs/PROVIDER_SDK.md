# TotalRecall Provider SDK

TotalRecall is intentionally small, but it is structured like an SDK: providers read source systems, normalize records into artifacts, and destinations persist artifacts without knowing provider-specific details.

## Provider Contract

A provider module lives under `src/providers/` and exposes one pull function that returns:

```json
{
  "ok": true,
  "error": "",
  "artifacts": [],
  "missing_transcripts": 0,
  "failed": 0
}
```

Each artifact should be created with `new_artifact` from `src/core/artifact.kujo` and include `source`, `source_id`, `title`, `created_at`, `artifact_type`, `body`, `tags`, and `metadata`.

## Destination Contract

A destination module lives under `src/destinations/` and provides:

- `diagnose_*` for readiness checks
- `create_*` for first writes
- `update_*` for `--force` refreshes

Filesystem destinations must validate existing note IDs with `safe_relative_note_id`, generate safe filenames, and keep writes confined to the configured output directory.

## Registry Wiring

Add provider aliases in `src/core/provider_registry.kujo` and destination aliases in `src/core/destination_registry.kujo`. Then wire the implementation in `src/main.kujo` through `provider_fetch_result`, `destination_diagnostic`, and `write_artifact_to_destination`.

## Runtime Expectations

Providers and destinations should preserve TotalRecall's local-first behavior:

- no hidden network calls in local export providers
- deterministic output for fixture-driven tests
- structured errors with actionable messages
- no secret values in logs, reports, audit events, or diagnostics
- retry and timeout settings for live network providers

## Tests

Add a Kujo unit test for normalization or filesystem safety, then add a Python harness when the provider or destination needs end-to-end CLI coverage. The quality gate is `scripts/quality_gate.sh`.
