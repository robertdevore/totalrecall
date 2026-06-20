#!/usr/bin/env python3
"""End-to-end check for GitHub activity imports into the local index destination."""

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

	with tempfile.TemporaryDirectory(prefix="totalrecall-github-activity-") as tmp:
		tmp_path = Path(tmp)
		export_path = tmp_path / "github.json"
		config_path = tmp_path / ".totalrecall.local"
		index_dir = tmp_path / "index"
		state_path = tmp_path / "state.json"

		export_path.write_text(
			json.dumps(
				{
					"events": [
						{
							"id": "evt_1",
							"title": "Opened issue #42",
							"created_at": "2026-06-01T12:00:00Z",
							"repo": "openai/totalrecall",
							"actor": "robertdevore",
							"summary": "Issue body here",
							"url": "https://github.com/openai/totalrecall/issues/42",
						}
					]
				}
			),
			encoding="utf-8",
		)

		config_path.write_text(
			"\n".join(
				[
					"TOTALRECALL_PROVIDER=github-activity",
					"TOTALRECALL_DESTINATION=local-index",
					f"TOTALRECALL_GITHUB_ACTIVITY_PATH={export_path}",
					f"TOTALRECALL_LOCAL_INDEX_DIR={index_dir}",
					f"TOTALRECALL_STATE_PATH={state_path}",
					"TOTALRECALL_MAPPING_TEMPLATE=source-prefixed",
					"TOTALRECALL_TAG_PROFILE=engineering",
					"TOTALRECALL_TAG_FROM_PROJECTS=1",
				]
			)
			+ "\n",
			encoding="utf-8",
		)

		result = run_totalrecall(
			kujo_bin,
			"github-activity",
			"import",
			"--config",
			str(config_path),
			"--output",
			"json",
		)
		if result.returncode != 0:
			raise AssertionError(f"GitHub activity scenario failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

		payload = json.loads(result.stdout)
		if int(payload.get("counts", {}).get("imported", -1)) != 1:
			raise AssertionError(f"Expected imported=1. Payload={payload}")

		json_files = list(index_dir.glob("*.json"))
		if len(json_files) != 1:
			raise AssertionError(f"Expected one JSON output file, found {json_files}")

		index_doc = json.loads(json_files[0].read_text(encoding="utf-8"))
		if not str(index_doc.get("title", "")).startswith("[github-activity] "):
			raise AssertionError(f"Expected source-prefixed title mapping. Document={index_doc}")
		tags = set(index_doc.get("tags", []))
		if "engineering" not in tags or "project:openai-totalrecall" not in tags:
			raise AssertionError(f"Expected mapped tags in local index doc. Tags={tags}")

		print("[PASS] GitHub activity local-index scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
