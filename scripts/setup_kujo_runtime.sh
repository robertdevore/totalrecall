#!/usr/bin/env bash
set -euo pipefail

KUJO_RUNTIME_DIR="${KUJO_RUNTIME_DIR:-$HOME/2026/Kujolang/kujo-repos/kujo}"
KUJO_REPO_URL="${KUJO_REPO_URL:-https://github.com/kujolang/kujo.git}"
KUJO_BIN="$KUJO_RUNTIME_DIR/target/release/kujo"

if [[ -x "$KUJO_BIN" ]]; then
  echo "$KUJO_BIN"
  exit 0
fi

mkdir -p "$(dirname "$KUJO_RUNTIME_DIR")"
if [[ ! -d "$KUJO_RUNTIME_DIR/.git" ]]; then
  git clone --depth 1 "$KUJO_REPO_URL" "$KUJO_RUNTIME_DIR"
fi

(
  cd "$KUJO_RUNTIME_DIR"
  cargo build --release
)

echo "$KUJO_BIN"
