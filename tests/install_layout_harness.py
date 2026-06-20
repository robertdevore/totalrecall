#!/usr/bin/env python3
"""Fresh-copy install layout smoke test for TotalRecall."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def ignore_repo_noise(_dir: str, names: list[str]) -> set[str]:
	ignored = {
		".git",
		".kujo_cache",
		".coverage",
		"artifacts",
		".totalrecall.local",
		".DS_Store",
	}
	return {name for name in names if name in ignored or name.startswith(".coverage.")}


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
	return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-install-layout-") as tmp:
		install_root = Path(tmp) / "totalrecall"
		shutil.copytree(REPO_ROOT, install_root, ignore=ignore_repo_noise)

		if (install_root / "main.kujo").exists():
			raise AssertionError("Deprecated root main.kujo should not exist in install copy.")
		if not (install_root / "src" / "main.kujo").exists():
			raise AssertionError("Expected src/main.kujo in install copy.")
		if not (install_root / "scripts" / "totalrecall").exists():
			raise AssertionError("Expected scripts/totalrecall wrapper in install copy.")

		version = run(["scripts/totalrecall", "--version"], install_root)
		if version.returncode != 0 or "TotalRecall" not in version.stdout:
			raise AssertionError(f"Wrapper version smoke failed.\nSTDOUT:\n{version.stdout}\nSTDERR:\n{version.stderr}")

		fixture = install_root / "sample-chat.json"
		fixture.write_text(
			json.dumps(
				{
					"conversations": [
						{
							"id": "install-smoke",
							"title": "Install Smoke",
							"created_at": "2026-06-20T12:00:00Z",
							"messages": [{"role": "user", "content": "hello from a fresh install"}],
						}
					]
				}
			),
			encoding="utf-8",
		)
		config = install_root / ".totalrecall.local"
		config.write_text(
			"\n".join(
				[
					"TOTALRECALL_PROVIDER=chat-export",
					"TOTALRECALL_DESTINATION=html-export",
					f"TOTALRECALL_CHAT_EXPORT_PATH={fixture}",
					f"TOTALRECALL_HTML_OUTPUT_DIR={install_root / 'html'}",
					f"TOTALRECALL_STATE_PATH={install_root / 'state.json'}",
				]
			)
			+ "\n",
			encoding="utf-8",
		)

		result = run(
			[
				"scripts/totalrecall",
				"chat-export",
				"import",
				"--config",
				str(config),
				"--output",
				"json",
			],
			install_root,
		)
		if result.returncode != 0:
			raise AssertionError(f"Fresh install import failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = json.loads(result.stdout)
		if int(payload.get("counts", {}).get("imported", -1)) != 1:
			raise AssertionError(f"Expected one imported item in fresh install smoke: {payload}")
		if not (install_root / "html" / "index.html").exists():
			raise AssertionError("Expected HTML index from fresh install smoke.")

	print("[PASS] install layout smoke scenario")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
