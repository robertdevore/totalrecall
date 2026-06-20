#!/usr/bin/env python3
"""Deterministic check for --report-json run artifact output."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def find_free_port() -> int:
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
		sock.bind(("127.0.0.1", 0))
		return int(sock.getsockname()[1])


class _ReportHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallReportHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		body = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/external/v1/meetings":
			self._json(
				200,
				{
					"meetings": [
						{"id": "rec_report_1", "title": "Report A", "created_at": "2026-06-01"},
						{"id": "rec_report_2", "title": "Report B", "created_at": "2026-06-01"},
					]
				},
			)
			return
		if path_only == "/external/v1/recordings/rec_report_1/transcript":
			self._json(200, {"text": "Transcript A"})
			return
		if path_only == "/external/v1/recordings/rec_report_2/transcript":
			self._json(200, {"text": "Transcript B"})
			return
		self._json(404, {"error": "not found"})


class ReportServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ReportHandler)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def write_config(path: Path, state_path: Path, port: int) -> None:
	path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				"STRATA_API_BASE_URL=http://127.0.0.1:3999",
				f"TOTALRECALL_STATE_PATH={state_path}",
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-report-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		report_path = tmp_path / "run-report.json"
		port = find_free_port()
		write_config(config_path, state_path, port)

		server = ReportServer(port=port)
		server.start()
		try:
			cmd = [
				kujo_bin,
				"run",
				str(REPO_ROOT / "src/main.kujo"),
				"--",
				"fathom",
				"pull",
				"--config",
				str(config_path),
				"--limit",
				"2",
				"--dry-run",
				"--report-json",
				str(report_path),
			]
			result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"--report-json run failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		if not report_path.exists():
			raise AssertionError("Report JSON file was not created.")

		report = json.loads(report_path.read_text(encoding="utf-8"))
		if report.get("status") != "success":
			raise AssertionError(f"Unexpected report status: {report}")
		if report.get("dry_run") is not True:
			raise AssertionError(f"Expected dry_run true in report: {report}")

		counts = report.get("counts", {})
		if int(counts.get("fetched_artifacts", -1)) != 2:
			raise AssertionError(f"Expected fetched_artifacts=2 in report: {report}")
		if int(counts.get("imported", -1)) != 0:
			raise AssertionError(f"Expected imported=0 in dry-run report: {report}")

		plan = report.get("plan", {})
		would_import = plan.get("would_import", [])
		if not isinstance(would_import, list) or len(would_import) != 2:
			raise AssertionError(f"Expected two planned imports in report: {report}")

		if not isinstance(report.get("run_id"), str) or report.get("run_id") == "":
			raise AssertionError(f"Expected non-empty run_id in report: {report}")
		if not isinstance(report.get("duration_ms"), (int, float)):
			raise AssertionError(f"Expected numeric duration_ms in report: {report}")
		timings = report.get("timings", {})
		for key in ("destination_preflight_ms", "state_load_ms", "provider_fetch_ms", "destination_write_ms", "state_checkpoint_ms"):
			if not isinstance(timings.get(key), (int, float)):
				raise AssertionError(f"Expected numeric timing {key} in report: {report}")
		if timings.get("provider_fetch_ms", 0) < 0:
			raise AssertionError(f"Expected non-negative provider timing: {report}")

		print("[PASS] report-json scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
