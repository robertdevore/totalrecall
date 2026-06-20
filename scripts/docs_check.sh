#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

required_files=(
  README.md
  ENTERPRISE_ROADMAP.md
  docs/SECRETS_AND_KEYCHAIN.md
  docs/RELEASE_CHECKLIST.md
  docs/COMPATIBILITY_MATRIX.md
  docs/BACKWARD_COMPATIBILITY.md
  docs/PERFORMANCE_SLOS.md
  docs/TEST_STRATEGY.md
  docs/CLI_REFERENCE.md
  docs/PROVIDER_SDK.md
  docs/NEXT_SESSION_ENTERPRISE_BACKLOG.md
  SECURITY.md
  CONTRIBUTING.md
)

for file in "${required_files[@]}"; do
  [[ -f "$file" ]] || { echo "Missing required docs file: $file"; exit 1; }
done

rg -q 'config validate' README.md
rg -q 'doctor' README.md
rg -q 'state inspect' README.md
rg -q 'state prune' README.md
rg -q 'CLI Reference' README.md
rg -q 'Provider SDK' README.md
rg -q 'TOTALRECALL_USE_KEYCHAIN' README.md
rg -q 'TOTALRECALL_STATE_ENCRYPT' README.md
rg -q 'TOTALRECALL_AUDIT_LOG_PATH' README.md
python3 scripts/generate_cli_reference.py --check
rg -q 'rate-limit aware pacing controls' ENTERPRISE_ROADMAP.md
