#!/usr/bin/env python3
"""Deterministic local export benchmark harness for TotalRecall."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import resource
import subprocess
import tempfile
import time
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def parse_sizes(raw: str) -> list[int]:
	return [int(part.strip()) for part in raw.split(",") if part.strip()]


def write_fixture(path: Path, count: int) -> None:
	conversations = []
	base_date = dt.date(2026, 1, 1)
	for idx in range(count):
		created_at = (base_date + dt.timedelta(days=idx)).isoformat() + "T12:00:00Z"
		conversations.append(
			{
				"id": f"bench-{idx:05d}",
				"title": f"Benchmark Conversation {idx:05d}",
				"created_at": created_at,
				"messages": [
					{"role": "user", "content": f"Question {idx}"},
					{"role": "assistant", "content": f"Answer {idx} with deterministic content."},
				],
			}
		)
	path.write_text(json.dumps({"conversations": conversations}), encoding="utf-8")


def run_one(kujo_bin: str, size: int, tmp_path: Path, write_outputs: bool) -> dict:
	fixture = tmp_path / f"chat-{size}.json"
	output_dir = tmp_path / f"index-{size}"
	state_path = tmp_path / f"state-{size}.json"
	report_path = tmp_path / f"report-{size}.json"
	config_path = tmp_path / f"config-{size}.local"
	write_fixture(fixture, size)
	config_path.write_text(
		"\n".join(
			[
				"TOTALRECALL_PROVIDER=chat-export",
				"TOTALRECALL_DESTINATION=local-index",
				f"TOTALRECALL_CHAT_EXPORT_PATH={fixture}",
				f"TOTALRECALL_LOCAL_INDEX_DIR={output_dir}",
				f"TOTALRECALL_STATE_PATH={state_path}",
			]
		)
		+ "\n",
		encoding="utf-8",
	)
	cmd = [
		kujo_bin,
		"run",
		str(REPO_ROOT / "src/main.kujo"),
		"--",
		"chat-export",
		"import",
		"--config",
		str(config_path),
		"--limit",
		str(size),
		"--report-json",
		str(report_path),
		"--output",
		"json",
	]
	if not write_outputs:
		cmd.append("--dry-run")
	start = time.perf_counter()
	result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
	elapsed_ms = int((time.perf_counter() - start) * 1000)
	if result.returncode != 0:
		raise AssertionError(f"Benchmark size {size} failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
	report = json.loads(report_path.read_text(encoding="utf-8"))
	fetched = int(report.get("counts", {}).get("fetched_artifacts", -1))
	if fetched != size:
		raise AssertionError(f"Benchmark size {size} fetched {fetched}, expected {size}. Report={report}")
	if write_outputs:
		imported = int(report.get("counts", {}).get("imported", -1))
		if imported <= 0:
			raise AssertionError(f"Benchmark size {size} did not write any local index records. Report={report}")
	return {
		"size": size,
		"mode": "write" if write_outputs else "dry-run",
		"elapsed_ms": elapsed_ms,
		"reported_duration_ms": report.get("duration_ms"),
		"timings": report.get("timings", {}),
		"max_rss_kb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
	}


def main() -> int:
	parser = argparse.ArgumentParser(description="Run deterministic TotalRecall local export benchmarks.")
	parser.add_argument("--sizes", default="1000,5000,10000", help="Comma-separated artifact counts.")
	parser.add_argument("--write", action="store_true", help="Write local-index files instead of benchmarking dry-run planning.")
	parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
	args = parser.parse_args()

	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	results = []
	with tempfile.TemporaryDirectory(prefix="totalrecall-benchmark-") as tmp:
		tmp_path = Path(tmp)
		for size in parse_sizes(args.sizes):
			results.append(run_one(kujo_bin, size, tmp_path, args.write))

	if args.json:
		print(json.dumps({"ok": True, "benchmarks": results}, indent=2))
	else:
		for item in results:
			print(
				f"[PASS] local-index {item['size']} artifacts: "
				f"{item['elapsed_ms']} ms, max_rss={item['max_rss_kb']} KB"
			)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
