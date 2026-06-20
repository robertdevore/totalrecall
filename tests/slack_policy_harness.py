#!/usr/bin/env python3
"""End-to-end check for Slack imports with filtering, tag profiles, and dedup heuristics."""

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

	with tempfile.TemporaryDirectory(prefix="totalrecall-slack-policy-") as tmp:
		tmp_path = Path(tmp)
		export_path = tmp_path / "slack.json"
		config_path = tmp_path / ".totalrecall.local"
		index_dir = tmp_path / "index"
		state_path = tmp_path / "state.json"

		export_path.write_text(
			json.dumps(
				{
					"threads": [
						{
							"id": "thread_a",
							"title": "Sprint Planning",
							"created_at": "2026-06-01T10:00:00Z",
							"channel": "platform",
							"participants": ["Robert", "Casey"],
							"messages": [
								{"user": "Robert", "text": "We should ship the platform work."}
							],
						},
						{
							"id": "thread_dup",
							"title": "Sprint Planning",
							"created_at": "2026-06-01T11:00:00Z",
							"channel": "platform",
							"participants": ["Robert", "Casey"],
							"messages": [
								{"user": "Robert", "text": "We should ship the platform work."}
							],
						},
						{
							"id": "thread_filtered",
							"title": "Design Review",
							"created_at": "2026-06-01T12:00:00Z",
							"channel": "design",
							"participants": ["Morgan"],
							"messages": [
								{"user": "Morgan", "text": "Review the mockups."}
							],
						},
					]
				}
			),
			encoding="utf-8",
		)

		config_path.write_text(
			"\n".join(
				[
					"TOTALRECALL_PROVIDER=slack",
					"TOTALRECALL_DESTINATION=local-index",
					f"TOTALRECALL_SLACK_EXPORT_PATH={export_path}",
					f"TOTALRECALL_LOCAL_INDEX_DIR={index_dir}",
					f"TOTALRECALL_STATE_PATH={state_path}",
					"TOTALRECALL_FILTER_TITLE_PATTERNS=sprint",
					"TOTALRECALL_FILTER_PARTICIPANTS=robert",
					"TOTALRECALL_FILTER_PROJECTS=platform",
					"TOTALRECALL_TAG_PROFILE=engineering",
					"TOTALRECALL_TAG_FROM_PROJECTS=1",
					"TOTALRECALL_MAPPING_TEMPLATE=dated-title",
				]
			)
			+ "\n",
			encoding="utf-8",
		)

		result = run_totalrecall(
			kujo_bin,
			"slack",
			"import",
			"--config",
			str(config_path),
			"--limit",
			"10",
			"--output",
			"json",
		)
		if result.returncode != 0:
			raise AssertionError(f"Slack policy scenario failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = json.loads(result.stdout)
		counts = payload.get("counts", {})
		if int(counts.get("imported", -1)) != 1:
			raise AssertionError(f"Expected imported=1. Payload={payload}")
		if int(counts.get("skipped_duplicates", -1)) != 1:
			raise AssertionError(f"Expected skipped_duplicates=1. Payload={payload}")
		if int(counts.get("skipped_filtered", -1)) != 1:
			raise AssertionError(f"Expected skipped_filtered=1. Payload={payload}")

		json_files = list(index_dir.glob("*.json"))
		if len(json_files) != 1:
			raise AssertionError(f"Expected one JSON output file, found {json_files}")
		index_doc = json.loads(json_files[0].read_text(encoding="utf-8"))
		tags = set(index_doc.get("tags", []))
		if "engineering" not in tags or "project:platform" not in tags:
			raise AssertionError(f"Expected tag profile output in tags: {tags}")
		if not str(index_doc.get("title", "")).startswith("2026-06-01 - "):
			raise AssertionError(f"Expected dated title mapping: {index_doc}")

		print("[PASS] slack policy/dedup scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
