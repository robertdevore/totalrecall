#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

RUFF_BIN="${RUFF_BIN:-$HOME/2026/ruff/target/release/ruff}"
if [[ ! -x "$RUFF_BIN" ]]; then
  RUFF_BIN="$(scripts/setup_ruff_runtime.sh)"
fi
export RUFF_BIN

[[ ! -f main.ruff ]] || { echo "Root main.ruff is deprecated; use src/main.ruff"; exit 1; }
[[ -f src/main.ruff ]] || { echo "Missing src/main.ruff CLI entry point"; exit 1; }
rg -q 'src/main\.ruff' scripts/totalrecall

"$RUFF_BIN" test
scripts/check_python_harness_coverage.sh
python3 tests/fathom_pagination_harness.py
python3 tests/fathom_pacing_harness.py
python3 tests/fathom_transcript_workers_harness.py
python3 tests/chat_export_markdown_harness.py
python3 tests/local_index_harness.py
python3 tests/slack_policy_harness.py
python3 tests/reconciliation_harness.py
python3 tests/github_activity_local_index_harness.py
python3 tests/state_concurrency_harness.py
python3 scripts/benchmark_local_export.py --sizes 100 >/dev/null
scripts/smoke_retry_e2e.sh
scripts/totalrecall --help >/dev/null
scripts/docs_check.sh
python3 scripts/generate_changelog.py --limit 20 >/dev/null
