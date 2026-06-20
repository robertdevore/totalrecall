#!/usr/bin/env python3
"""Generate docs/CLI_REFERENCE.md from the TotalRecall CLI help surface."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = REPO_ROOT / "docs" / "CLI_REFERENCE.md"


def render() -> str:
	result = subprocess.run(
		[str(REPO_ROOT / "scripts" / "totalrecall"), "--help"],
		cwd=str(REPO_ROOT),
		capture_output=True,
		text=True,
		check=True,
	)
	help_text = result.stdout.strip()
	return "\n".join(
		[
			"# TotalRecall CLI Reference",
			"",
			"> Generated from `./scripts/totalrecall --help`. Run `python3 scripts/generate_cli_reference.py` after CLI changes.",
			"",
			"```text",
			help_text,
			"```",
			"",
		]
	)


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--check", action="store_true", help="Fail if docs/CLI_REFERENCE.md is stale.")
	args = parser.parse_args()

	rendered = render()
	if args.check:
		current = OUTPUT_PATH.read_text(encoding="utf-8") if OUTPUT_PATH.exists() else ""
		if current != rendered:
			raise SystemExit("docs/CLI_REFERENCE.md is stale. Run python3 scripts/generate_cli_reference.py")
		return 0

	OUTPUT_PATH.write_text(rendered, encoding="utf-8")
	print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)}")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
