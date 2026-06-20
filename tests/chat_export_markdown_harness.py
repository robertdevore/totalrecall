#!/usr/bin/env python3
"""End-to-end check for chat export imports into the markdown-folder destination."""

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

	with tempfile.TemporaryDirectory(prefix="totalrecall-chat-export-") as tmp:
		tmp_path = Path(tmp)
		export_path = tmp_path / "chat-export.json"
		config_path = tmp_path / ".totalrecall.local"
		markdown_dir = tmp_path / "notes"
		state_path = tmp_path / "state.json"

		export_path.write_text(
			json.dumps(
				[
					{
						"id": "conv_harness_1",
						"title": "Harness Conversation",
						"created_at": "2026-06-01T12:00:00Z",
						"messages": [
							{"role": "user", "content": "Hello from harness"},
							{"role": "assistant", "content": "Response from harness"},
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
			"--limit",
			"1",
			"--output",
			"json",
		)
		if first.returncode != 0:
			raise AssertionError(f"Initial chat export import failed.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")
		payload = json.loads(first.stdout)
		if int(payload.get("counts", {}).get("imported", -1)) != 1:
			raise AssertionError(f"Expected imported=1. Payload={payload}")

		markdown_files = list(markdown_dir.glob("*.md"))
		if len(markdown_files) != 1:
			raise AssertionError(f"Expected one markdown file, found {markdown_files}")
		markdown_text = markdown_files[0].read_text(encoding="utf-8")
		if "Harness Conversation" not in markdown_text or "Response from harness" not in markdown_text:
			raise AssertionError(f"Markdown file missing expected content:\n{markdown_text}")

		second = run_totalrecall(
			kujo_bin,
			"chat-export",
			"import",
			"--config",
			str(config_path),
			"--limit",
			"1",
			"--output",
			"json",
		)
		if second.returncode != 0:
			raise AssertionError(f"Repeat chat export import failed.\nSTDOUT:\n{second.stdout}\nSTDERR:\n{second.stderr}")
		payload2 = json.loads(second.stdout)
		if int(payload2.get("counts", {}).get("skipped_duplicates", -1)) != 1:
			raise AssertionError(f"Expected skipped_duplicates=1 on repeat run. Payload={payload2}")

		state = json.loads(state_path.read_text(encoding="utf-8"))
		if "chat-export:conv_harness_1" not in state.get("imports", {}):
			raise AssertionError(f"Expected chat export import in state: {state}")

		print("[PASS] chat export -> markdown-folder scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
