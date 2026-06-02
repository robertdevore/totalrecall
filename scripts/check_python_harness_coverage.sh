#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LINE_THRESHOLD="${TOTALRECALL_PYTHON_HARNESS_LINE_COVERAGE:-80}"
BRANCH_THRESHOLD="${TOTALRECALL_PYTHON_HARNESS_BRANCH_COVERAGE:-55}"
ARTIFACT_DIR="$ROOT_DIR/artifacts/coverage"
mkdir -p "$ARTIFACT_DIR"

HARNESS_FILES=()
while IFS= read -r harness; do
  case "$(basename "$harness")" in
    state_concurrency_harness.py|fathom_pacing_harness.py)
      continue
      ;;
  esac
  HARNESS_FILES+=("$harness")
done < <(find "$ROOT_DIR/tests" -maxdepth 1 -type f -name '*_harness.py' | sort)
if [[ "${#HARNESS_FILES[@]}" -eq 0 ]]; then
  echo "No Python harnesses found under tests/."
  exit 1
fi

rm -f "$ROOT_DIR"/.coverage "$ROOT_DIR"/.coverage.*
if ! python3 -c "import coverage" >/dev/null 2>&1; then
  echo "Missing Python module: coverage"
  echo "Install it with: python3 -m pip install coverage"
  exit 1
fi
python3 -m coverage erase
for harness in "${HARNESS_FILES[@]}"; do
  echo "[coverage] $harness"
  python3 -m coverage run --branch --parallel-mode "$harness"
done

python3 -m coverage combine
python3 -m coverage report
python3 -m coverage json -o "$ARTIFACT_DIR/python-harness-coverage.json"

python3 - "$ARTIFACT_DIR/python-harness-coverage.json" "$LINE_THRESHOLD" "$BRANCH_THRESHOLD" <<'PY'
import json
import sys
from pathlib import Path

report_path = Path(sys.argv[1])
line_threshold = float(sys.argv[2])
branch_threshold = float(sys.argv[3])
data = json.loads(report_path.read_text(encoding="utf-8"))
totals = data.get("totals", {})
line_pct = float(totals.get("percent_covered", 0.0) or 0.0)
num_branches = float(totals.get("num_branches", 0) or 0)
covered_branches = float(totals.get("covered_branches", num_branches) or 0)
branch_pct = 100.0 if num_branches == 0 else (covered_branches * 100.0 / num_branches)
if line_pct < line_threshold:
    raise SystemExit(f"Line coverage {line_pct:.2f}% is below threshold {line_threshold:.2f}%")
if branch_pct < branch_threshold:
    raise SystemExit(f"Branch coverage {branch_pct:.2f}% is below threshold {branch_threshold:.2f}%")
print(f"Line coverage OK: {line_pct:.2f}%")
print(f"Branch coverage OK: {branch_pct:.2f}%")
PY
