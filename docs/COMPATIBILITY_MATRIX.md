# Compatibility Matrix

| Surface | Supported / Tested | Notes |
|---|---|---|
| Ruff runtime | Current `rufflang/ruff` `main` build via `scripts/setup_ruff_runtime.sh` | CI builds a fresh runtime on Linux and macOS. |
| CLI wrapper | Bash on macOS and Linux | Verified by CI wrapper smoke. |
| Provider API | Fathom external API v1 | Pagination and transcript shape variants are covered by contract tests. |
| Provider Files | Local chat export JSON | Supports simple conversation arrays and OpenAI-style `mapping` exports. |
| Destination API | Strata local HTTP API `/health`, `/notes`, `/notes/{id}` | Health diagnostics and note response variants are covered by contract tests. |
| Destination Files | Markdown folder / local JSON index | Writable-path diagnostics plus end-to-end CLI coverage are enforced by harnesses. |
| State schema | v2 | Legacy states migrate on load. |
| Secret stores | Env vars, local config file, macOS Keychain | Keychain flow is validated by harness coverage. |
