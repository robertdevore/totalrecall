#!/usr/bin/env bash
set -euo pipefail

RUFF_RUNTIME_DIR="${RUFF_RUNTIME_DIR:-$HOME/2026/ruff}"
RUFF_REPO_URL="${RUFF_REPO_URL:-https://github.com/rufflang/ruff.git}"
RUFF_BIN="$RUFF_RUNTIME_DIR/target/release/ruff"

if [[ -x "$RUFF_BIN" ]]; then
  echo "$RUFF_BIN"
  exit 0
fi

mkdir -p "$(dirname "$RUFF_RUNTIME_DIR")"
if [[ ! -d "$RUFF_RUNTIME_DIR/.git" ]]; then
  git clone --depth 1 "$RUFF_REPO_URL" "$RUFF_RUNTIME_DIR"
fi

(
  cd "$RUFF_RUNTIME_DIR"
  cargo build --release
)

echo "$RUFF_BIN"
