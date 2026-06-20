#!/usr/bin/env python3
"""End-to-end check for destination reconciliation after sync-state loss."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def run_totalrecall(kujo_bin: str, *args: str) -> subprocess.CompletedProcess[str]:
	cmd = [kujo_bin, "run", str(REPO_ROOT / "src/main.kujo"), "--", *args]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-reconcile-") as tmp:
		tmp_path = Path(tmp)
		export_path = tmp_path / "chat.json"
		config_path = tmp_path / ".totalrecall.local"
		markdown_dir = tmp_path / "notes"
		state_path = tmp_path / "state.json"

		export_path.write_text(
			json.dumps(
				[
					{
						"id": "conv_reconcile_1",
						"title": "Reconcile Conversation",
						"created_at": "2026-06-01T12:00:00Z",
						"messages": [
							{"role": "user", "content": "Recover me"},
							{"role": "assistant", "content": "Recovered"},
						],
					}
				]
			),
			encoding="utf-8",
		)

		config_path.write_text(
			"\n".join(
				[
					"TOTALRECALL_PROVIDER=chat-export",
					"TOTALRECALL_DESTINATION=markdown-folder",
					f"TOTALRECALL_CHAT_EXPORT_PATH={export_path}",
					f"TOTALRECALL_MARKDOWN_OUTPUT_DIR={markdown_dir}",
					f"TOTALRECALL_STATE_PATH={state_path}",
					"TOTALRECALL_RECONCILE_DESTINATIONS=1",
				]
			)
			+ "\n",
			encoding="utf-8",
		)

		first = run_totalrecall(
			kujo_bin,
			"chat-export",
			"import",
			"--config",
			str(config_path),
			"--output",
			"json",
		)
		if first.returncode != 0:
			raise AssertionError(f"Initial reconciliation scenario failed.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")
		if len(list(markdown_dir.glob("*.md"))) != 1:
			raise AssertionError("Expected one markdown file after first run")

		state_path.unlink()

		second = run_totalrecall(
			kujo_bin,
			"chat-export",
			"import",
			"--config",
			str(config_path),
			"--output",
			"json",
		)
		if second.returncode != 0:
			raise AssertionError(f"Reconciliation rerun failed.\nSTDOUT:\n{second.stdout}\nSTDERR:\n{second.stderr}")
		payload = json.loads(second.stdout)
		counts = payload.get("counts", {})
		if int(counts.get("skipped_duplicates", -1)) != 1:
			raise AssertionError(f"Expected skipped_duplicates=1 on reconciled run. Payload={payload}")
		if int(counts.get("reconciled_state", -1)) != 1:
			raise AssertionError(f"Expected reconciled_state=1 on reconciled run. Payload={payload}")
		if len(list(markdown_dir.glob("*.md"))) != 1:
			raise AssertionError("Reconciliation should not create a second markdown file")

		state = json.loads(state_path.read_text(encoding="utf-8"))
		if "chat-export:conv_reconcile_1" not in state.get("imports", {}):
			raise AssertionError(f"Expected reconciled import in state: {state}")

		print("[PASS] destination reconciliation scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
